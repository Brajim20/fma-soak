"""Aged host: an app whose vendor updater has kept older copies where osquery finds them (#61840).

Microsoft's EdgeUpdater keeps each version it downloads under
<root>/Library/Application Support/Microsoft/EdgeUpdater/apps/<channel>/<version>/<App>.app, system-wide (root "/")
and per user (root: the user's home). On a real host those copies pile up over weeks; a soak cycle lasts minutes and
installs only the newest version, so the updater never runs and the copies never exist. Copilot passed 16 cycles while
customers' hosts looped on updates.

This plants that state instead of waiting for it, once a day on the macOS primary, for one EdgeUpdater app:

  1. install the app through Fleet
  2. seed the system-wide copy: clone the installed bundle into the updater's folder as version 1.0.0.0 (marker file
     beside it) and register it with LaunchServices; osquery must then list it, or the run stops (harness finding).
     The patched query must still pass (the catalog excludes the updater's folder)
  3. seed the per-user copy the same way in the console user's home, as version 1.0.0.1, owned by that user; the
     patched query must still pass with both copies, so a failure here is the per-user copy's
     (RECORD_ONLY: for Copilot the per-user copy's results are recorded in rec["recorded"], not findings)
  4. Fleet's inventory must list both copies after a refetch, or the scenario proves nothing (harness finding)
  5. update through Fleet over them (what the customer does when Fleet offers the update)
  6. after a refetch, inventory must no longer list an older copy (runner.inventory_findings, the UI's rule; its
     message names each copy's path), and the patched query must pass: otherwise Fleet keeps offering an update that
     never clears
  7. uninstall through Fleet; unregister and remove any seed left in either folder, whatever happened

Per-user copies are registered in root's LaunchServices database, which osquery reads. Registered as the user, the
way EdgeUpdater would, osquery doesn't list them on the soak hosts (Spotlight indexing off, 860 2026-12-17); customer
Macs usually index with Spotlight, which osquery also reads, so the soak plants the visible case.

Seeds go in a version folder holding MARKER; cleanup removes only version folders holding it in the run's own channel
folder, then any folder it emptied. Each app has its own channel, so runs of different apps on one host never remove
each other's seeds.

  python3 aged.py microsoft-365-copilot/darwin [--host H]   one run (with runner.run's retry)
  python3 aged.py daily --platform darwin                    what pass.sh runs: one app a day, rotating
"""
import argparse, datetime, json, os, re, shlex, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runner as R  # noqa: E402

OUT = os.path.join(R.WS, "results", "scenarios")
UPDATER_APPS = "Library/Application Support/Microsoft/EdgeUpdater/apps"
SEED_ROOT = "/" + UPDATER_APPS  # system-wide; per user it's <home>/UPDATER_APPS
SCOPES = ("system", "user")
SEED_VERSIONS = {"system": "1.0.0.0", "user": "1.0.0.1"}  # distinct, so inventory rows tell the copies apart
SEED_VERSION = SEED_VERSIONS["system"]
MARKER = ".fma-soak-seed"
# bundle id -> the channel folder EdgeUpdater keeps that app's versions in. Copilot's is from #61840 and its install
# script (mscopilot-*); Edge's install script removes msedge-* copies. An EdgeUpdater app missing here is reported
# as skipped by `daily`, so it gets added rather than silently untested.
CHANNELS = {"com.microsoft.m365copilot": "mscopilot-stable", "com.microsoft.edgemac": "msedge-stable"}
# bundle id -> scope -> why that copy's results are recorded, not findings. #62064 keeps Copilot's per-user
# EdgeUpdater copies in the patch policy on purpose: Copilot registers with EdgeUpdater --system, and only the
# system-wide folder has been seen on real hosts. Open question on #61840, whose expected behavior names per-user too.
RECORD_ONLY = {"com.microsoft.m365copilot": {
    "user": "#62064 checks Copilot's per-user EdgeUpdater copies on purpose (registered --system); open on #61840"}}
INVENTORY_TIMEOUT = 900
# osquery's apps table reads Spotlight and LaunchServices, not the disk, and the soak hosts have Spotlight indexing off
# (860, 2026-12-17): an unregistered copy is invisible to osquery and Fleet. EdgeUpdater's own copies are registered.
LSREGISTER = "/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
# sets $u (console user) and $h (their home); scripts run as root
CONSOLE_SH = ("u=$(stat -f%Su /dev/console 2>/dev/null); "
              "h=$(dscl . -read \"/Users/$u\" NFSHomeDirectory 2>/dev/null | sed 's/^NFSHomeDirectory: //')")


def eligible(manifest):
    """(bundle_id, channel, None) when the app can run the scenario, else (bundle_id, None, why)."""
    v = (manifest.get("versions") or [{}])[0]
    refs = manifest.get("refs", {})
    scripts = "\n".join(refs.get(v.get(k, ""), "") for k in ("install_script_ref", "uninstall_script_ref"))
    m = re.search(r"\bbundle_identifier\s*=\s*'([A-Za-z0-9._-]+)'", v.get("queries", {}).get("exists", ""))
    bundle = m.group(1) if m else None
    if "EdgeUpdater" not in scripts:
        return bundle, None, "not an EdgeUpdater app"
    if not bundle:
        return None, None, "exists query isn't a plain bundle_identifier match"
    if bundle not in CHANNELS:
        return bundle, None, f"no EdgeUpdater channel folder known for {bundle} (add it to aged.CHANNELS)"
    return bundle, CHANNELS[bundle], None


def check_channel(channel):
    if not re.fullmatch(r"[A-Za-z0-9._-]+", channel or "") or channel in (".", ".."):
        raise ValueError(f"bad channel folder {channel!r}")


def seed_script(src, bundle, channel, scope):
    """Clone src (the app Fleet installed) into the scope's EdgeUpdater folder as SEED_VERSIONS[scope] and register it
    with LaunchServices (as root, so osquery sees it). The per-user copy, and any folder created for it, belong to the
    console user. Prints "seeded <path>"."""
    check_channel(channel)
    q = shlex.quote
    ver, app = SEED_VERSIONS[scope], os.path.basename(src.rstrip("/"))
    if scope == "user":
        where = f"""{CONSOLE_SH}
[ -n "$u" ] && [ "$u" != root ] && [ -d "$h" ] || {{ echo "seed: no console user"; exit 7; }}
root="$h"/{q(UPDATER_APPS)}"""
    else:
        where = f"root={q(SEED_ROOT)}; u="
    return f"""#!/bin/sh
# scope: {scope}
src={q(src)}
{where}
ver_dir="$root"/{q(channel)}/{q(ver)}; dst="$ver_dir"/{q(app)}
[ "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$src/Contents/Info.plist" 2>/dev/null)" = {q(bundle)} ] \\
  || {{ echo "seed: $src isn't {bundle}"; exit 2; }}
top="$ver_dir"; while [ ! -d "$(dirname "$top")" ]; do top=$(dirname "$top"); done
[ -d "$ver_dir" ] && top="$ver_dir"
mkdir -p "$ver_dir" && touch "$ver_dir/{MARKER}" || exit 3
rm -rf "$dst"
/bin/cp -Rc "$src" "$dst" 2>/dev/null || /usr/bin/ditto "$src" "$dst" || exit 4
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString {ver}" -c "Set :CFBundleVersion {ver}" \\
  "$dst/Contents/Info.plist" || exit 5
[ -z "$u" ] || chown -R "$u" "$top" || exit 8
{q(LSREGISTER)} -f "$dst" || {{ echo "seed: lsregister failed"; exit 6; }}
echo "seeded $dst"
"""


def remove_script(channel, seeds=()):
    """Unregister and remove only version folders holding MARKER in the channel folder, system-wide and in the
    console user's home, then folders that left empty. seeds: the run's seed paths, unregistered even when the app's
    own install or uninstall script already deleted them, so LaunchServices keeps no entry. Prints "seed removed
    <dir>" per folder and "seed clean"."""
    check_channel(channel)
    q = shlex.quote
    unregs = "\n".join(f"unreg {q(p)}" for p in seeds if p) or ":"
    return f"""#!/bin/sh
ls={q(LSREGISTER)}; ch={q(channel)}
unreg() {{ [ -x "$ls" ] && "$ls" -u "$1" >/dev/null 2>&1; return 0; }}
{unregs}
clean() {{
  r="$1"; c="$r/$ch"
  for m in "$c"/*/{MARKER}; do
    [ -f "$m" ] || continue
    d=$(dirname "$m")
    for a in "$d"/*.app; do [ -d "$a" ] && unreg "$a"; done
    rm -rf "$d" && echo "seed removed $d"
  done
  e=$(dirname "$r"); rmdir "$c" "$r" "$e" "$(dirname "$e")" 2>/dev/null
  return 0
}}
clean {q(SEED_ROOT)}
{CONSOLE_SH}
[ -n "$u" ] && [ "$u" != root ] && [ -d "$h" ] && clean "$h"/{q(UPDATER_APPS)}
echo "seed clean"
"""


def inventory_wait(host, tid, done, timeout=None, sleep=None):
    """Refetch, then poll Fleet's installed_versions for the title until done(versions, version -> installed_paths).
    Returns (reached, versions, paths)."""
    timeout, sleep = timeout or INVENTORY_TIMEOUT, sleep or time.sleep
    R.api("POST", f"/hosts/{host}/refetch")
    t0, vs, paths = time.time(), [], {}
    while time.time() - t0 < timeout:
        sleep(30)
        rows = (R.host_sw(host, tid) or {}).get("installed_versions") or []
        vs, paths = [r.get("version") for r in rows], {}
        for r in rows:
            paths.setdefault(r.get("version") or "", []).extend(r.get("installed_paths") or [])
        if vs and done(vs, paths):
            return True, vs, paths
    return False, vs, paths


def listed(seed, paths):
    return seed["path"] in (paths.get(seed["version"]) or [])


def judge(rec, pkg_ver, find, record_only=None):
    """Findings from what the run observed (rec keys written by steps). record_only: scope -> reason; a finding that
    comes only from those scopes' copies goes to rec["recorded"] instead of the findings."""
    record_only = record_only or {}
    seeds = rec.get("seeds") or {}
    sysd, user = seeds.get("system") or {}, seeds.get("user") or {}

    def report(scopes, shape, msg):
        if scopes and all(x in record_only for x in scopes):
            rec.setdefault("recorded", []).append(
                {"shape": shape, "msg": msg, "why": "; ".join(sorted({record_only[x] for x in scopes}))})
        else:
            find(shape, msg)

    if sysd.get("patched_with") is False:
        report(["system"], "S1", f"patched query fails with EdgeUpdater's old copy at {sysd['path']} beside {pkg_ver}: "
                                 f"the patch policy flags an up-to-date host (#61840 shape)")
    elif user.get("patched_with") is False:
        report(["user"], "S1", f"patched query fails with EdgeUpdater's per-user old copy at {user['path']} beside "
                               f"{pkg_ver} (the system-wide copy alone passes): the patch policy flags an up-to-date "
                               f"host (#61840 shape)")
    if "inventory_with_seed_seen" not in rec:  # stopped before the inventory step; its own finding says why
        return
    missing = [k for k, x in seeds.items()
               if x.get("seen_by_osquery", True) and not listed(x, rec.get("inventory_paths_with_seed") or {})]
    if missing:
        report(missing, "harness", f"Fleet's inventory never listed the seeded copies at "
                                   f"{', '.join(seeds[k]['path'] for k in missing)} after a refetch: the aged-host "
                                   f"checks after it prove nothing")
    if rec.get("inventory_with_seed_seen") is False:  # a judged copy is missing: nothing after it can be judged
        return
    if rec.get("update_over_seed_status") != "installed":
        find("install", f"update over the seeded copies ended as {rec.get('update_over_seed_status')}")
        return
    after = rec.get("inventory_paths_after_update") or {}
    left = [k for k, x in seeds.items() if listed(x, after)]
    # an older copy in inventory is a seed's only while the installed version is there too; otherwise it's the app's
    current = pkg_ver in (rec.get("inventory_after_update") or [])
    R.inventory_findings(rec.get("inventory_after_update") or [], pkg_ver, rec.get("patched_after_update"), False,
                         rec, lambda shape, msg: report(left if current else None, shape, msg), after)
    if rec.get("patched_after_update") is False:
        still = [k for k, x in seeds.items() if x.get("seen_after_update")]
        report(still, "S1", f"after Fleet updated over EdgeUpdater's old copies, the patched query still fails"
                            + (f" ({', '.join(seeds[k]['path'] for k in still)} still there)" if still else "")
                            + ": the update never clears (#61840 shape)")


def steps(host, tid, rec, find, v, exists_q, patched_q, bundle, channel, record_only=None):
    """Install, seed, update over the seeds; writes what it sees into rec for judge(). Returns early when a step
    leaves nothing to check (its own finding says why). The inventory wait needs only the judged copies; a
    record_only copy Fleet doesn't list is recorded and the run goes on."""
    R.install(host, tid, rec, "install")
    if rec.get("install_status") != "installed":
        find("install", f"install ended as {rec.get('install_status')}; nothing to age")
        return
    pkg_ver = ((R.host_sw(host, tid) or {}).get("software_package") or {}).get("version") or v["version"]
    if patched_q and pkg_ver != v["version"]:
        patched_q = patched_q.replace(f"'{v['version']}'", f"'{pkg_ver}'")
    ctx = R.context(host, exists_q) or {}
    if not ctx.get("path"):
        find("harness", "couldn't find the installed app's path to seed from")
        return
    seeds = rec["seeds"] = {}
    for scope in SCOPES:
        # raw: the per-user path holds the user name, which the scrubbed output replaces; finish() scrubs the record
        res = R.run_script(host, seed_script(ctx["path"], bundle, channel, scope), timeout=600, raw=True)
        m = re.search(r"^seeded (.+)$", res.get("raw_output") or "", re.M)
        if not m:
            find("harness", f"{scope} seeding failed: {(res.get('output') or res.get('error') or '')[-300:]}")
            return
        s = seeds[scope] = {"path": m.group(1).strip(), "version": SEED_VERSIONS[scope]}
        s["seen_by_osquery"] = R.present(host, f"SELECT 1 FROM apps WHERE path = {R.sql_str(s['path'])};")
        if not s["seen_by_osquery"]:
            msg = (f"osquery's apps table doesn't list the {scope} seeded copy at {s['path']} after registering it: "
                   f"the aged-host checks would prove nothing")
            if scope in (record_only or {}):
                rec.setdefault("recorded", []).append({"shape": "harness", "msg": msg, "why": record_only[scope]})
                continue
            find("harness", msg)
            return
        rec["package_version"] = pkg_ver  # from here on judge() has something to judge
        s["patched_with"] = R.present(host, patched_q) if patched_q else None  # this seed and the ones before it
    visible = {k: x for k, x in seeds.items() if x["seen_by_osquery"]}
    judged = [x for k, x in visible.items() if k not in (record_only or {})] or list(visible.values())
    seen, vs, paths = inventory_wait(host, tid, lambda vs, p: all(listed(x, p) for x in judged))
    rec.update(inventory_with_seed_seen=seen, inventory_with_seed=vs, inventory_paths_with_seed=paths)
    if not seen:
        return
    R.install(host, tid, rec, "update_over_seed")
    if rec.get("update_over_seed_status") != "installed":
        return
    for s in seeds.values():
        s["seen_after_update"] = R.present(host, f"SELECT 1 FROM apps WHERE path = {R.sql_str(s['path'])};")
    rec["patched_after_update"] = R.present(host, patched_q) if patched_q else None
    cleared, vs, paths = inventory_wait(host, tid, lambda vs, p: not any(listed(x, p) for x in judged))
    rec.update(inventory_cleared=cleared, inventory_after_update=vs, inventory_paths_after_update=paths)


def aged_host(slug, host):
    state = R.load_state(host)
    man = R.catalog_manifest(slug)
    v = man["versions"][0]
    rec = {"slug": slug, "host": host, "build": R.build(), "kind": "aged_host", "catalog_id": R.catalog_id(v),
           "catalog_version": v["version"], "seed_versions": SEED_VERSIONS,
           "started": datetime.datetime.now().isoformat(timespec="seconds"), "findings": [],
           "host_at_start": R.start_watch(host)}
    find = lambda shape, msg: rec["findings"].append({"shape": shape, "msg": msg})
    bundle, channel, why = eligible(man)
    if why:
        rec["outcome"] = f"skipped: {why}"
        return R.finish(rec)
    exists_q, patched_q = v["queries"]["exists"], v["queries"].get("patched", "")
    try:
        tid, _ = R.ensure_title(slug, state, host)
    except RuntimeError as e:
        find("add", str(e))
        rec["outcome"] = "findings"
        return R.finish(rec)
    rec["title_id"] = tid
    if R.present(host, exists_q):
        rec["outcome"] = "skipped: app already on host"
        return R.finish(rec)
    if not R.queue_idle(host):
        rec["outcome"] = f"skipped: the host's queue was still busy after {R.STEP_TIMEOUT // 60} min; nothing queued"
        return R.finish(rec)
    rec["seed_preclean"] = re.findall(r"seed removed (\S.*)", R.run_script(host, remove_script(channel), timeout=300).get("output") or "")
    key = f"{slug}@{host}"
    state = R.load_state(host)
    state["harness_installed"][key] = True; R.save_state(state, host)
    completed = False
    try:
        steps(host, tid, rec, find, v, exists_q, patched_q, bundle, channel, RECORD_ONLY.get(bundle))
        completed = True
    finally:
        if completed and rec.get("package_version"):
            judge(rec, rec["package_version"], find, RECORD_ONLY.get(bundle))
        elif not completed:
            find("harness", "the run stopped on an error before its checks finished")
        R.uninstall(host, tid, rec, "cleanup_uninstall")
        res = R.run_script(host, remove_script(channel, [x.get("path") for x in (rec.get("seeds") or {}).values()]),
                           timeout=300)
        rec["seed_removed_by_harness"] = re.findall(r"seed removed (\S.*)", res.get("output") or "")
        if "seed clean" not in (res.get("output") or ""):
            find("harness", f"seed cleanup didn't finish; check the {channel} folders under EdgeUpdater on {host}")
        state = R.load_state(host)
        if R.present(host, exists_q) is False:
            state["harness_installed"].pop(key, None); R.save_state(state, host)
        else:
            find("uninstall", "app still on host after cleanup uninstall")
        rec["outcome"] = "pass" if not rec["findings"] else "findings"
        if not completed:
            R.finish(rec)
    return R.finish(rec)


def edgeupdater_slugs():
    """macOS catalog slugs whose manifests mention EdgeUpdater, from the catalog runner reads (origin/main)."""
    out = subprocess.run(["git", "-C", R.REPO, "grep", "-l", "EdgeUpdater", "origin/main", "--",
                          "ee/maintained-apps/outputs/*/darwin.json"], capture_output=True, text=True).stdout
    return sorted(f"{p.split('/')[-2]}/darwin" for p in out.split())


def pick(slugs, day):
    """One slug a day, rotating."""
    return slugs[day.toordinal() % len(slugs)] if slugs else None


def daily(plat, force=False):
    host = R.CFG["hosts"][plat][0]
    day = datetime.date.today()
    path = os.path.join(OUT, f"{day.isoformat()}-aged-{plat}.json")
    if os.path.exists(path) and not force:
        print(f"aged {plat}: already ran today ({path})")
        return 0
    ready, skipped = [], {}
    for slug in edgeupdater_slugs():
        _, _, why = eligible(R.catalog_manifest(slug))
        (skipped.__setitem__(slug, why) if why else ready.append(slug))
    slug = pick([s for s in ready if s not in R.busy_slugs()], day)
    for s, why in skipped.items():
        print(f"aged {plat}: {s} skipped: {why}")
    rec = R.run(aged_host, slug, host) if slug else None
    os.makedirs(OUT, exist_ok=True)
    json.dump({"date": day.isoformat(), "host": host, "ready": ready, "skipped": skipped, "ran": slug,
               "outcome": (rec or {}).get("outcome"), "record": (rec or {}).get("record")}, open(path, "w"), indent=1)
    print(f"aged {plat}: ran {slug or 'nothing'}" + (f": {rec.get('outcome')}" if rec else ""))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("slug", help="an app slug, or 'daily'")
    ap.add_argument("--platform", choices=["darwin"], default="darwin")
    ap.add_argument("--host", type=int)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.slug == "daily":
        sys.exit(daily(a.platform, a.force))
    R.run(aged_host, a.slug, a.host or R.CFG["hosts"]["darwin"][0])
