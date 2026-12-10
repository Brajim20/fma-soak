"""RC intake: once per new revision on the instance, say what the build is, whether its UI bundle is current, and
whether the Fleet API calls the harness makes still work (RC intake, phase 1: identity, bundle, contract).

Why: Fleet 5 reached the soak instance on 2026-11-30 and every cycle failed within a second (root /version 410,
team_id, patch_software_title_id, software_package -> packages). Telling harness breaks from app findings took
reading the failures one by one. This answers it per build, before anyone reads a digest.

  python3 intake.py              # new revision? identity + bundle + contract, write the report; else nothing
  python3 intake.py --force      # the same for the current revision even if it was already done
  python3 intake.py --probe [--contract F]   # contract probe only, printed; exit 1 on a break (teeth, local checks)
  python3 intake.py --alert      # CI: comment the report on the "New Fleet build" issue, open "Harness contract
                                 #     break" on a break. Alert only: it never pauses the chain or edits triage.json.
  --name NAME                    # state and reports per instance (default "soak"): a local run against a dev server
                                 # passes e.g. --name dev and its own FLEET_URL/fleet/host, and keeps out of the
                                 # soak's files

Writes results/intake/<name>/<rev>.md and .json and results/state/intake-<name>.json. In CI only the watch job runs
it, so those files have one writer (results.sh's merge rule).

The probe never changes anything: GETs, and 'reject' probes that send the harness's own keys with ids that can't
exist. If a reject probe that creates something is ever accepted, its cleanup removes what it made and the probe
fails loudly.
"""
import argparse, datetime, json, os, re, subprocess, sys, urllib.error, urllib.request, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runner as R  # noqa: E402

CONTRACT = os.path.join(HERE, "contract.json")
RES = os.path.join(R.WS, "results")
ZERO_UUID = "00000000-0000-0000-0000-000000000000"
GH_API = "https://api.github.com/repos/fleetdm/fleet"
AREAS = [("frontend/", "frontend"), ("ee/maintained-apps/", "FMA catalog"),
         ("server/datastore/mysql/migrations/", "migrations"), ("ee/server/", "ee server"), ("server/", "server"),
         ("orbit/", "fleetd"), ("cmd/", "cmd"), ("ee/", "ee other"), ("docs/", "docs")]
BUILD_ISSUE = "New Fleet build"
BREAK_ISSUE = "Harness contract break"


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


# ---------- C: contract probe ----------

def load_contract(path=None):
    with open(path or CONTRACT) as f:
        return json.load(f)


def lookup(d, path):
    """Value at a dotted path, where 'x[]' steps into the first element of list x. (found, value). A list that is
    empty makes the rest unverifiable: (None, None)."""
    cur = d
    for part in path.split("."):
        is_list = part.endswith("[]")
        key = part[:-2] if is_list else part
        if not isinstance(cur, dict) or key not in cur:
            return False, None
        cur = cur[key]
        if is_list:
            if not isinstance(cur, list):
                return False, None
            if not cur:
                return None, None
            cur = cur[0]
    return True, cur


def check_fields(d, fields):
    """(missing, unverified): a field is missing when no alternative of it is there; unverified when the only
    alternatives that could hold it sit under an empty list."""
    missing, unverified = [], []
    for f in fields:
        results = [lookup(d, alt)[0] for alt in f.split("|")]
        if any(r is True for r in results):
            continue
        (unverified if any(r is None for r in results) else missing).append(f)
    return missing, unverified


def removal(status, body, markers):
    """Fleet's own words that a name the harness used is gone: 410 Gone, or the removed-name message."""
    msg = str((body or {}).get("message", "")) + " " + json.dumps((body or {}).get("errors") or [])
    if status == 410:
        return f"410 Gone: {str((body or {}).get('message', ''))[:200]}"
    hit = next((m for m in markers if m in msg), None)
    return f"{status}: {msg.strip()[:240]}" if hit else None


def fill(x, ctx):
    """Placeholders in a path, body or form: '{fleet}' as a whole value becomes the int."""
    if isinstance(x, str):
        if re.fullmatch(r"\{\w+\}", x) and x[1:-1] in ctx:
            return ctx[x[1:-1]]
        return re.sub(r"\{(\w+)\}", lambda m: str(ctx.get(m.group(1), m.group(0))), x)
    if isinstance(x, dict):
        return {k: fill(v, ctx) for k, v in x.items()}
    if isinstance(x, list):
        return [fill(v, ctx) for v in x]
    return x


def multipart(method, path, form):
    """A multipart form, the way runner.patch_pkg sends it."""
    b = uuid.uuid4().hex
    body = ("".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in form.items())
            + f"--{b}--\r\n").encode()
    req = urllib.request.Request(R.BASE + path, method=method, data=body,
                                 headers={"Authorization": "Bearer " + R.TOKEN, "User-Agent": "fleet-qa-fma-soak",
                                          "Content-Type": "multipart/form-data; boundary=" + b})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, {"message": raw[:300].decode(errors="replace")}
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        return 0, {"message": f"{type(e).__name__}: {e}"}


def context():
    """Values for the placeholders. A title in the soak fleet comes from the FMA list; none -> probes that need
    one are skipped, not failed."""
    hosts = R.CFG.get("hosts", {})
    host = (hosts.get("darwin") or hosts.get("windows") or [0])[0]
    ctx = {"fleet": R.FID, "host": host, "zero_uuid": ZERO_UUID}
    st, d = R.api("GET", f"/software/fleet_maintained_apps?fleet_id={R.FID}&per_page=500", tries=2)
    if st == 200:
        tid = next((a.get("software_title_id") for a in d.get("fleet_maintained_apps") or [] if a.get("software_title_id")), None)
        if tid:
            ctx["title"] = tid
    return ctx


def cleanup(kind, body, ctx):
    """Undo a reject probe that Fleet accepted. Only the policy probe can create anything."""
    if kind == "policy":
        pid = ((body or {}).get("policy") or {}).get("id")
        if pid:
            st, _ = R.api("POST", "/policies/delete", {"ids": [pid]}, tries=2)
            return f"created policy {pid}; delete answered {st}"
    return "nothing to undo"


def run_probe(p, ctx, markers):
    """One probe -> {"id", "call", "result": pass|break|unexpected|skipped|error, "detail"}."""
    out = {"id": p["id"], "call": p["call"]}
    if p.get("needs") and p["needs"] not in ctx:
        return {**out, "result": "skipped", "detail": f"no {p['needs']} in the soak fleet to probe with"}
    method, path = p["call"].split(" ", 1)
    path = fill(path, ctx)
    if "form" in p:
        st, d = multipart(method, path, fill(p["form"], ctx))
    else:
        body = fill(p["body"], ctx) if "body" in p else None
        st, d = R.api(method, path, body, timeout=60, tries=2)
    d = d if isinstance(d, dict) else {"message": str(d)}
    gone = removal(st, d, markers)
    if gone:
        return {**out, "result": "break", "detail": f"removed: {gone}"}
    if st == 0:
        return {**out, "result": "error", "detail": f"no answer: {d.get('message')}"[:300]}
    if st in (401, 403):
        # the token, not the contract: a refusal for auth proves nothing about the keys or fields
        return {**out, "result": "error", "detail": f"auth {st}: {str(d.get('message'))[:200]}"}
    expect = p["expect"]
    if expect == "ok":
        if not 200 <= st < 300:
            return {**out, "result": "unexpected", "detail": f"{st}: {str(d.get('message'))[:240]}"}
        missing, unverified = check_fields(d, p.get("fields", []))
        if missing:
            return {**out, "result": "break", "detail": f"fields gone: {', '.join(missing)}"}
        note = f"unverified (empty list): {', '.join(unverified)}" if unverified else ""
        return {**out, "result": "pass", "detail": note}
    if expect == "reject":
        if 200 <= st < 300:
            undo = cleanup(p.get("cleanup"), d, ctx)
            return {**out, "result": "unexpected", "detail": f"accepted ({st}) a request that must be refused; {undo}"}
        if st >= 500:
            return {**out, "result": "unexpected", "detail": f"{st}: {str(d.get('message'))[:240]}"}
        return {**out, "result": "pass", "detail": f"refused {st}"}
    return {**out, "result": "pass", "detail": f"{st}"}  # expect "any": only a removal counts


def probe(contract=None):
    c = load_contract(contract)
    ctx = context()
    return [run_probe(p, ctx, c["markers"]) for p in c["probes"]]


# ---------- A: identity ----------

def gh(path):
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    h = {"Accept": "application/vnd.github+json", "User-Agent": "fleet-qa-fma-soak"}
    if tok:
        h["Authorization"] = "Bearer " + tok
    try:
        with urllib.request.urlopen(urllib.request.Request(GH_API + path, headers=h), timeout=120) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {}
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as e:
        return 0, {"message": str(e)}


PR_RE = re.compile(r"\(#(\d+)\)|Merge pull request #(\d+)")


def area(f):
    return next((name for prefix, name in AREAS if f.startswith(prefix)), "other")


def summarize_range(cmp):
    """What a GitHub compare says about prev...cur: commits, PRs, files by area. The API returns at most 250 commits
    and 300 files, so a big jump (4.x -> 5.0) is marked truncated and the area counts are a lower bound."""
    commits = cmp.get("commits") or []
    files = [f["filename"] for f in cmp.get("files") or []]
    prs = sorted({int(a or b) for c in commits for a, b in PR_RE.findall(c["commit"]["message"].split("\n")[0])})
    areas = {}
    for f in files:
        areas[area(f)] = areas.get(area(f), 0) + 1
    total = cmp.get("total_commits", len(commits))
    return {"status": cmp.get("status"), "ahead_by": cmp.get("ahead_by"), "behind_by": cmp.get("behind_by"),
            "total_commits": total, "prs": prs, "areas": areas, "files": len(files),
            "truncated": total > len(commits) or len(files) >= 300,
            "frontend": any(f.startswith("frontend/") for f in files)}


def range_of(prev, cur):
    if not prev:
        return {"status": "first build seen"}
    st, cmp = gh(f"/compare/{prev}...{cur}")
    if st != 200:
        return {"status": f"unknown (compare answered {st}: {prev[:10]} may be gone from fleetdm/fleet)"}
    return summarize_range(cmp)


# ---------- B: bundle ----------

BUNDLE_RE = re.compile(r'(?:src|href)="[^"]*/assets/(bundle-[0-9a-f]+\.(?:js|css))"')


def bundle():
    """The content-hashed entry bundle names the instance serves now: {"js": ..., "css": ...} or {"error": ...}."""
    url = R.CFG["instance"].rstrip("/") + "/"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fleet-qa-fma-soak"}), timeout=60) as r:
            html = r.read().decode(errors="replace")
    except Exception as e:  # noqa: BLE001 — any failure is just "unknown" here
        return {"error": f"{type(e).__name__}: {e}"[:200]}
    names = BUNDLE_RE.findall(html)
    return {"js": next((n for n in names if n.endswith(".js")), None),
            "css": next((n for n in names if n.endswith(".css")), None)}


def bundle_verdict(prev_b, cur_b, rng):
    """stale: the range changed frontend/ but the instance still serves the previous build's entry bundle."""
    if not prev_b or cur_b.get("error") or prev_b.get("error"):
        return "n/a", "no earlier bundle to compare" if not prev_b else f"unknown: {cur_b.get('error') or prev_b.get('error')}"
    same = cur_b.get("js") == prev_b.get("js")
    if rng.get("frontend") and same:
        return "stale", f"frontend/ changed in this range but the entry bundle is still {cur_b.get('js')}"
    if same:
        return "same", "no frontend change in range" if "frontend" in rng else "entry bundle unchanged"
    return "new", f"{prev_b.get('js')} -> {cur_b.get('js')}"


# ---------- report ----------

MARK = {"pass": "✅", "break": "❌", "unexpected": "⚠️", "skipped": "⏭️", "error": "⚠️"}


def verdict(probes):
    bad = [p for p in probes if p["result"] == "break"]
    odd = [p for p in probes if p["result"] in ("unexpected", "error")]
    return ("break" if bad else "odd" if odd else "ok"), bad, odd


def render(rep):
    v, bad, odd = verdict(rep["probes"])
    rng, b = rep["range"], rep["bundle"]
    n_pass = sum(p["result"] == "pass" for p in rep["probes"])
    head = {"ok": "✅ Harness contract holds", "odd": "⚠️ Harness contract: unexpected answers",
            "break": "❌ Harness contract BROKEN"}[v]
    L = [f"## New build: {rep['version']} ({rep['revision'][:10]})", "",
         f"Was {rep['prev_version'] or '—'} ({(rep['prev'] or '—')[:10]}) · branch `{rep.get('branch') or '?'}` · "
         f"first seen {rep['seen']}", ""]
    if "total_commits" in rng:
        trunc = " (truncated: GitHub lists 250 commits / 300 files at most)" if rng["truncated"] else ""
        areas = ", ".join(f"{k} {n}" for k, n in sorted(rng["areas"].items(), key=lambda x: -x[1])) or "none"
        L.append(f"**Range:** {rng['total_commits']} commits, {len(rng['prs'])} PRs, {rng['files']} files{trunc} — {areas}")
    else:
        L.append(f"**Range:** {rng['status']}")
    L += ["", f"**{head}** — {n_pass}/{len(rep['probes'])} probes pass", ""]
    for p in bad + odd:
        L.append(f"- {MARK[p['result']]} `{p['call']}` — {p['detail']}")
    skipped = [p for p in rep["probes"] if p["result"] == "skipped"]
    for p in skipped:
        L.append(f"- ⏭️ `{p['call']}` — {p['detail']}")
    bv, bd = rep["bundle_verdict"]
    bmark = {"stale": "⚠️ Bundle STALE", "new": "✅ Bundle new", "same": "✅ Bundle unchanged", "n/a": "➖ Bundle"}[bv]
    L += ["", f"**{bmark}** — {bd}"]
    if bv == "stale":
        L.append("UI behavior on this build needs a marker-string check before it counts as a finding.")
    if v == "break":
        L += ["", "Soak records from this build that fail on the calls above are harness problems, not app findings. "
              "Nothing was paused or relabelled (alert only)."]
    L += ["", f"RC gate for the soak apps: `results/rc-report-{rep['revision'][:10]}.md` after the canaries rerun.",
          f"PRs in range: {', '.join('#' + str(n) for n in rng.get('prs', [])[:60]) or '—'}"
          + (" …" if len(rng.get("prs", [])) > 60 else "")]
    return "\n".join(L) + "\n"


# ---------- state, alert, main ----------

def paths(name):
    return (os.path.join(RES, "state", f"intake-{name}.json"), os.path.join(RES, "intake", name))


def gh_issue(title, body):
    num = subprocess.run(["gh", "issue", "list", "--state", "open", "--search", f'"{title}" in:title', "--json", "number",
                          "--jq", ".[0].number // empty"], capture_output=True, text=True).stdout.strip()
    if num:
        subprocess.run(["gh", "issue", "comment", num, "--body", body], check=True)
    else:
        subprocess.run(["gh", "issue", "create", "--title", title, "--body", body], check=True)


def alert(rep, md):
    run = os.environ.get("GITHUB_RUN_ID")
    tail = f"\n\nRun: {os.environ.get('GITHUB_SERVER_URL')}/{os.environ.get('GITHUB_REPOSITORY')}/actions/runs/{run}" if run else ""
    gh_issue(BUILD_ISSUE, md + tail)
    v, bad, _ = verdict(rep["probes"])
    if v == "break":
        body = (f"**{rep['version']} ({rep['revision'][:10]})** broke {len(bad)} harness call(s):\n\n"
                + "\n".join(f"- `{p['call']}` — {p['detail']}" for p in bad)
                + "\n\nFix the harness before reading soak findings from this build as app bugs." + tail)
        gh_issue(BREAK_ISSUE, body)


def intake(name="soak", force=False, do_alert=False):
    state_f, out_dir = paths(name)
    state = json.load(open(state_f)) if os.path.exists(state_f) else {"builds": {}}
    st, v = R.api("GET", "/version", timeout=30, tries=2)
    if st != 200 or not isinstance(v, dict) or not v.get("revision"):
        print(f"intake: can't read the build ({st}): {v.get('message') if isinstance(v, dict) else v}")
        return 2
    cur, prev = v["revision"], state.get("last_rev")
    if cur == prev and not force:
        print(f"intake: {v['version']} ({cur[:10]}) already done")
        return 0
    if cur == prev:
        prev = state.get("prev_rev")
    prev_info = state["builds"].get(prev or "", {})
    rng = range_of(prev, cur)
    b = bundle()
    probes = probe()
    rep = {"version": v["version"], "revision": cur, "branch": v.get("branch"), "seen": now(),
           "prev": prev, "prev_version": prev_info.get("version"), "range": rng, "bundle": b,
           "bundle_verdict": bundle_verdict(prev_info.get("bundle"), b, rng), "probes": probes}
    md = render(rep)
    os.makedirs(out_dir, exist_ok=True)
    json.dump(rep, open(os.path.join(out_dir, f"{cur[:10]}.json"), "w"), indent=1)
    open(os.path.join(out_dir, f"{cur[:10]}.md"), "w").write(md)
    state["builds"][cur] = {"version": v["version"], "seen": rep["seen"], "bundle": b,
                            "contract": verdict(probes)[0]}
    state.update({"last_rev": cur, "prev_rev": prev})
    os.makedirs(os.path.dirname(state_f), exist_ok=True)
    json.dump(state, open(state_f, "w"), indent=1)
    print(md)
    if do_alert:
        alert(rep, md)
    return 1 if verdict(probes)[0] == "break" else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="soak")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--alert", action="store_true")
    ap.add_argument("--contract", help="another contract file (--probe only): the pre-Fleet-5 teeth fixture")
    a = ap.parse_args()
    if a.probe:
        probes = probe(a.contract)
        for p in probes:
            print(f"{MARK[p['result']]} {p['result']:<10} {p['call']:<62} {p['detail']}")
        v = verdict(probes)[0]
        print(f"contract: {v}")
        sys.exit(1 if v == "break" else 0)
    sys.exit(intake(a.name, a.force, a.alert))


if __name__ == "__main__":
    main()
