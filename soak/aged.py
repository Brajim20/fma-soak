"""Aged host: an app whose vendor updater has kept an older copy where osquery finds it (#61840).

Microsoft's EdgeUpdater keeps each version it downloads under
/Library/Application Support/Microsoft/EdgeUpdater/apps/<channel>/<version>/<App>.app. On a real host those copies
pile up over weeks; a soak cycle lasts minutes and installs only the newest version, so the updater never runs and
the copies never exist. Copilot passed 16 cycles while customers' hosts looped on updates.

This plants that state instead of waiting for it, once a day on the macOS primary, for one EdgeUpdater app:

  1. install the app through Fleet
  2. seed: clone the installed bundle into the updater's folder as version SEED_VERSION (marker file beside it) and
     register it with LaunchServices; osquery must then list it, or the run stops (harness finding)
  3. patched query with the seed present must pass (the catalog excludes the updater's folder)
  4. Fleet's inventory must list the seed after a refetch, or the scenario proves nothing (harness finding)
  5. update through Fleet over it (what the customer does when Fleet offers the update)
  6. after a refetch, inventory must no longer list an older copy (runner.inventory_findings, the UI's rule), and
     the patched query must pass: otherwise Fleet keeps offering an update that never clears
  7. uninstall through Fleet; remove any seed left, whatever happened

Seeds go only under the system-wide EdgeUpdater folder, in a version folder holding MARKER; cleanup removes only
version folders holding it in the run's own channel folder, then any folder it emptied. Each app has its own
channel, so runs of different apps on one host never remove each other's seed.

  python3 aged.py microsoft-365-copilot/darwin [--host H]   one run (with runner.run's retry)
  python3 aged.py daily --platform darwin                    what pass.sh runs: one app a day, rotating
"""
import argparse, datetime, json, os, re, shlex, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runner as R  # noqa: E402

OUT = os.path.join(R.WS, "results", "scenarios")
SEED_ROOT = "/Library/Application Support/Microsoft/EdgeUpdater/apps"
SEED_VERSION = "1.0.0.0"
MARKER = ".fma-soak-seed"
# bundle id -> the channel folder EdgeUpdater keeps that app's versions in. Copilot's is from #61840 and its install
# script (mscopilot-*); Edge's install script removes msedge-* copies. An EdgeUpdater app missing here is reported
# as skipped by `daily`, so it gets added rather than silently untested.
CHANNELS = {"com.microsoft.m365copilot": "mscopilot-stable", "com.microsoft.edgemac": "msedge-stable"}
INVENTORY_TIMEOUT = 900
# osquery's apps table reads Spotlight and LaunchServices, not the disk, and the soak hosts have Spotlight indexing off
# (860, 2026-12-17): an unregistered copy is invisible to osquery and Fleet. EdgeUpdater's own copies are registered.
LSREGISTER = "/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"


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


def seed_path(channel, app_path):
    return f"{SEED_ROOT}/{channel}/{SEED_VERSION}/{os.path.basename(app_path.rstrip('/'))}"


def seed_script(src, dst, bundle):
    """Clone src (the app Fleet installed) to dst and relabel it SEED_VERSION. Prints "seeded <dst>"."""
    q = shlex.quote
    return f"""#!/bin/sh
src={q(src)}; dst={q(dst)}; ver_dir=$(dirname "$dst")
[ "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$src/Contents/Info.plist" 2>/dev/null)" = {q(bundle)} ] \\
  || {{ echo "seed: $src isn't {bundle}"; exit 2; }}
mkdir -p "$ver_dir" && touch "$ver_dir/{MARKER}" || exit 3
rm -rf "$dst"
/bin/cp -Rc "$src" "$dst" 2>/dev/null || /usr/bin/ditto "$src" "$dst" || exit 4
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString {SEED_VERSION}" -c "Set :CFBundleVersion {SEED_VERSION}" \\
  "$dst/Contents/Info.plist" || exit 5
{q(LSREGISTER)} -f "$dst" || {{ echo "seed: lsregister failed"; exit 6; }}
echo "seeded $dst"
"""


def remove_script(channel, seed=None):
    """Unregister and remove only version folders holding MARKER under SEED_ROOT/<channel>, then folders that left
    empty. seed: the run's seed path, unregistered even when the app's own install or uninstall script already
    deleted it, so LaunchServices keeps no entry for it. Prints "seed removed <dir>" per folder and "seed clean"."""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", channel or "") or channel in (".", ".."):
        raise ValueError(f"bad channel folder {channel!r}")
    q = shlex.quote
    return f"""#!/bin/sh
root={q(SEED_ROOT)}; c="$root"/{q(channel)}; ls={q(LSREGISTER)}
unreg() {{ [ -x "$ls" ] && "$ls" -u "$1" >/dev/null 2>&1; return 0; }}
{"unreg " + q(seed) if seed else ":"}
for m in "$c"/*/{MARKER}; do
  [ -f "$m" ] || continue
  d=$(dirname "$m")
  for a in "$d"/*.app; do [ -d "$a" ] && unreg "$a"; done
  rm -rf "$d" && echo "seed removed $d"
done
rmdir "$c" 2>/dev/null; rmdir "$root" 2>/dev/null; rmdir "$(dirname "$root")" 2>/dev/null
echo "seed clean"
"""


def inventory_wait(host, tid, done, timeout=None, sleep=None):
    """Refetch, then poll Fleet's installed_versions for the title until done(versions). Returns
    (reached, versions, version -> installed_paths)."""
    timeout, sleep = timeout or INVENTORY_TIMEOUT, sleep or time.sleep
    R.api("POST", f"/hosts/{host}/refetch")
    t0, vs, paths = time.time(), [], {}
    while time.time() - t0 < timeout:
        sleep(30)
        rows = (R.host_sw(host, tid) or {}).get("installed_versions") or []
        vs, paths = [r.get("version") for r in rows], {}
        for r in rows:
            paths.setdefault(r.get("version") or "", []).extend(r.get("installed_paths") or [])
        if vs and done(vs):
            return True, vs, paths
    return False, vs, paths


def judge(rec, pkg_ver, find):
    """Findings from what the run observed (rec keys written by aged_host)."""
    seed = rec.get("seed_path")
    if rec.get("patched_with_seed") is False:
        find("S1", f"patched query fails with EdgeUpdater's old copy at {seed} beside {pkg_ver}: the patch policy "
                   f"flags an up-to-date host (#61840 shape)")
    if rec.get("inventory_with_seed_seen") is False:
        find("harness", f"Fleet's inventory never listed the seeded copy at {seed} after a refetch: the aged-host "
                        f"checks after it prove nothing")
        return
    if rec.get("update_over_seed_status") != "installed":
        find("install", f"update over the seeded copy ended as {rec.get('update_over_seed_status')}")
        return
    R.inventory_findings(rec.get("inventory_after_update") or [], pkg_ver, rec.get("patched_after_update"), False,
                         rec, find, rec.get("inventory_paths_after_update"))
    if rec.get("patched_after_update") is False:
        find("S1", f"after Fleet updated over EdgeUpdater's old copy, the patched query still fails: the update "
                   f"never clears (#61840 shape)")


def steps(host, tid, rec, find, v, exists_q, patched_q, bundle, channel):
    """Install, seed, update over the seed; writes what it sees into rec for judge(). Returns early when a step
    leaves nothing to check (its own finding says why)."""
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
    rec["seed_path"] = seed_path(channel, ctx["path"])
    res = R.run_script(host, seed_script(ctx["path"], rec["seed_path"], bundle), timeout=600)
    rec["seed_output"] = (res.get("output") or res.get("error") or "")[-300:]
    if "seeded " not in (res.get("output") or ""):
        find("harness", f"seeding failed: {rec['seed_output']}")
        return
    rec["seed_seen_by_osquery"] = R.present(host, f"SELECT 1 FROM apps WHERE path = {R.sql_str(rec['seed_path'])};")
    if not rec["seed_seen_by_osquery"]:
        find("harness", f"osquery's apps table doesn't list the seeded copy at {rec['seed_path']} after registering it: "
                        f"the aged-host checks would prove nothing")
        return
    rec["package_version"] = pkg_ver  # from here on judge() has something to judge
    rec["patched_with_seed"] = R.present(host, patched_q) if patched_q else None
    seen, vs, paths = inventory_wait(host, tid, lambda vs: SEED_VERSION in vs)
    rec.update(inventory_with_seed_seen=seen, inventory_with_seed=vs, inventory_paths_with_seed=paths)
    if not seen:
        return
    R.install(host, tid, rec, "update_over_seed")
    if rec.get("update_over_seed_status") != "installed":
        return
    rec["seed_on_disk_after_update"] = R.present(
        host, f"SELECT 1 FROM apps WHERE bundle_identifier = {R.sql_str(bundle)} "
              f"AND path LIKE {R.sql_str(SEED_ROOT + '/%')};")
    rec["patched_after_update"] = R.present(host, patched_q) if patched_q else None
    cleared, vs, paths = inventory_wait(host, tid, lambda vs: SEED_VERSION not in vs)
    rec.update(inventory_cleared=cleared, inventory_after_update=vs, inventory_paths_after_update=paths)


def aged_host(slug, host):
    state = R.load_state(host)
    man = R.catalog_manifest(slug)
    v = man["versions"][0]
    rec = {"slug": slug, "host": host, "build": R.build(), "kind": "aged_host", "catalog_id": R.catalog_id(v),
           "catalog_version": v["version"], "seed_version": SEED_VERSION,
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
        steps(host, tid, rec, find, v, exists_q, patched_q, bundle, channel)
        completed = True
    finally:
        if completed and rec.get("package_version"):
            judge(rec, rec["package_version"], find)
        elif not completed:
            find("harness", "the run stopped on an error before its checks finished")
        R.uninstall(host, tid, rec, "cleanup_uninstall")
        res = R.run_script(host, remove_script(channel, rec.get("seed_path")), timeout=300)
        rec["seed_removed_by_harness"] = re.findall(r"seed removed (\S.*)", res.get("output") or "")
        if "seed clean" not in (res.get("output") or ""):
            find("harness", f"seed cleanup didn't finish; check {SEED_ROOT} on {host}")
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
