"""The triage agent's work list (agent/triage-agent.sh): untriaged soak findings, one item per app.

  python3 triage_queue.py --out <dir> --state <state.json> [--max 10]   # <dir>/queue.json, records/, rules.json
  python3 triage_queue.py --assemble <dir>                               # apps/*/ -> decisions.json + DECISIONS.md
  python3 triage_queue.py --record-state <dir> --state <state.json>      # marks the decided apps as done

An item is an app with findings in the last `crosshost.window_days` days that triage.json doesn't cover: the latest
such record per host, the other host's rerun of it (crosshost.py) and each host's latest run of the app, so a later
clean run is visible. Apps already decided are skipped until a newer finding, or the other host's rerun, arrives.
Apps reproduced on both hosts come first, then the newest.

Before the agent sees an item, RULES try to settle it from the records alone (free, no model). An item a rule settles
goes to rules.json, not the queue, and doesn't count against --max. A rule needs evidence in the record, never a guess.
"""
import argparse, datetime, glob, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import digest as D


def untriaged(r):
    app = f"{r['slug']}@{r['host']}"
    return [f for f in r.get("findings", []) if f["shape"] != "harness"
            and not D.triage_match(app, f, r) and not D.triage_match(r["slug"], f, r)]


def rule_open_exit5(slug, by_host, reruns):
    """Windows install over the open app exits 5, and that's the only untriaged finding: the #57149 class."""
    if not slug.endswith("/windows"):
        return None
    for r in by_host.values():
        fs = untriaged(r)
        if not fs or any(not (f["shape"] == "S6" and "install over the open app ended as failed_install" in f["msg"])
                         for f in fs):
            return None
        if "exit code: 5" not in (r.get("open_reinstall_output_tail") or "").lower():
            return None
    return {"decision": "already-filed", "issue": "#57149",
            "summary": "install over the open app exits 5; the install script doesn't close the app first (#57149 class)",
            "hosts": sorted(by_host), "intended": "no: #57149 is open for this class",
            "triage_entry": {"added": datetime.date.today().isoformat(), "app": slug, "shape": "S6", "msg_contains": "install over the open app ended as failed_install",
                             "verdict": "#57149 class: install over the open app exits 5, the script doesn't close it first"}}


# Windows arch (x64 app on ARM, ARM64 app on x64) is settled before the queue: digest.arch_policy.
RULES = [rule_open_exit5]
R_CFG = json.load(open(os.path.join(D.WS, "config.json")))


def brief(r, out):
    """The record copied next to the queue (the agent never reads the results checkout, which is deleted after)."""
    dst = os.path.join("records", os.path.basename(r["_path"]))
    shutil.copy(r["_path"], os.path.join(out, dst))
    return {"record": dst, "host": r["host"], "kind": r.get("kind", "lifecycle"), "started": r["started"],
            "build": r.get("build"), "outcome": r["outcome"], "category": D.category(r),
            "findings": [f"[{f['shape']}] {f['msg']}" for f in r.get("findings", [])]}


def build(out, state, n, days):
    since = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat()
    recs = D.all_records()
    found, latest = {}, {}
    for r in recs:
        latest.setdefault(r["slug"], {})[r["host"]] = r
        if r["started"] >= since and D.category(r) == "findings" and not r.get("crosshost_of") and untriaged(r):
            found.setdefault(r["slug"], {})[r["host"]] = r
    items = []
    for slug, by_host in found.items():
        paths = {D.rel(r["_path"]) for r in by_host.values()}
        reruns = [r for r in recs if r.get("crosshost_of") in paths]
        # a decided app comes back when a newer finding or the other host's rerun arrives after the decision
        newest = max([r["started"] for r in by_host.values()] + [r["started"] for r in reruns])
        if state.get(slug, "") >= newest:
            continue
        items.append((slug, by_host, reruns, newest))
    items.sort(key=lambda x: (any(D.category(r) == "findings" for r in x[2]), x[3]), reverse=True)
    os.makedirs(os.path.join(out, "records"), exist_ok=True)
    q, ruled = [], []
    for slug, by_host, reruns, newest in items:
        hit = next((d for d in (rule(slug, by_host, reruns) for rule in RULES) if d), None)
        if hit:
            ruled.append(dict(hit, slug=slug, newest=newest, by="rule"))
            continue
        if len(q) >= n:
            continue
        name, plat = slug.split("/")
        q.append({"slug": slug, "platform": plat, "newest": newest,
                  "findings": [dict(brief(r, out), untriaged=[f"[{f['shape']}] {f['msg']}" for f in untriaged(r)])
                               for r in by_host.values()],
                  "other_host_reruns": [brief(r, out) for r in reruns],
                  "latest_run_per_host": {str(h): {"started": r["started"], "category": D.category(r)}
                                          for h, r in latest[slug].items()},
                  "catalog": {"output": f"ee/maintained-apps/outputs/{name}/{plat}.json",
                              "input": f"ee/maintained-apps/inputs/{'homebrew' if plat == 'darwin' else 'winget'}/{name}.json"}})
    json.dump(q, open(os.path.join(out, "queue.json"), "w"), indent=1)
    json.dump(ruled, open(os.path.join(out, "rules.json"), "w"), indent=1)
    shutil.copy(os.path.join(D.WS, "triage.json"), os.path.join(out, "triage.json"))
    print(f"{len(items)} undecided apps: {len(ruled)} settled by rules, {len(q)} queued for the agent "
          f"({len(items) - len(ruled) - len(q)} wait for the next run)")
    return q


def safe(slug):
    return slug.replace("/", "-").replace("@", "-")


def assemble(out):
    """apps/<slug>/decision.json (+ BUG_DRAFT_*.md, notes.md) from the per-app sessions, plus rules.json ->
    decisions.json and DECISIONS.md."""
    q = json.load(open(os.path.join(out, "queue.json")))
    ruled = json.load(open(os.path.join(out, "rules.json"))) if os.path.exists(os.path.join(out, "rules.json")) else []
    agent, missing = [], []
    for item in q:
        d = os.path.join(out, "apps", safe(item["slug"]))
        try:
            dec = json.load(open(os.path.join(d, "decision.json")))
        except (OSError, ValueError):
            missing.append(item["slug"])
            continue
        dec = dec[0] if isinstance(dec, list) else dec
        dec.update(slug=item["slug"], by="agent", dir=os.path.relpath(d, out))
        notes = os.path.join(d, "notes.md")
        dec["notes"] = open(notes).read().strip() if os.path.exists(notes) else ""
        drafts = sorted(glob.glob(os.path.join(d, "BUG_DRAFT_*.md")))
        # The review writes REJECTED_<name>.md and then decision.json last; a review session that dies in between
        # (2026-12-09 qgis@ltr/windows: REJECTED as #57552, then "session exited 1") left the draft and the agent's
        # "bug" call in place, and the rejected draft reached the inbox and Slack as "not reviewed". The REJECTED file
        # wins over a draft of the same name.
        rejected = sorted(glob.glob(os.path.join(d, "REJECTED_*.md")))
        gone = {os.path.basename(p)[len("REJECTED_"):] for p in rejected}
        drafts = [p for p in drafts if os.path.basename(p) not in gone and os.path.basename(p)[len("BUG_DRAFT_"):] not in gone]
        if rejected and not drafts and dec.get("decision") == "bug" and not dec.get("reviewed"):
            why = next((l.strip() for l in open(rejected[0]) if l.strip()), "")[:200]
            dec.update(decision="rejected-on-review",
                       reviewed=f"overturned: {why} (review session ended before writing decision.json)")
        dec["drafts"] = [os.path.relpath(p, out) for p in drafts]
        dec["titles"] = [next((l[6:].strip() for l in open(p) if l.startswith("Title:")), os.path.basename(p)) for p in drafts]
        agent.append(dec)
    alld = ruled + agent
    json.dump(alld, open(os.path.join(out, "decisions.json"), "w"), indent=1)
    bugs = [d for d in agent if d["decision"] == "bug"]
    needs = [d for d in agent if d["decision"] == "needs-you"]
    rest = [d for d in alld if d["decision"] not in ("bug", "needs-you")]
    for d in alld:  # what the review overturned stays visible
        if str(d.get("reviewed", "")).startswith("overturned"):
            d["summary"] = f"{d.get('summary', '')} (review overturned a bug call: {d['reviewed'][12:]})"
    L = [f"# FMA soak triage — {os.path.basename(out)}", "",
         f"{len(alld)} apps decided: **{len(bugs)} draft{'s' if len(bugs) != 1 else ''} ready**, **{len(needs)} need you**, "
         f"{len(rest)} settled ({len(ruled)} by rule, free)." + (f" Not finished, stay queued: {', '.join(missing)}." if missing else ""),
         ""]
    if bugs:
        L += ["## Drafts ready", ""]
        for d in bugs:
            for t, p in zip(d["titles"] or ["(no draft file)"], d["drafts"] or [""]):
                L.append(f"**[{t}]({p})**")
            L += [d.get("summary", ""), f"Reproduced on: {', '.join(map(str, hosts_of(d))) or '—'} · "
                  f"Review: {d.get('reviewed') or 'not reviewed (run ceiling)'}", ""]
            if d["notes"]:
                L += [d["notes"], ""]
    if needs:
        L += ["## Needs you", ""]
        for d in needs:
            L += [f"**{d['slug']}**: {d.get('summary', '')}", ""]
            if d["notes"]:
                L += [d["notes"], ""]
    if rest:
        L += ["## Settled", "", "| App | Decision | Why | Intended? | By |", "|---|---|---|---|---|"]
        for d in rest:
            dec = d["decision"] + (f" {d['issue']}" if d.get("issue") else "")
            L.append(f"| {d['slug']} | {dec} | {d.get('summary', '').replace('|', '/')} | "
                     f"{str(d.get('intended', '')).replace('|', '/')} | {d['by']} |")
        L.append("")
    open(os.path.join(out, "DECISIONS.md"), "w").write("\n".join(L))
    print(f"{len(alld)} decided ({len(ruled)} by rule), {len(bugs)} drafts, {len(needs)} need you, {len(missing)} unfinished")


def hosts_of(d):
    h = d.get("hosts", [])
    return [h] if isinstance(h, (str, int)) else h


AUDIT_DIR = os.path.join(D.WS, "results")


def audit_predates_frozen_filters(a):
    """True when the audit was written by code older than the version/upstream fields (2026-12-04): every filter
    below then fails open, and the 07:29 audit of 2026-12-04 listed 43 apps, 42 of them dated to CI's shallow-clone
    edge, where the current code lists 13."""
    fr = (a.get("checks") or {}).get("frozen_inputs") or []
    return bool(fr) and not any("version" in f for f in fr)


def frozen_audit_note():
    """One line for INBOX.md when the latest audit is too old for the frozen-input filters, else None."""
    files = sorted(glob.glob(os.path.join(AUDIT_DIR, "audit-*.json")))
    if files and audit_predates_frozen_filters(json.load(open(files[-1]))):
        return (f"Frozen inputs skipped: {os.path.basename(files[-1])} predates the version/upstream fields, so it can't "
                "tell a stale freeze from a harmless one. The next audit run fills them in.")
    return None


def frozen_alerts():
    """Frozen catalog inputs (audit check 1.3) frozen at least triage.frozen_alert_days (7): the nightly ingest skips
    them without an error, so the app stays on its old version. Claude for Windows was frozen 2026-10-30 and listed in
    every daily audit for a month before a customer reported it stuck (#60163). A triage.json entry for the app with
    shape "frozen_input", added on or after the freeze, takes it off (a freeze lifted and set again comes back).
    Only while the version is also stuck, triage.frozen_version_days (14) without a change: a freeze someone keeps
    bumping by hand (Evernote, weekly from the vendor's release notes) isn't one that's been forgotten. No change in
    the whole (shallow) clone, or an audit from before the version fields existed, counts as stuck.
    And only while upstream (Homebrew cask / winget) has something newer: Whispering's 7.11.0, frozen since 2026-07-30
    to keep the checksum of a re-uploaded DMG, is still its latest release, so the freeze costs nothing yet. A failed
    or missing upstream lookup keeps the alert. A cask split by macOS release counts as level when ours is the build
    it serves older releases (Itsycal 0.15.15; 0.29.0 needs macOS 27). Blind spot: an upstream that is itself stuck (Homebrew's Evernote cask
    at 10.105.4) looks level; audit checks 1.11-1.13 cover that for winget."""
    files = sorted(glob.glob(os.path.join(AUDIT_DIR, "audit-*.json")))
    if not files:
        return []
    a = json.load(open(files[-1]))
    if audit_predates_frozen_filters(a):
        return []
    need = R_CFG.get("triage", {}).get("frozen_alert_days", 7)
    stuck = R_CFG.get("triage", {}).get("frozen_version_days", 14)
    acked = {}
    for e in D.TRIAGE:
        if e.get("shape") == "frozen_input":
            acked[e["app"]] = max(acked.get(e["app"], ""), str(e.get("added", ""))[:10])
    out = []
    for f in (a.get("checks") or {}).get("frozen_inputs") or []:
        days = f.get("days_frozen") if f.get("days_frozen") is not None else f.get("days_frozen_min")
        if days is None or days < need:
            continue
        # a lower bound (days_version_unchanged_min) means no change anywhere in CI's 10-day clone: that's stuck as
        # far as the audit can see, even though 10 < 14
        vdays = f.get("days_version_unchanged")
        if vdays is not None and vdays < stuck:
            continue
        vdays = vdays if vdays is not None else f.get("days_version_unchanged_min")
        if f.get("level_with_upstream") is True:
            continue
        if f["slug"] in acked and acked[f["slug"]] >= (f.get("frozen_since") or ""):
            continue
        out.append(dict(f, days=days, vdays=vdays, audit=os.path.basename(files[-1])))
    return sorted(out, key=lambda f: (-f["days"], f["slug"]))


WINGET_CHECKS = {"successor_package": "successor", "dormant_source": "dormant"}


def winget_source_alerts():
    """Audit checks 1.11 (successor_package) and 1.12 (dormant_source): a Windows FMA whose winget package stopped
    updating, so the catalog looks current against it while the app falls behind (#58816 PyCharm, #58817 Tableau).
    The audit has listed these since 2026-11-16, but only as a count in the digest: pycharm-ce and snagit were flagged
    every day for five weeks with nobody looking. `since` is the first audit of the unbroken run of audits that
    flag the app for the same check. A triage.json entry for the app with shape "winget_source", added on or after
    `since`, takes it off (a finding that goes away and comes back alerts again). Reviewed false alarms can instead
    go in config audit.winget_ignore, which drops them from the audit itself."""
    files = sorted(glob.glob(os.path.join(AUDIT_DIR, "audit-*.json")))
    if not files:
        return []
    days = [(os.path.basename(f)[6:16], (json.load(open(f)).get("checks") or {})) for f in files]
    latest_day, latest = days[-1]
    acked = {}
    for e in D.TRIAGE:
        if e.get("shape") == "winget_source":
            acked[e["app"]] = max(acked.get(e["app"], ""), str(e.get("added", ""))[:10])
    out = []
    for check, kind in WINGET_CHECKS.items():
        for f in latest.get(check) or []:
            since = latest_day
            for day, c in reversed(days[:-1]):
                if not any(x.get("slug") == f["slug"] for x in c.get(check) or []):
                    break
                since = day
            if acked.get(f["slug"], "") >= since:
                continue
            out.append(dict(f, check=kind, since=since, audit=os.path.basename(files[-1])))
    return sorted(out, key=lambda f: (f["since"], f["slug"]))


def winget_row(f):
    if f["check"] == "successor":
        why = f"{f['successor']} has {f['successor_latest']}" if f.get("successor_latest") else f"newer line {f['successor']}"
    else:
        why = f"no new version since {f.get('latest_added')}; macOS is at {f.get('macos_version')}"
    return (f"| {f['slug']} | {f['check']} | {f.get('package', '—')} | {f.get('ours', '—')} | {why} | {f['since']} |")


def inbox(root):
    """<root>/INBOX.md: every bug draft and needs-you item from all runs that triage.json doesn't cover yet (filing or
    rejecting one adds its entry, which takes it off). Newest decision per app wins. Only an entry added on or after
    the decision's run date covers it: an older entry was about an earlier finding, and letting it cover a later draft
    hid 7 unfiled bugs (audit 2026-11-22: Maestral, DisplayLink, Transmission and Kiro CLI under 11-07 outage entries;
    Evernote, SSMS and NoSQL Workbench under entries for bugs already filed)."""
    newest_entry = {}  # slug -> newest `added` date; slugs can hold an @ (firefox@developer-edition)
    for e in D.TRIAGE:
        s = re.sub(r"@\d+$", "", e["app"])
        newest_entry[s] = max(newest_entry.get(s, ""), str(e.get("added", ""))[:10])
    latest = {}
    for p in sorted(glob.glob(os.path.join(root, "*", "decisions.json"))):
        run = os.path.dirname(p)
        for d in json.load(open(p)):
            if isinstance(d, dict) and d.get("slug"):
                latest[d["slug"]] = (run, d)
    bugs, needs = [], []
    for slug, (run, d) in sorted(latest.items()):
        if newest_entry.get(slug, "") >= os.path.basename(run)[:10]:
            continue
        if d.get("decision") == "bug":
            bugs.append((run, d))
        elif d.get("decision") == "needs-you":
            needs.append((run, d))
    frozen = frozen_alerts()
    winget = winget_source_alerts()
    L = ["# FMA triage inbox", "",
         f"Updated {datetime.datetime.now():%Y-%m-%d %H:%M}. {len(bugs)} draft{'s' if len(bugs) != 1 else ''} to review, "
         f"{len(needs)} need{'s' if len(needs) == 1 else ''} a check"
         + (f", {len(frozen)} frozen input{'s' if len(frozen) != 1 else ''} to look at" if frozen else "")
         + (f", {len(winget)} winget source{'s' if len(winget) != 1 else ''} stopped updating" if winget else "")
         + ". An item leaves this list once triage.json has an entry for the app (filed, or rejected with a reason).", ""]
    if bugs:
        L += ["## Bug drafts", ""]
        for run, d in bugs:
            drafts = d.get("drafts") or ([os.path.join(d.get("dir", ""), d["draft"])] if d.get("draft") else [])
            titles = d.get("titles") or [d["slug"]]
            for t, p in zip(titles, drafts or [""]):
                L.append(f"- **[{t}]({os.path.join(os.path.basename(run), p)})**")
            L.append(f"  - {d.get('summary', '')} · hosts {', '.join(map(str, hosts_of(d))) or '—'} · "
                     f"review: {d.get('reviewed') or 'not reviewed'} · run {os.path.basename(run)}")
        L.append("")
    if needs:
        L += ["## Needs a check", ""]
        for run, d in needs:
            L.append(f"- **{d['slug']}**: {d.get('summary', '')} ([details]({os.path.basename(run)}/DECISIONS.md))")
        L.append("")
    note = frozen_audit_note()
    if note:
        L += ["## Frozen inputs", "", note, ""]
    if frozen:
        L += ["## Frozen inputs", "",
              "The nightly ingest skips these, nobody has bumped their version by hand, and upstream has a newer one "
              "(or couldn't be checked), so the app is falling behind (#60163, #55546). Check whether the freeze's reason still holds, then add a triage.json "
              f"entry with shape `frozen_input` (from {frozen[0]['audit']}).", "",
              "| App | Frozen | Version | Commit |", "|---|---|---|---|"]
        for f in frozen:
            when = (f"since {f['frozen_since']} ({f['days']} d)" if f.get("frozen_since")
                    else f"before {f.get('frozen_before') or '?'} (≥ {f['days']} d)")
            ver = ("—" if not f.get("version") else f"{f['version']}, since {f['version_since']}" if f.get("version_since")
                   else f"{f['version']}, since before {f.get('version_before') or '?'}")
            if f.get("upstream") and not str(f["upstream"]).startswith("ERR"):
                ver += f"; {f.get('upstream_source') or 'upstream'} has {f['upstream']}"
            elif f.get("upstream"):
                ver += f"; {f.get('upstream_source') or 'upstream'} lookup failed"
            L.append(f"| {f['slug']} | {when} | {ver} | {(f.get('commit') or '—').replace('|', '/')} |")
        L.append("")
    if winget:
        L += ["## Winget sources", "",
              "The catalog reads these winget packages, which stopped getting new versions: the vendor moved to another "
              "package (successor) or stopped publishing to this one while the macOS app kept moving (dormant), so the "
              "app falls behind without any error (#58816, #58817). File it, or if the package is meant to be separate "
              "(an LTS line, a CLI next to the app), add a triage.json entry with shape `winget_source` and the reason "
              f"(from {winget[0]['audit']}).", "",
              "| App | Check | Package | Ours | Why | Flagged since |", "|---|---|---|---|---|---|"]
        L += [winget_row(f) for f in winget]
        L.append("")
    open(os.path.join(root, "INBOX.md"), "w").write("\n".join(L))
    print(f"inbox: {len(bugs)} drafts, {len(needs)} need a check -> {os.path.join(root, 'INBOX.md')}")
    return len(bugs), len(needs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--state")
    ap.add_argument("--max", type=int, default=10)
    ap.add_argument("--assemble", metavar="DIR")
    ap.add_argument("--record-state", metavar="DIR")
    ap.add_argument("--inbox", metavar="ROOT")
    a = ap.parse_args()
    if a.inbox:
        inbox(a.inbox)
        return
    if a.assemble:
        assemble(a.assemble)
        return
    state = json.load(open(a.state)) if os.path.exists(a.state) else {}
    if a.record_state:
        q = {x["slug"]: x["newest"] for x in json.load(open(os.path.join(a.record_state, "queue.json")))}
        q.update({x["slug"]: x["newest"] for x in json.load(open(os.path.join(a.record_state, "rules.json")))}
                 if os.path.exists(os.path.join(a.record_state, "rules.json")) else {})
        p = os.path.join(a.record_state, "decisions.json")
        decided = {d["slug"] for d in (json.load(open(p)) if os.path.exists(p) else []) if d.get("slug") in q}
        state.update({s: q[s] for s in decided})
        json.dump(state, open(a.state, "w"), indent=1)
        print(f"{len(decided)} of {len(q)} apps decided; the rest stay queued")
        return
    days = R_CFG.get("crosshost", {}).get("window_days", 14)
    build(a.out, state, a.max, days)


if __name__ == "__main__":
    main()
