#!/usr/bin/env python3
"""L0 catalog audit for Fleet-maintained apps (fleetdm/fleet#55961).

Reads the FMA catalog from a git ref (default origin/main, which is what Fleet
servers download), runs checks, and writes results/audit-<date>.json + .md.

  python3 audit.py                 offline checks only (seconds)
  python3 audit.py --network       + freshness, URL and SHA-256 checks
  python3 audit.py --network --hash-sample 20

Checks (tracker task -> escapes):
  1.2 duplicates        #53287
  1.3 freshness         #52746 #55546   (--network)
  1.4 url + sha256      #55360          (--network)
  1.5 script stability  #51577
  1.6 version shape     #50968
  1.7 windows scope     #50857 #51138
  1.8 collisions        #51299 #57051   (macOS bundle IDs here; Windows names in names.py)
  1.11 successor pkg    #58816 #51801   (--network; winget_health.py)
  1.12 dormant source   #58817          (--network)
  1.13 publisher drift  #58817          (--network)
  1.14 updater caches   #52609 #61840
"""
import argparse, datetime, hashlib, json, os, re, subprocess, sys, urllib.request, urllib.error
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cmp_to_key

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import settings
import winget_health as WH
CFG = json.load(open(os.path.join(HERE, "..", "config.json")))  # catalog-only: no instance settings needed
REPO = settings.catalog_repo({**CFG, **(json.load(open(os.path.join(HERE, "..", "config.local.json"))) if os.path.exists(os.path.join(HERE, "..", "config.local.json")) else {})})  # the fleet checkout (CI: sparse clone)
OUT_DIR = "ee/maintained-apps/outputs"
IN_DIR = "ee/maintained-apps/inputs"
UA = {"User-Agent": "fleet-qa-fma-audit"}


# ---------- catalog loading ----------

def git(*args):
    return subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=True, check=True).stdout


def load_catalog(ref):
    """Return (sha, apps, manifests, inputs) for the given ref."""
    sha = git("rev-parse", "--short", ref).strip()
    apps = json.loads(git("show", f"{ref}:{OUT_DIR}/apps.json"))["apps"]
    paths = [p for p in git("ls-tree", "-r", "--name-only", ref, OUT_DIR, IN_DIR).split() if p.endswith(".json")]
    # one `git cat-file --batch` call instead of ~2,900 `git show`s
    proc = subprocess.run(["git", "-C", REPO, "cat-file", "--batch"], input="".join(f"{ref}:{p}\n" for p in paths).encode(),
                          capture_output=True, check=True)
    blobs, buf, pos = {}, proc.stdout, 0
    for p in paths:
        nl = buf.index(b"\n", pos)
        size = int(buf[pos:nl].split()[2])
        blobs[p] = buf[nl + 1:nl + 1 + size].decode("utf-8", errors="replace")
        pos = nl + 1 + size + 1  # content is followed by a newline
    manifests, inputs = {}, {}
    for a in apps:
        base, plat = a["slug"].split("/")
        m = blobs.get(f"{OUT_DIR}/{base}/{plat}.json")
        if m:
            manifests[a["slug"]] = json.loads(m)
        src = "homebrew" if plat == "darwin" else "winget"
        i = blobs.get(f"{IN_DIR}/{src}/{base}.json")
        if i:
            inputs[a["slug"]] = json.loads(i)
    return sha, apps, manifests, inputs


def last_changed(ref, slug):
    base, plat = slug.split("/")
    out = git("log", "-1", "--format=%cs", ref, "--", f"{OUT_DIR}/{base}/{plat}.json").strip()
    return out or None


# ---------- version helpers ----------

def vparts(v):
    """Split a version into comparable parts: digit runs as ints, letter runs as strings ("1.23b" -> 1, 23, "b")."""
    return [int(p) if p.isdigit() else p for p in re.findall(r"\d+|[a-z]+", str(v).split(",")[0].lower())]


def same_release(ours, up):
    """8.12.36 vs 8.12.36.40, or 1.2 vs 1.2.0: the catalog keeps fewer parts than upstream."""
    a, b = vparts(ours), vparts(up)
    return len(b) >= len(a) and b[:len(a)] == a


def vcmp(a, b):
    pa, pb = vparts(a), vparts(b)
    for x, y in zip(pa, pb):
        if x == y:
            continue
        if isinstance(x, int) and isinstance(y, int):
            return -1 if x < y else 1
        return -1 if str(x) < str(y) else 1
    return (len(pa) > len(pb)) - (len(pa) < len(pb))


def vnorm(v):
    return ".".join(str(p) for p in vparts(v))


# ---------- offline checks ----------

def check_duplicates(apps):
    """1.2: same display name under different slug bases (shows as two entries, #53287),
    and one slug base carrying different names per platform."""
    by_name, by_base = defaultdict(set), defaultdict(set)
    for a in apps:
        base = a["slug"].split("/")[0]
        by_name[a["name"].strip().lower()].add(a["slug"])
        by_base[base].add(a["name"])
    out = []
    for name, slugs in by_name.items():
        bases = {s.split("/")[0] for s in slugs}
        if len(bases) > 1:
            out.append({"kind": "same_name_different_slug", "name": name, "slugs": sorted(slugs)})
    # The UI strips " for macOS|Mac|Windows" when that's the only difference (FleetMaintainedAppsTable.tsx),
    # so only flag names that still differ after stripping.
    suffix = re.compile(r" for (macOS|Mac|Windows)$")
    for base, names in by_base.items():
        if len({suffix.sub("", n) for n in names}) > 1:
            out.append({"kind": "same_slug_different_name", "slug_base": base, "names": sorted(names)})
    return out


def check_bundle_collisions(manifests):
    """1.8: macOS apps whose exists queries look for the same bundle identifier, so each detects the other's app
    (inventory, patch policy and "installed" all cross over; #51299 shape). Windows name collisions are in names.py."""
    by_bundle = defaultdict(set)
    for slug, m in manifests.items():
        if not slug.endswith("/darwin"):
            continue
        q = (m.get("versions") or [{}])[0].get("queries", {}).get("exists", "")
        for b in re.findall(r"bundle_identifier\s*=\s*'([^']+)'", q, re.I):
            by_bundle[b.lower()].add(slug)
    return [{"bundle_identifier": b, "slugs": sorted(s)} for b, s in sorted(by_bundle.items()) if len(s) > 1]


# Vendor updaters that keep older copies of the app bundle where osquery's apps table finds them. Fleet offers an
# update when any inventoried copy is older than the installer, and an apps-based patched query fails on it, so every
# app one of these updaters serves needs its cache excluded. Edge got the exclusion (#52652); Copilot, served by the
# same EdgeUpdater, didn't, and the soak's short cycles never let the updater run (#61840). `marker`: text an app's
# install or uninstall script contains when the app uses the updater; `cache`: the path its patched query must exclude.
# App-specific exclusions (Docker's .back, Syncovery's nested apps, Teleport's ~/.tsh/bin) aren't shared, so they
# aren't listed.
UPDATER_CACHES = [
    {"updater": "Microsoft EdgeUpdater", "marker": "EdgeUpdater",
     "cache": "/Library/Application Support/Microsoft/EdgeUpdater/", "escapes": "#52609 #61840"},
    {"updater": "Webex upgrades", "marker": "Webexteams_upgrades",
     "cache": "/Library/Application Support/Cisco Spark/Webexteams_upgrades_", "escapes": "#47440"},
    {"updater": "FluidVoice rollback backups", "marker": "RollbackBackups",
     "cache": "/Library/Application Support/Fluid/RollbackBackups/", "escapes": "—"},
]


def excludes(literal, cache):
    """True when `path NOT LIKE literal` keeps rows under `cache` out: the literal names the cache or a part of it
    ('%EdgeUpdater%'), or something narrower inside it."""
    core = literal.replace("\\", "")
    pieces = [x for x in core.split("%") if x]
    return bool(pieces) and (all(x in cache for x in pieces) or core.strip("%").startswith(cache))


def check_updater_exclusions(manifests):
    """1.14: macOS apps whose scripts show they use a vendor updater from UPDATER_CACHES, with a patched query that
    reads the apps table without excluding that updater's cache: the patch policy fails, and Fleet keeps offering an
    update, on hosts where the updater has kept an older copy."""
    out = []
    for slug, m in sorted(manifests.items()):
        if not slug.endswith("/darwin") or not m.get("versions"):
            continue
        v = m["versions"][0]
        patched = v.get("queries", {}).get("patched", "")
        if not re.search(r"\bFROM\s+apps\b", patched, re.I):
            continue
        refs = m.get("refs", {})
        scripts = "\n".join(refs.get(v.get(k, ""), "") for k in ("install_script_ref", "uninstall_script_ref"))
        literals = re.findall(r"\bNOT\s+LIKE\s+'([^']*)'", patched, re.I)
        for u in UPDATER_CACHES:
            if u["marker"] in scripts and not any(excludes(lit, u["cache"]) for lit in literals):
                out.append({"slug": slug, "kind": "updater_cache_not_excluded", "updater": u["updater"],
                            "cache": u["cache"], "escapes": u["escapes"]})
    return out


def check_shared_installers(manifests):
    """1.10: two FMAs on the same platform whose installers are the same bytes (same SHA-256) or the same URL.
    A fleet that adds both gets two installers with one hash, and every GitOps run that touches that hash then
    fails ("cannot have multiple installers with the same hash ... on one team"), in that fleet and any other fleet
    using the same installer. Product keeps the error on purpose (#42446), so the catalog must never ship such a pair:
    Word/Excel/PowerPoint sharing the Office installer is how customers got stuck."""
    groups = defaultdict(list)
    for s, m in manifests.items():
        v = (m.get("versions") or [{}])[0]
        plat = s.rsplit("/", 1)[1]
        if v.get("sha256") not in ("no_check", "", None):
            groups[(plat, "sha256", v["sha256"])].append(s)
        if v.get("installer_url"):
            groups[(plat, "url", v["installer_url"])].append(s)
    out, seen = [], set()
    for (plat, kind, key), slugs in sorted(groups.items()):
        if len(slugs) > 1 and tuple(sorted(slugs)) not in seen:
            seen.add(tuple(sorted(slugs)))
            out.append({"kind": "shared_installer", "platform": plat, "by": kind, "key": key, "slugs": sorted(slugs)})
    return out


def check_versions(manifests):
    """1.6: version shape and ordering inside each manifest."""
    out = []
    for slug, m in manifests.items():
        vs = [v.get("version", "") for v in m.get("versions", [])]
        for v in vs:
            if not v or v.lower() in ("latest", "unknown"):
                out.append({"slug": slug, "kind": "no_real_version", "version": v})
            elif not re.match(r"^\d", v):
                out.append({"slug": slug, "kind": "version_not_numeric_start", "version": v})
        if len(vs) > 1 and any(vcmp(vs[i], vs[i + 1]) < 0 for i in range(len(vs) - 1)):
            out.append({"slug": slug, "kind": "versions_not_newest_first", "versions": vs})
    return out


def check_version_regressions(ref, manifests, days):
    """1.6: compare each app's version with the catalog `days` ago; a lower version now is a red flag."""
    old_sha = git("rev-list", "-1", f"--before={days} days ago", ref).strip()
    if not old_sha:
        return [], None
    _, _, old_manifests, _ = load_catalog(old_sha)
    out = []
    for slug, m in manifests.items():
        o = old_manifests.get(slug)
        if not o or not m.get("versions") or not o.get("versions"):
            continue
        new, old = m["versions"][0]["version"], o["versions"][0]["version"]
        if vcmp(new, old) < 0:
            out.append({"slug": slug, "kind": "version_went_down", "from": old, "to": new})
    return out, old_sha[:10]


def check_scripts(manifests):
    """1.5: scripts that hardcode the version change on every release, which is what tripped the
    auto-update cron's 'admin edited this script' logic (#51577). Also installer extension sanity."""
    out = []
    for slug, m in manifests.items():
        if not m.get("versions"):
            continue
        v = m["versions"][0]
        ver, refs = v.get("version", ""), m.get("refs", {})
        for kind in ("install_script_ref", "uninstall_script_ref"):
            body = refs.get(v.get(kind, ""), "")
            if ver and len(ver) >= 3 and ver in body:
                lines = [l.strip() for l in body.splitlines() if ver in l][:2]
                out.append({"slug": slug, "kind": f"{kind.split('_')[0]}_script_hardcodes_version", "version": ver, "lines": lines})
            if not body:
                out.append({"slug": slug, "kind": f"{kind.split('_')[0]}_script_missing"})
    return out


def check_windows_scope(inputs):
    """1.7: Windows apps whose installer scope is user land under SYSTEM's profile when fleetd installs them."""
    out = []
    for slug, i in inputs.items():
        if slug.endswith("/windows") and str(i.get("installer_scope", "")).lower() == "user":
            out.append({"slug": slug, "kind": "user_scope_installer", "package_identifier": i.get("package_identifier")})
    return out


def check_frozen(ref, inputs):
    """1.3: inputs marked `frozen` are skipped by the nightly ingest without an error. #55546 was a freeze
    that outlived its reason. List each one with when (and in which commit) it was frozen."""
    out, today, edge = [], datetime.date.today(), shallow_edge()
    for slug, i in sorted(inputs.items()):
        if not i.get("frozen"):
            continue
        base, plat = slug.split("/")
        src = "homebrew" if plat == "darwin" else "winget"
        log = git("log", "--format=%H %cs %s", "-S", '"frozen"', ref, "--", f"{IN_DIR}/{src}/{base}.json").strip().splitlines()
        # the newest commit that changed the flag set the current freeze: an app is often unfrozen and frozen again
        # (Adobe Acrobat Pro 6 times since 2025-12; the oldest commit dated its 2026-12-01 freeze to 2025-12-02)
        first = log[0].split(" ", 2) if log else None
        if first and first[0] in edge:
            # CI's clone is shallow (--shallow-since 10 days), so a freeze older than the clone shows up in the
            # boundary commit: 44 apps were dated to #59701 (2026-11-24), unrelated. Only a lower bound is known.
            f = {"slug": slug, "kind": "frozen_input", "frozen_since": None, "frozen_before": first[1],
                 "days_frozen": None, "days_frozen_min": (today - datetime.date.fromisoformat(first[1])).days,
                 "commit": None}
        else:
            f = {"slug": slug, "kind": "frozen_input",
                 "frozen_since": first[1] if first else None,
                 "days_frozen": (today - datetime.date.fromisoformat(first[1])).days if first else None,
                 "commit": f"{first[0][:8]} {first[2][:70]}" if first else None}
        f.update(version_moved(ref, f"{OUT_DIR}/{base}/{plat}.json", edge, today))
        out.append(f)
    return out


def version_moved(ref, path, edge, today):
    """When the output's version last changed. A frozen input can still be looked after by hand: Evernote's
    (frozen since 2026-02 because Homebrew's cask stopped at 10.105.4) is bumped from the vendor's release notes
    every week or so, while Claude for Windows sat on 4.4212.0 for a month (#60163). Same shallow-clone caveat as
    the freeze date: a change in the boundary commit (or none in the clone) is only a lower bound."""
    try:
        cur = json.loads(git("show", f"{ref}:{path}"))["versions"][0]["version"]
    except (subprocess.CalledProcessError, ValueError, KeyError, IndexError):
        return {"version": None, "version_since": None, "days_version_unchanged": None}
    log = git("log", "--format=%H %cs", "-G", r'^ *"version": *"', ref, "--", path).strip().splitlines()
    last = log[0].split(" ") if log else None
    if not last or last[0] in edge:
        # creating the file adds the version line, so only a shallow clone ends without a dated change
        oldest = last[1] if last else min(git("log", "--format=%cs", ref, "--", path).split() or [today.isoformat()])
        return {"version": cur, "version_since": None, "version_before": oldest,
                "days_version_unchanged": None,
                "days_version_unchanged_min": (today - datetime.date.fromisoformat(oldest)).days}
    return {"version": cur, "version_since": last[1],
            "days_version_unchanged": (today - datetime.date.fromisoformat(last[1])).days}


def mark_frozen_upstream(frozen, ups):
    """Each frozen input's upstream (Homebrew cask / winget) version, and whether ours is level with it. A freeze
    on an app upstream hasn't moved either costs nothing yet: Whispering's 7.11.0 (frozen 2026-07-30 to keep the
    checksum of a re-uploaded DMG) is still its latest release. A failed lookup leaves level_with_upstream None.
    A version matching the build Homebrew serves older macOS releases counts as level (Itsycal 0.15.15: the
    newer build needs macOS 27, and an FMA carries one version); upstream_older_macos records which build."""
    for f in frozen:
        src, up, *rest = ups.get(f["slug"], (None, None))
        f["upstream_source"], f["upstream"] = src, up
        ok = up is not None and not str(up).startswith("ERR") and f.get("version")
        f["level_with_upstream"] = not_behind(f["version"], up) if ok else None
        old = older_macos_build(f["version"], rest[0]) if ok and rest and not f["level_with_upstream"] else None
        if old:
            f["level_with_upstream"], f["upstream_older_macos"] = True, old


def shallow_edge():
    """Full hashes of a shallow clone's boundary commits (their parents weren't fetched); empty for a full clone."""
    try:
        p = git("rev-parse", "--git-path", "shallow").strip()
        with open(p if os.path.isabs(p) else os.path.join(REPO, p)) as fh:
            return set(fh.read().split())
    except (OSError, subprocess.CalledProcessError):
        return set()


def hashless(manifests):
    return sorted(s for s, m in manifests.items() if m.get("versions") and m["versions"][0].get("sha256") in ("no_check", "", None))


# ---------- network checks ----------

def blind_spots(ref, manifests, inputs):
    """Apps the fleetdm/fleet validator checks least: hashless installers, apps whose version check the validator
    skips (its per-app fallbacks in cmd/maintained-apps/validate), and cask tokens the Homebrew ingester special-cases.
    The soak sampler gives these a share of its picks (soak/sample.py), since the soak's own exists/patched checks are
    the only real coverage they get. Read from the source on every run, so new special cases join automatically."""
    out = defaultdict(list)
    for s in hashless(manifests):
        out[s].append("no_check sha256")
    def src(path):
        try:
            return git("show", f"{ref}:{path}")
        except subprocess.CalledProcessError:
            return ""
    mac_ids = set(re.findall(r'uniqueAppIdentifier == "([^"]+)"', src("cmd/maintained-apps/validate/darwin.go")))
    win_names = set(re.findall(r'appName == "([^"]+)"', src("cmd/maintained-apps/validate/windows.go")))
    ing = src("ee/maintained-apps/ingesters/homebrew/ingester.go")
    tokens = set(re.findall(r'[Tt]oken == "([^"]+)"', ing)) | set(re.findall(r'case "([^"]+)"', ing))
    for slug, i in inputs.items():
        if slug.endswith("/darwin") and i.get("unique_identifier") in mac_ids:
            out[slug].append("validator skips its version check")
        if slug.endswith("/windows") and (i.get("name") in win_names or i.get("unique_identifier") in win_names):
            out[slug].append("validator skips its version check")
        if slug.endswith("/darwin") and i.get("token") in tokens:
            out[slug].append("ingester special-cases its cask")
    return {s: r for s, r in sorted(out.items()) if s in manifests}


def check_hashless_drift(manifests, sample, rotation_days):
    """1.9: hashless (`no_check`) installers have no hash anywhere: not in CI, not on the server, which records
    whatever it downloads. Hash a rotating slice and remember it per app and catalog version
    (results/state/hashless-hashes.json); the same version serving different bytes later is a finding, since hosts
    on the "same" version then got different installers. Some vendors re-sign or rebuild in place, so a hit needs
    a look before it's a bug."""
    path = os.path.join(HERE, "..", "results", "state", "hashless-hashes.json")
    seen = json.load(open(path)) if os.path.exists(path) else {}
    day = datetime.date.today().toordinal() % rotation_days
    todays = [s for i, s in enumerate(hashless(manifests)) if i % rotation_days == day][:sample]
    def work(s):
        v = manifests[s]["versions"][0]
        h = hashlib.sha256()
        p = subprocess.Popen(["curl", "-s", "-f", "-L", "-m", "600", v["installer_url"]], stdout=subprocess.PIPE)
        for chunk in iter(lambda: p.stdout.read(1 << 20), b""):
            h.update(chunk)
        return s, v["version"], (h.hexdigest() if p.wait() == 0 else None), p.returncode
    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(work, todays))
    out, today = [], datetime.date.today().isoformat()
    for s, ver, sha, rc in got:
        if not sha:
            out.append({"slug": s, "kind": "download_failed", "error": f"curl exit {rc}"})
            continue
        e = seen.setdefault(s, {}).setdefault(ver, {"sha256": sha, "first_seen": today})
        e["last_seen"] = today
        if e["sha256"] != sha:
            out.append({"slug": s, "kind": "hashless_bytes_changed", "version": ver, "was": e["sha256"], "now": sha,
                        "first_seen": e["first_seen"]})
            e.setdefault("changes", []).append({"date": today, "sha256": sha})
            e["sha256"] = sha
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(seen, open(path, "w"), indent=1)
    return out, todays


def http_json(url, headers=None, timeout=20):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def brew_latest(token):
    return brew_lookup(token)[0]


def brew_lookup(token):
    """(version, older_macos_builds). A cask split by macOS release (Itsycal since 2026-10-18: 0.15.15 for
    macOS 26 and older, 0.29.0 for macOS 27+) reports its newest build as `version`; the builds it serves
    older releases are in `variations`. Only arm64_<release> variations count, so a cask whose Intel build
    lags (an arch split, not an OS split) doesn't hide a stale Apple silicon version."""
    try:
        d = http_json(f"https://formulae.brew.sh/api/cask/{token}.json")
    except Exception as e:
        return f"ERR {type(e).__name__}", frozenset()
    v = d.get("version")
    older = {x.get("version") for k, x in (d.get("variations") or {}).items()
             if k.startswith("arm64_") and not k.endswith("_linux") and isinstance(x, dict)
             and x.get("version") and x.get("version") != v}
    return v, frozenset(older)


def older_macos_build(ours, older):
    """The build Homebrew serves older macOS releases that ours matches, or None."""
    return next((o for o in older if not_behind(ours, o) and not_behind(o, ours)), None)


WINGET = WH.Winget(os.path.join(HERE, "..", "results", "winget-added.json"))  # shared with winget_health


def winget_latest(pkg_id):
    """Highest version folder under manifests/<l>/<Publisher>/<Name...> in microsoft/winget-pkgs."""
    path = WH.pkg_path(pkg_id)
    ds = WINGET.dirs(path)
    if ds is None:
        return "ERR not found"
    # Folders are either versions (holding *.yaml) or child packages (Adobe/Acrobat/Pro/2020, Google/Chrome/Dev).
    # Try candidates newest-first and accept the first that holds manifests.
    cands = sorted((d for d in ds if re.match(r"^\d", d)), key=cmp_to_key(vcmp), reverse=True)
    for d in cands[:4]:
        q = subprocess.run(["gh", "api", f"repos/microsoft/winget-pkgs/contents/{path}/{d}", "--jq", '[.[] | select(.name|endswith(".yaml"))] | length'],
                           capture_output=True, text=True)
        if q.returncode == 0 and q.stdout.strip() not in ("", "0"):
            return d
    return "ERR no versions"


def not_behind(ours, up):
    """True when our version is at least upstream's (or upstream only says "latest")."""
    return str(up) == "latest" or vnorm(up) == vnorm(ours) or vcmp(up, ours) <= 0 or same_release(ours, up)


def check_freshness(ref, apps, manifests, inputs, lag_days, upstream=None):
    """1.3: compare with upstream (Homebrew cask / winget) and flag macOS/Windows divergence. `upstream`, if given,
    is filled with {slug: (source, upstream version or "ERR ...")} for every app looked up."""
    jobs = {}
    for a in apps:
        s, i = a["slug"], inputs.get(a["slug"], {})
        if s.endswith("/darwin") and i.get("token"):
            jobs[s] = ("brew", i["token"])
        elif s.endswith("/windows") and i.get("package_identifier"):
            jobs[s] = ("winget", i["package_identifier"])
    def work(item):
        s, (src, key) = item
        up, older = brew_lookup(key) if src == "brew" else (winget_latest(key), frozenset())
        return s, src, up, older
    with ThreadPoolExecutor(12) as ex:
        found = list(ex.map(work, jobs.items()))
    if upstream is not None:
        upstream.update({s: (src, up, older) for s, src, up, older in found})
    results = [(s, src, up) for s, src, up, _ in found]
    stale, errors, today = [], [], datetime.date.today()
    for s, src, up, older in found:
        ours = manifests.get(s, {}).get("versions", [{}])[0].get("version", "")
        if up is None or str(up).startswith("ERR"):
            errors.append({"slug": s, "source": src, "error": up})
            continue
        if not_behind(ours, up) or older_macos_build(ours, older):
            continue
        changed = last_changed(ref, s)
        age = (today - datetime.date.fromisoformat(changed)).days if changed else None
        if age is None or age >= lag_days:
            stale.append({"slug": s, "kind": "behind_upstream", "source": src, "ours": ours, "upstream": up,
                          "catalog_unchanged_days": age, "frozen": bool(inputs.get(s, {}).get("frozen"))})
    # #52746 shape: Windows behind macOS on the same version scheme, and winget itself has nothing newer
    # (upstream drift Fleet can't pick up). Vendors releasing on different days is not flagged.
    up_by_slug = {s: up for s, _, up in results}
    by_base = defaultdict(dict)
    for s, m in manifests.items():
        if m.get("versions"):
            by_base[s.split("/")[0]][s.split("/")[1]] = m["versions"][0]["version"]
    diverge = []
    for b, v in by_base.items():
        if "darwin" not in v or "windows" not in v:
            continue
        mac, win = vparts(v["darwin"]), vparts(v["windows"])
        if len(mac) != len(win) or not mac or mac[0] != win[0] or vcmp(v["windows"], v["darwin"]) >= 0:
            continue
        wup = up_by_slug.get(f"{b}/windows")
        if wup and not str(wup).startswith("ERR") and vcmp(wup, v["windows"]) <= 0:
            diverge.append({"slug_base": b, "darwin": v["darwin"], "windows": v["windows"], "winget_latest": wup})
    return stale, diverge, errors


def head(url):
    """First byte via curl (system certificate store, plain curl user agent). A 403 here can still mean a
    vendor that only serves browsers; those go to manual check, never worked around."""
    # -g: installer URLs can contain [ ] (CodeMeter), which curl would otherwise treat as a glob
    r = subprocess.run(["curl", "-g", "-s", "-o", "/dev/null", "-L", "-r", "0-0", "-m", "30", "-w", "%{http_code} %{content_type}", url],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return f"ERR curl exit {r.returncode}" + (" (host not found)" if r.returncode == 6 else "")
    code, _, ctype = (r.stdout or "0").partition(" ")
    # an installer URL that answers with a web page means the download moved; a pinned SHA-256 can't match it
    if int(code) < 400 and ctype.lower().startswith("text/html"):
        return "HTML page instead of an installer"
    return int(code)


def check_urls(manifests):
    """1.4: every installer URL answers."""
    items = [(s, m["versions"][0]["installer_url"]) for s, m in manifests.items() if m.get("versions") and m["versions"][0].get("installer_url")]
    ok = lambda st: isinstance(st, int) and st < 400
    with ThreadPoolExecutor(12) as ex:
        res = list(ex.map(lambda it: (it[0], it[1], head(it[1])), items))
    # retry failures one at a time so parallel load and slow vendors don't count as broken
    out = []
    for s, u, st in res:
        if ok(st):
            continue
        st2 = head(u)
        if ok(st2):
            continue
        # Only a host that no longer resolves is conclusive. A 404, 403 or web page to curl can be the vendor
        # treating curl differently from Fleet's server: Rocket and Vanilla 404 to curl but added fine through
        # Fleet (hash matched), and so did Comet, Fetch and jamovi, which serve curl a web page (2026-10-29).
        # Those are suspects to confirm by adding the app through Fleet.
        dead = "host not found" in str(st2)
        html = str(st2).startswith("HTML page") or st2 in (404, 410)
        blocked = st2 in (401, 403)
        kind = ("url_dead" if dead else "url_html_confirm_via_fleet" if html
                else "url_blocked_needs_manual_check" if blocked else "url_unreachable")
        out.append({"slug": s, "kind": kind, "url": u, "status": st2})
    return out


def check_hashes(manifests, sample, rotation_days):
    """1.4: download and hash a rotating slice of hashed apps; over `rotation_days` every app is covered."""
    hashed = sorted(s for s, m in manifests.items() if m.get("versions") and m["versions"][0].get("sha256") not in ("no_check", "", None))
    day = datetime.date.today().toordinal() % rotation_days
    todays = [s for i, s in enumerate(hashed) if i % rotation_days == day][:sample]
    def work(s):
        v = manifests[s]["versions"][0]
        h = hashlib.sha256()
        p = subprocess.Popen(["curl", "-s", "-f", "-L", "-m", "600", v["installer_url"]], stdout=subprocess.PIPE)
        for chunk in iter(lambda: p.stdout.read(1 << 20), b""):
            h.update(chunk)
        if p.wait() != 0:
            return {"slug": s, "kind": "download_failed", "error": f"curl exit {p.returncode}"}
        got = h.hexdigest()
        return None if got == v["sha256"] else {"slug": s, "kind": "sha256_mismatch", "expected": v["sha256"], "got": got}
    with ThreadPoolExecutor(4) as ex:
        res = [r for r in ex.map(work, todays) if r]
    return res, todays


# ---------- report ----------

def write_report(rep):
    os.makedirs(os.path.join(HERE, "..", "results"), exist_ok=True)
    stamp = rep["run_at"][:10]
    jp = os.path.join(HERE, "..", "results", f"audit-{stamp}.json")
    mp = os.path.join(HERE, "..", "results", f"audit-{stamp}.md")
    json.dump(rep, open(jp, "w"), indent=1)
    L = [f"# FMA catalog audit — {stamp}", "",
         f"Catalog: `{rep['ref']}` @ `{rep['sha']}` · {rep['counts']['apps']} apps "
         f"({rep['counts']['darwin']} macOS, {rep['counts']['windows']} Windows) · network checks: {'on' if rep['network'] else 'off'}", "",
         "| Check | Findings | Escapes |", "|---|---|---|"]
    for key, label, esc in [("duplicates", "1.2 Duplicate entries", "#53287"),
                            ("behind_upstream", "1.3 Behind upstream", "#52746 #55546"),
                            ("frozen_inputs", "1.3 Frozen inputs (ingest skips them silently)", "#55546"),
                            ("platform_divergence", "1.3 Windows behind macOS, winget has nothing newer", "#52746"),
                            ("successor_package", "1.11 Winget package superseded by its parent package", "#58816 #51801"),
                            ("dormant_source", "1.12 Winget package dormant while macOS moved", "#58817"),
                            ("publisher_drift", "1.13 Winget publisher differs from the query's", "#58817"),
                            ("url_dead", "1.4 Installer host no longer exists", "#55360"),
                            ("url_html_confirm_via_fleet", "1.4 URL returns 404 or a web page to curl (confirm by adding via Fleet)", "#55360"),
                            ("url_unreachable", "1.4 Installer URL unreachable after retry", "#55360"),
                            ("url_blocked_needs_manual_check", "1.4 URL refuses non-browser clients (check by hand)", "#55360"),
                            ("hash_problems", "1.4 SHA-256 mismatch / download failed", "#55360"),
                            ("hashless_drift", "1.9 Hashless installer changed bytes under the same version", "—"),
                            ("script_missing", "1.5 Install/uninstall script missing", "#51577"),
                            ("version_shape", "1.6 Version shape / order", "#50968"),
                            ("version_went_down", "1.6 Version went down", "#50968 #55546"),
                            ("windows_user_scope", "1.7 Windows user-scope installers", "#50857 #51138"),
                            ("bundle_collisions", "1.8 macOS apps detecting the same bundle ID", "#51299 #57051"),
                            ("shared_installers", "1.10 FMAs sharing one installer (breaks GitOps for fleets with both)", "#42446"),
                            ("updater_cache_not_excluded", "1.14 Vendor updater keeps old copies the patched query doesn't exclude", "#52609 #61840")]:
        v = rep["checks"].get(key)
        L.append(f"| {label} | {'—' if v is None else len(v)} | {esc} |")
    L += ["", f"Hashless (`no_check`) apps: {len(rep['hashless'])} · "
          f"apps the fleetdm/fleet validator checks least (sampled first by the soak): {len(rep.get('blind_spots', {}))} · "
          f"scripts that hardcode their version (expected, context only): {rep.get('scripts_hardcoding_version', 0)}"
          + (f" · freshness lookups that failed: {len(rep.get('freshness_errors', []))}" if rep['network'] else ""), ""]
    for key, items in rep["checks"].items():
        if not items:
            continue
        L += [f"## {key}", ""]
        for it in items[:60]:
            L.append("- " + ", ".join(f"{k}: {v}" for k, v in it.items() if k != "lines") +
                     (f" — `{it['lines'][0][:100]}`" if it.get("lines") else ""))
        if len(items) > 60:
            L.append(f"- … {len(items) - 60} more in the JSON")
        L.append("")
    open(mp, "w").write("\n".join(L))
    return jp, mp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="origin/main")
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--network", action="store_true")
    ap.add_argument("--hash-sample", type=int, default=0, help="max apps to download+hash this run")
    ap.add_argument("--history-days", type=int, default=7)
    a = ap.parse_args()
    if not a.no_fetch and a.ref.startswith("origin/"):
        subprocess.run(["git", "-C", REPO, "fetch", "-q", "origin", a.ref.split("/", 1)[1]], check=False)
    sha, apps, manifests, inputs = load_catalog(a.ref)
    rep = {"run_at": datetime.datetime.now().isoformat(timespec="seconds"), "ref": a.ref, "sha": sha, "network": a.network,
           "counts": {"apps": len(apps), "darwin": sum(x["platform"] == "darwin" for x in apps),
                      "windows": sum(x["platform"] == "windows" for x in apps), "manifests": len(manifests), "inputs": len(inputs)},
           "hashless": hashless(manifests), "blind_spots": blind_spots(a.ref, manifests, inputs), "checks": {}}
    c = rep["checks"]
    c["duplicates"] = check_duplicates(apps)
    c["version_shape"] = check_versions(manifests)
    c["version_went_down"], rep["history_ref"] = check_version_regressions(a.ref, manifests, a.history_days)
    sf = check_scripts(manifests)
    # Hardcoded versions are expected since #52057 (the cron compares against the previous manifest's
    # script), so they're a count for context, not findings.
    c["script_missing"] = [x for x in sf if x["kind"].endswith("_missing")]
    rep["scripts_hardcoding_version"] = len([x for x in sf if "hardcodes" in x["kind"]])
    c["windows_user_scope"] = check_windows_scope(inputs)
    c["bundle_collisions"] = check_bundle_collisions(manifests)
    c["shared_installers"] = check_shared_installers(manifests)
    c["updater_cache_not_excluded"] = check_updater_exclusions(manifests)
    c["frozen_inputs"] = check_frozen(a.ref, inputs)
    c["missing_manifest"] = [{"slug": x["slug"]} for x in apps if x["slug"] not in manifests]
    if a.network:
        ups = {}
        c["behind_upstream"], c["platform_divergence"], rep["freshness_errors"] = check_freshness(
            a.ref, apps, manifests, inputs, CFG["audit"]["freshness_lag_days"], upstream=ups)
        mark_frozen_upstream(c["frozen_inputs"], ups)
        c["successor_package"], c["dormant_source"], c["publisher_drift"], rep["winget_health_errors"], rep["winget_quiet"] = WH.check(
            apps, manifests, inputs, WINGET, lambda s: last_changed(a.ref, s),
            dormant_days=CFG["audit"].get("dormant_days", 180), dormant_days_alone=CFG["audit"].get("dormant_days_alone", 365),
            ignore=CFG["audit"].get("winget_ignore"))
        WINGET.save()
        urls = check_urls(manifests)
        for k in ("url_dead", "url_html_confirm_via_fleet", "url_unreachable", "url_blocked_needs_manual_check"):
            c[k] = [x for x in urls if x["kind"] == k]
        if a.hash_sample:
            c["hash_problems"], rep["hashed_today"] = check_hashes(manifests, a.hash_sample, CFG["audit"]["full_hash_rotation_days"])
            c["hashless_drift"], rep["hashless_hashed_today"] = check_hashless_drift(
                manifests, a.hash_sample, CFG["audit"]["full_hash_rotation_days"])
    jp, mp = write_report(rep)
    print(open(mp).read().split("\n## ")[0])
    print(f"\nreport: {mp}\njson:   {jp}")


if __name__ == "__main__":
    main()
