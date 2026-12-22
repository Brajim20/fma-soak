#!/usr/bin/env python3
"""L1 update-pipeline suite (#55961, tasks 2.3-2.6) against the throwaway server from throwaway.sh.

Each test plays the vendor through the local origin: publish a version, add the app, "release" a change,
run the FMA crons, and check what Fleet did. Every test uses its own slug, so they don't interfere.

  python3 suite.py              run all tests, write results/pipeline-<date>.json/.md
  python3 suite.py -k ordering  run tests whose name contains "ordering"

Escapes covered:
  test_newest_version_active     #50968  4-part non-semver versions (151.0.7922.76 -> .109)
  test_script_only_refresh       #51577  a script-only manifest change reaches the stored script
  test_admin_script_edit_kept    #51577  an admin-edited script is not overwritten by the cron
  test_no_redownload_hashless    #53475  unchanged hashless app isn't re-downloaded on every pass
  test_hash_mismatch_error       #55360  hash mismatch on add -> 4xx + plain message (fails today)
  test_download_failure_error    #56891  dead download host on add -> 4xx + plain message (fails today)
  test_patch_policy_follows_promotion  4.3  promotion rewrites the patch policy query + resets its results
  test_pin_holds_on_new_release  pin    a literal pin holds through a new release; Latest then advances
  test_pin_moves_patch_policy    #49474 pinning an older version rewrites the patch policy for it
  test_pinned_script_refresh     #53009 a pinned app still gets script fixes (fixed in 5.1.0)
  test_unsatisfiable_caret_rejected  #53008 a caret pin nothing satisfies is rejected (fixed in 5.1.0)
GitOps path (fleetctl gitops, each test in its own fleet):
  test_gitops_adds_fma               #42260 an FMA in a fleet file is added at the catalog version
  test_gitops_reapply_no_redownload  #52773 an unchanged re-run downloads and deletes nothing
  test_gitops_dry_run_no_download    #54535 --dry-run downloads nothing and creates nothing
  test_gitops_duplicate_fma_rejected #56507 the same FMA twice in one fleet is an error (fixed in 5.1.0)
  test_gitops_caret_unsatisfiable_rejected  #44542 an unsatisfiable caret fails the run cleanly, no panic
  test_gitops_version_error_names_versions  #56508 that error points to Actions > Versions (fixed in 5.1.0)
  test_gitops_patch_and_install_policy_same_slug  #43623 #45987 both policies apply; re-run clean
  test_gitops_swap_same_bundle_id    #55140 swapping same-bundle-ID FMAs never leaks "sql: no rows"
  test_generate_gitops_roundtrip     #50694 #41390 #43770 exported fleet file applies back unchanged
  test_gitops_labels_reach_cached_versions  #59131 a label change reaches cached versions; old label deletable (fails today)
  test_gitops_variant_swap_keeps_install_automation  #57052 swapping to an @variant keeps the policy's install automation
Failed auto-updates (the cron fails on an app already in use; each test in its own qa-au-* fleets):
  test_autoupdate_download_fails_keeps_app   404 / 500 / hang / cut-off download: 1.0.0 stays intact, then recovers
  test_autoupdate_hash_mismatch_keeps_app    a vendor re-hash: same, and the error is logged per fleet
  test_autoupdate_corrupt_installer_keeps_app  a broken archive with a matching hash: fleets stay consistent
  test_autoupdate_partial_failure_across_fleets  one fleet's download fails, another's works; the next pass catches up
  test_autoupdate_promote_vs_gitops_race     #62334 the cron and a 4-fleet GitOps run on the same app, 20 rounds
  test_autoupdate_then_delete_and_readd      #62334 after a failed update the app can be deleted and added back
GitOps additions (each test in its own qa-g-* fleets):
  test_gitops_pinned_version_from_other_fleet  #61820 pin a version another fleet has cached (fails today)
  test_gitops_multi_fleet_apply              one run, three fleet files, same FMA: all apply, one download
  test_gitops_after_failed_autoupdate        #62334 reapplying after a failed auto-update, then after the fix
  test_gitops_remove_while_cached_versions   removing a pinned FMA with cached versions, then adding it back
"""
import datetime, json, os, re, subprocess, sys, time, urllib.error, urllib.request, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from origin import Origin  # noqa: E402

ST = os.path.join(HERE, "state")
CTL_CFG = os.path.join(ST, "ctl.yml")
BUILD = os.environ.get("PIPE_BUILD", "937e874")
CTL = os.path.join(HERE, "bin", f"fleetctl-{BUILD}")
BASE = "http://localhost:8120/api/latest/fleet"
FIX = os.path.join(HERE, "fixtures")
ORIGIN = Origin(os.path.join(ST, "origin"), 8197)
LEAKY = re.compile(r"lookup \S+ on [\d.:]+|dial tcp|no such host|stream error|x509:|i/o timeout|context deadline", re.I)


def token():
    return re.search(r"token:\s*(\S+)", open(CTL_CFG).read()).group(1)


def api(method, path, body=None, form=None, timeout=600):
    h = {"Authorization": "Bearer " + token()}
    data = None
    if body is not None:
        data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
    if form is not None:
        b = uuid.uuid4().hex
        data = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in form.items()) + f"--{b}--\r\n".encode()
        h["Content-Type"] = "multipart/form-data; boundary=" + b
    req = urllib.request.Request(BASE + path, method=method, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"message": raw[:200].decode(errors="replace")}


def run_cron(name, timeout=900):
    """Trigger one cron pass and wait for its 'run finished' line (a restart doesn't run the cron)."""
    log = os.path.join(ST, "server.log")
    off = os.path.getsize(log)
    subprocess.run([CTL, "trigger", "--config", CTL_CFG, "--name", name], check=True, capture_output=True)
    t0 = time.time()
    while time.time() - t0 < timeout:
        with open(log, "rb") as f:
            f.seek(off)
            new = f.read().decode(errors="replace")
        if re.search(rf'msg="run finished".*cron={name}( |$)|cron={name} .*msg="run finished"', new):
            return new
        time.sleep(1)
    raise TimeoutError(f"cron {name} didn't finish")


FP = "fleet_id"  # query/body param name; "team_id" on builds before the Teams -> Fleets rename


def fleet_id():
    global FP
    # older builds (before the Teams -> Fleets rename) only have /teams and team_id
    new = api("GET", "/fleets?per_page=1")[0] == 200
    path, FP = ("/fleets", "fleet_id") if new else ("/teams", "team_id")
    s, d = api("GET", f"{path}?per_page=100")
    for t in d.get("fleets", d.get("teams", [])):
        if t["name"] == "qa-pipe":
            return t["id"]
    d = api("POST", path, {"name": "qa-pipe"})[1]
    return (d.get("fleet") or d.get("team") or {}).get("id")


def fma_id(slug, fid):
    rows = api("GET", f"/software/fleet_maintained_apps?{FP}={fid}&per_page=500")[1].get("fleet_maintained_apps", [])
    return next(r["id"] for r in rows if r["slug"] == slug)


def add(slug, fid):
    return api("POST", "/software/fleet_maintained_apps", {"fleet_maintained_app_id": fma_id(slug, fid), FP: fid})


F5 = False  # Fleet 5 API: one /policies endpoint (fleet_id picks the fleet), a title's installers in a "packages"
#            list instead of "software_package", and patch policies name their app with software_title_id plus
#            automation_type (patch_software_title_id is a removed key, 422). Set by detect_api().


def detect_api(fid):
    """Fleet 5 answers the old per-fleet policy paths with 410 Gone (pkg/removednames/entries_policies.go)."""
    global F5
    F5 = FP == "fleet_id" and api("GET", f"/fleets/{fid}/policies?per_page=1")[0] == 410


def policies_path(fid, pid=None):
    """The policies endpoint of a fleet, or of one of its policies, with any query string left to the caller."""
    if F5:
        return f"/policies/{pid}" if pid else "/policies"
    base = f"{'/fleets' if FP == 'fleet_id' else '/teams'}/{fid}/policies"
    return f"{base}/{pid}" if pid else base


def list_policies(fid):
    q = f"?fleet_id={fid}&per_page=100" if F5 else "?per_page=100"
    return api("GET", policies_path(fid) + q)[1].get("policies") or []


def get_policy(fid, pid):
    return api("GET", policies_path(fid, pid))[1]["policy"]


def create_patch_policy(fid, tid, name):
    """A patch policy for title tid whose install automation installs the same title."""
    if F5:
        body = {"fleet_id": fid, "type": "patch", "software_title_id": tid, "automation_type": "software", "name": name}
    else:
        body = {"type": "patch", "patch_software_title_id": tid, "software_title_id": tid, "name": name}
    return api("POST", policies_path(fid), body)


def package(title_id, fid):
    t = api("GET", f"/software/titles/{title_id}?{FP}={fid}")[1]["software_title"]
    if "packages" in t:  # Fleet 5: a list; the suite adds one FMA per title, so the first is the one
        if not t["packages"]:
            raise KeyError(f"title {title_id} has no packages")
        return t["packages"][0]
    return t["software_package"]


def publish_and_sync(slug, name, version, installer, **kw):  # kw: origin.publish options (sha, url, patched, ...)
    ORIGIN.publish(slug, name, version, os.path.join(FIX, installer), **kw)
    run_cron("maintained_apps")


def check_add_error(status, body, must_say=None):
    """must_say: a regex the message has to match, so a generic message (one that hides the leak but doesn't say what
    failed, e.g. "The request timed out." for a host that doesn't resolve) doesn't pass."""
    msg = " ".join([str(body.get("message", ""))] + [str(e.get("reason", "")) for e in body.get("errors", []) or []])
    problems = []
    if status < 400:
        problems.append(f"add unexpectedly succeeded ({status})")
    if status >= 500:
        problems.append(f"status {status}, expected a 4xx")
    if LEAKY.search(msg):
        problems.append("raw network/Go error in the message")
    if must_say and not re.search(must_say, msg, re.I):
        problems.append(f"message doesn't say what failed (expected /{must_say}/)")
    return msg, problems


# ---------- tests: each returns (passed: bool, details: dict) ----------

def test_newest_version_active(fid):
    slug = "qa-order/darwin"
    publish_and_sync(slug, "QA Order", "151.0.7922.76", "qaapp-1.zip")
    s, d = add(slug, fid)
    tid = d.get("software_title_id")
    publish_and_sync(slug, "QA Order", "151.0.7922.109", "qaapp-2.zip")
    run_cron("maintained_apps_auto_update")
    p = package(tid, fid)
    return p["version"] == "151.0.7922.109", {"active": p["version"], "versions": [v["version"] for v in p.get("fleet_maintained_versions") or []]}


def test_script_only_refresh(fid):
    slug = "qa-script/darwin"
    publish_and_sync(slug, "QA Script", "2.0.0", "qaapp-1.zip", install_script="#!/bin/sh\necho install A\n")
    tid = add(slug, fid)[1].get("software_title_id")
    publish_and_sync(slug, "QA Script", "2.0.0", "qaapp-1.zip", install_script="#!/bin/sh\necho install B\n")
    run_cron("maintained_apps_auto_update")
    got = package(tid, fid)["install_script"]
    return "install B" in got, {"install_script": got.strip()}


def test_admin_script_edit_kept(fid):
    slug = "qa-edited/darwin"
    publish_and_sync(slug, "QA Edited", "3.0.0", "qaapp-1.zip", install_script="#!/bin/sh\necho install A\n")
    tid = add(slug, fid)[1].get("software_title_id")
    s, d = api("PATCH", f"/software/titles/{tid}/package", form={FP: fid, "install_script": "#!/bin/sh\necho admin edit\n"})
    publish_and_sync(slug, "QA Edited", "3.0.0", "qaapp-1.zip", install_script="#!/bin/sh\necho install B\n")
    run_cron("maintained_apps_auto_update")
    got = package(tid, fid)["install_script"]
    return "admin edit" in got, {"edit_status": s, "install_script": got.strip()}


def test_no_redownload_hashless(fid):
    slug = "qa-hashless/darwin"
    publish_and_sync(slug, "QA Hashless", "4.0.0", "qaapp-3.zip", sha="no_check")
    add(slug, fid)
    ORIGIN.reset_hits()
    for _ in range(2):
        run_cron("maintained_apps_auto_update")
    gets = [h for h in ORIGIN.hits() if h["file"] == "qaapp-3.zip" and h["method"] == "GET"]
    return len(gets) == 0, {"installer_GETs_over_2_passes": len(gets)}


def test_hash_mismatch_error(fid):
    slug = "qa-badhash/darwin"
    publish_and_sync(slug, "QA Bad Hash", "5.0.0", "qaapp-2.zip", sha="0" * 64)
    s, d = add(slug, fid)
    msg, problems = check_add_error(s, d)
    return not problems, {"status": s, "message": msg[:200], "problems": problems}


def test_download_failure_error(fid):
    slug = "qa-deadhost/darwin"
    publish_and_sync(slug, "QA Dead Host", "6.0.0", "qaapp-2.zip", url="http://qa-dead-host.invalid/qaapp.zip")
    s, d = add(slug, fid)
    # #56891 expects a plain "couldn't download the installer" message, not just a hidden network error
    msg, problems = check_add_error(s, d, must_say=r"download")
    return not problems, {"status": s, "message": msg[:200], "problems": problems}


class FakeHost:
    """A host that exists only as osquery API calls: enrolls into a fleet and reports policy results.
    Enough for Fleet to keep per-host policy membership, which is what a patch policy reset clears."""

    def __init__(self, fid, platform="darwin"):
        secret = "qa-pipe-" + uuid.uuid4().hex[:12]
        path = "/fleets" if FP == "fleet_id" else "/teams"
        s, d = api("PATCH", f"{path}/{fid}/secrets", {"secrets": [{"secret": secret}]})
        if s >= 300:
            raise RuntimeError(f"set enroll secret {s}: {d.get('message')}")
        self.uuid = str(uuid.uuid4()).upper()
        r = self._osq("/api/osquery/enroll", {"enroll_secret": secret, "host_identifier": self.uuid, "host_details": {
            "os_version": {"platform": platform, "name": "macOS", "version": "26.0", "major": "26", "minor": "0"},
            "osquery_info": {"uuid": self.uuid, "version": "5.20.0"},
            "system_info": {"hostname": "qa-pipe-fake", "uuid": self.uuid, "hardware_serial": self.uuid[:12]}}})
        self.node_key = r["node_key"]
        hosts = api("GET", f"/hosts?query={self.uuid[:12]}")[1].get("hosts") or []
        self.id = hosts[0]["id"] if hosts else None

    @staticmethod
    def _osq(path, body):
        req = urllib.request.Request("http://localhost:8120" + path, method="POST", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")

    def report_policy(self, pid, passing):
        q = self._osq("/api/osquery/distributed/read", {"node_key": self.node_key}).get("queries", {})
        name = f"fleet_policy_query_{pid}"
        if name not in q:
            return False
        self._osq("/api/osquery/distributed/write", {"node_key": self.node_key, "queries": {name: [{"1": "1"}] if passing else []},
                                                       "statuses": {name: 0}, "messages": {}})
        return True

    def policy_response(self, pid):
        pols = (api("GET", f"/hosts/{self.id}")[1].get("host") or {}).get("policies") or []
        return next((p.get("response") for p in pols if p.get("id") == pid), None)


def test_patch_policy_follows_promotion(fid):
    """What the L3 watcher relies on (4.3): when the auto-update cron promotes a new version, Fleet rewrites the
    patch policy's query for it and resets the policy, so hosts on the old version fail it again and its install
    automation can upgrade them (server/datastore/mysql/software_installers.go SetFleetMaintainedAppActiveInstaller)."""
    slug = "qa-patch/darwin"
    publish_and_sync(slug, "QA Patch", "1.0.0", "qaapp-1.zip", patched=True)
    tid = add(slug, fid)[1].get("software_title_id")
    s, d = create_patch_policy(fid, tid, "qa-pipe patch policy")
    pid = (d.get("policy") or {}).get("id")
    if not pid:
        return False, {"error": f"create patch policy {s}: {d.get('message')}"}
    q1 = get_policy(fid, pid)["query"]
    host = FakeHost(fid)
    reported = host.report_policy(pid, passing=False)
    before = host.policy_response(pid)
    publish_and_sync(slug, "QA Patch", "2.0.0", "qaapp-2.zip", patched=True)
    run_cron("maintained_apps_auto_update")
    pol = get_policy(fid, pid)
    after = host.policy_response(pid)
    det = {"active": package(tid, fid)["version"], "query_v1_has_1.0.0": "'1.0.0'" in q1,
           "query_now_has_2.0.0": "'2.0.0'" in pol["query"], "query_still_has_1.0.0": "'1.0.0'" in pol["query"],
           "install_automation_title": (pol.get("install_software") or {}).get("software_title_id") == tid,
           "host_reported": reported, "host_before": before, "host_after": after}
    ok = (det["active"] == "2.0.0" and det["query_now_has_2.0.0"] and not det["query_still_has_1.0.0"]
          and det["install_automation_title"] and before == "fail" and after in ("", None))
    return ok, det


def pin(tid, fid, version):
    """The Versions action (Actions > Versions): pin a cached version, "^N" for the newest in major N, "" for Latest."""
    return api("PATCH", f"/software/titles/{tid}/package", form={FP: fid, "version": version})


def test_pin_holds_on_new_release(fid):
    """A literal pin keeps the older version active when a new upstream release arrives; Latest then advances."""
    slug = "qa-pin/darwin"
    publish_and_sync(slug, "QA Pin", "1.0.0", "qaapp-1.zip")
    tid = add(slug, fid)[1].get("software_title_id")
    publish_and_sync(slug, "QA Pin", "2.0.0", "qaapp-2.zip")
    run_cron("maintained_apps_auto_update")
    s_pin = pin(tid, fid, "1.0.0")[0]
    pinned = package(tid, fid)
    publish_and_sync(slug, "QA Pin", "3.0.0", "qaapp-3.zip")
    run_cron("maintained_apps_auto_update")
    held = package(tid, fid)
    s_latest = pin(tid, fid, "")[0]
    run_cron("maintained_apps_auto_update")
    latest = package(tid, fid)
    det = {"pin_status": s_pin, "active_after_pin": pinned["version"], "active_after_release": held["version"],
           "pin_after_release": held.get("pinned_version"), "latest_status": s_latest,
           "active_after_latest": latest["version"], "pin_after_latest": latest.get("pinned_version")}
    ok = (s_pin < 300 and pinned["version"] == "1.0.0" and held["version"] == "1.0.0" and held.get("pinned_version") == "1.0.0"
          and s_latest < 300 and latest["version"] == "3.0.0" and not latest.get("pinned_version"))
    return ok, det


def test_pin_moves_patch_policy(fid):
    """#49474: pinning an older version rewrites the patch policy for it (hosts on the pinned version pass);
    Latest moves it back."""
    slug = "qa-pinpolicy/darwin"
    publish_and_sync(slug, "QA Pin Policy", "1.0.0", "qaapp-1.zip", patched=True)
    tid = add(slug, fid)[1].get("software_title_id")
    publish_and_sync(slug, "QA Pin Policy", "2.0.0", "qaapp-2.zip", patched=True)
    run_cron("maintained_apps_auto_update")
    s, d = create_patch_policy(fid, tid, "qa-pipe pin policy")
    pid = (d.get("policy") or {}).get("id")
    if not pid:
        return False, {"error": f"create patch policy {s}: {d.get('message')}"}
    query = lambda: get_policy(fid, pid)["query"]
    q_latest = query()
    pin(tid, fid, "1.0.0")
    q_pinned = query()
    pin(tid, fid, "")
    q_back = query()
    det = {"latest_has_2.0.0": "'2.0.0'" in q_latest, "pinned_has_1.0.0": "'1.0.0'" in q_pinned,
           "pinned_still_has_2.0.0": "'2.0.0'" in q_pinned, "back_has_2.0.0": "'2.0.0'" in q_back}
    ok = det["latest_has_2.0.0"] and det["pinned_has_1.0.0"] and not det["pinned_still_has_2.0.0"] and det["back_has_2.0.0"]
    return ok, det


def test_pinned_script_refresh(fid):
    """#53009: a literal pin gates version advancement, not script fixes; a script-only manifest change for the
    pinned version still reaches the stored script."""
    slug = "qa-pinscript/darwin"
    publish_and_sync(slug, "QA Pin Script", "1.0.0", "qaapp-1.zip", install_script="#!/bin/sh\necho install A\n")
    tid = add(slug, fid)[1].get("software_title_id")
    s_pin = pin(tid, fid, "1.0.0")[0]
    publish_and_sync(slug, "QA Pin Script", "1.0.0", "qaapp-1.zip", install_script="#!/bin/sh\necho install B\n")
    run_cron("maintained_apps_auto_update")
    p = package(tid, fid)
    return "install B" in p["install_script"], {"pin_status": s_pin, "pinned": p.get("pinned_version"),
                                                "install_script": p["install_script"].strip()}


def test_unsatisfiable_caret_rejected(fid):
    """#53008: a caret pin no cached version satisfies is rejected like an unsatisfiable literal pin, and the
    existing pin and active version stay. A satisfiable caret pin is the control."""
    slug = "qa-caret/darwin"
    publish_and_sync(slug, "QA Caret", "1.0.0", "qaapp-1.zip")
    tid = add(slug, fid)[1].get("software_title_id")
    publish_and_sync(slug, "QA Caret", "2.0.0", "qaapp-2.zip")
    run_cron("maintained_apps_auto_update")
    s_ok = pin(tid, fid, "^1")[0]
    control = package(tid, fid)
    s_literal = pin(tid, fid, "9.9.9")[0]
    s_caret = pin(tid, fid, "^9")[0]
    after = package(tid, fid)
    det = {"caret_1_status": s_ok, "active_after_caret_1": control["version"], "literal_9.9.9_status": s_literal,
           "caret_9_status": s_caret, "active_after_caret_9": after["version"], "pin_after_caret_9": after.get("pinned_version")}
    control_ok = s_ok < 300 and control["version"] == "1.0.0" and 400 <= s_literal < 500
    if not control_ok:
        det["error"] = "control failed: a satisfiable caret or an unsatisfiable literal pin didn't behave as expected"
        return False, det
    return 400 <= s_caret < 500 and after["version"] == "1.0.0" and after.get("pinned_version") == "^1", det


def test_pin_uncached_version_rejected(fid):
    """Pinning a version that was published upstream but never cached (the catalog keeps only the newest, and it
    moved past it before the auto-update cron ran) is a clean 4xx naming the problem, not a 500, and the active
    version and pin stay as they were."""
    slug = "qa-pinmiss/darwin"
    publish_and_sync(slug, "QA Pin Miss", "1.0.0", "qaapp-1.zip")
    tid = add(slug, fid)[1].get("software_title_id")
    publish_and_sync(slug, "QA Pin Miss", "2.0.0", "qaapp-2.zip")  # no cron: 2.0.0 is never cached
    publish_and_sync(slug, "QA Pin Miss", "3.0.0", "qaapp-3.zip")
    run_cron("maintained_apps_auto_update")
    before = package(tid, fid)
    cached = [v.get("version") for v in before.get("fleet_maintained_versions") or []]
    s_pin, d = pin(tid, fid, "2.0.0")
    after = package(tid, fid)
    msg = (d or {}).get("message", "") + " " + " ".join(e.get("reason", "") for e in (d or {}).get("errors") or [])
    det = {"cached": cached, "active_before": before["version"], "pin_status": s_pin, "message": msg.strip(),
           "active_after": after["version"], "pin_after": after.get("pinned_version")}
    if "2.0.0" in cached or before["version"] != "3.0.0":
        det["error"] = "precondition: 2.0.0 got cached or 3.0.0 isn't active, so this isn't the uncached case"
        return False, det
    return (400 <= s_pin < 500 and "version is not available" in msg and after["version"] == "3.0.0"
            and not after.get("pinned_version")), det


# ---------- GitOps path (gap 5): fleetctl gitops against the same fake origin; each test has its own fleet ----------

GITOPS_DIR = os.path.join(ST, "gitops")


def unique_fixture(name):
    """A small zip with bytes no other test uses. GitOps looks installers up by hash across every fleet and fails if
    any one fleet has two active installers with that hash (software_installers.go, "cannot have multiple installers
    with the same hash ... on one team"); the API tests above leave several fixtures sharing qaapp-*.zip in their
    fleet, so GitOps tests get their own bytes."""
    import zipfile
    os.makedirs(os.path.join(ST, "fixtures"), exist_ok=True)
    p = os.path.join(ST, "fixtures", f"{name}.zip")
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("payload", os.urandom(2048))
    return p


def gitops(fleet, body, *extra):
    """Apply a fleet file (`name: <fleet>` + body) with fleetctl gitops. Returns (exit code, output)."""
    os.makedirs(GITOPS_DIR, exist_ok=True)
    p = os.path.join(GITOPS_DIR, f"{fleet}.yml")
    open(p, "w").write(f"name: {fleet}\n" + body)
    r = subprocess.run([CTL, "gitops", "--config", CTL_CFG, "-f", p, *extra], capture_output=True, text=True, timeout=900)
    return r.returncode, r.stdout + r.stderr


def fma_yaml(*entries):
    return "software:\n  fleet_maintained_apps:\n" + "".join(
        f"    - slug: {slug}\n" + "".join(f"      {k}: {v}\n" for k, v in extra.items()) for slug, extra in entries)


def fleet_by_name(name):
    path = "/fleets" if FP == "fleet_id" else "/teams"
    d = api("GET", f"{path}?per_page=200")[1]
    return next((t["id"] for t in d.get("fleets", d.get("teams", [])) if t["name"] == name), None)


def title_in(fid, slug):
    rows = api("GET", f"/software/fleet_maintained_apps?{FP}={fid}&per_page=500")[1].get("fleet_maintained_apps", [])
    return next((r.get("software_title_id") for r in rows if r["slug"] == slug), None)


def installer_gets(fname):
    return len([h for h in ORIGIN.hits() if h["file"] == fname and h["method"] == "GET"])


def last_line(out):
    return (out.strip().splitlines() or [""])[-1][:200]


def test_gitops_adds_fma(fid):
    """#42260: an FMA listed in a fleet file is added to that fleet at the catalog version."""
    publish_and_sync("qa-g-add/darwin", "QA G Add", "1.0.0", unique_fixture("qa-g-add"))
    rc, out = gitops("qa-g-add", fma_yaml(("qa-g-add/darwin", {})))
    gf = fleet_by_name("qa-g-add")
    tid = gf and title_in(gf, "qa-g-add/darwin")
    ver = tid and package(tid, gf)["version"]
    return rc == 0 and ver == "1.0.0", {"rc": rc, "fleet": gf, "title": tid, "version": ver, "last": last_line(out)}


def test_gitops_reapply_no_redownload(fid):
    """#52773 (and the #55539 symptom): an unchanged second run downloads nothing and deletes nothing."""
    publish_and_sync("qa-g-re/darwin", "QA G Re", "1.0.0", unique_fixture("qa-g-re"))
    y = fma_yaml(("qa-g-re/darwin", {}))
    rc1, _ = gitops("qa-g-re", y)
    ORIGIN.reset_hits()
    rc2, out = gitops("qa-g-re", y)
    deleted = [l for l in out.splitlines() if re.search(r"delet|remov", l, re.I) and "icons" not in l]
    det = {"rc": [rc1, rc2], "installer_GETs_on_rerun": installer_gets("qa-g-re.zip"), "deleted_lines": deleted}
    return rc1 == rc2 == 0 and det["installer_GETs_on_rerun"] == 0 and not deleted, det


def test_gitops_dry_run_no_download(fid):
    """#54535: --dry-run validates without downloading installers or adding anything."""
    publish_and_sync("qa-g-dry/darwin", "QA G Dry", "1.0.0", unique_fixture("qa-g-dry"))
    ORIGIN.reset_hits()
    rc, out = gitops("qa-g-dry", fma_yaml(("qa-g-dry/darwin", {})), "--dry-run")
    gf = fleet_by_name("qa-g-dry")
    det = {"rc": rc, "installer_GETs": installer_gets("qa-g-dry.zip"), "fleet_created": gf, "last": last_line(out)}
    return rc == 0 and det["installer_GETs"] == 0 and not gf, det


def test_gitops_duplicate_fma_rejected(fid):
    """#56507: the same FMA listed twice in one fleet is an error, not "the last entry's settings silently win"."""
    publish_and_sync("qa-g-dup/darwin", "QA G Dup", "1.0.0", unique_fixture("qa-g-dup"))
    rc, out = gitops("qa-g-dup", fma_yaml(("qa-g-dup/darwin", {"self_service": "true"}), ("qa-g-dup/darwin", {"self_service": "false"})))
    return rc != 0, {"rc": rc, "last": last_line(out)}


def caret_fixture():
    publish_and_sync("qa-g-caret/darwin", "QA G Caret", "1.0.0", unique_fixture("qa-g-caret"))
    return gitops("qa-g-caret", fma_yaml(("qa-g-caret/darwin", {"version": '"^9"'})))


def test_gitops_caret_unsatisfiable_rejected(fid):
    """#44542 (server panic) / #53008: a caret pin no version satisfies fails the run cleanly; the server stays up."""
    rc, out = caret_fixture()
    alive = urllib.request.urlopen("http://localhost:8120/healthz", timeout=10).status == 200
    return rc != 0 and alive and "panic" not in out.lower(), {"rc": rc, "server_alive": alive, "last": last_line(out)}


def test_gitops_version_error_names_versions(fid):
    """#56508: that error tells the admin where versions are listed: Actions > Versions, not Actions > Edit software."""
    rc, out = gitops("qa-g-caret", fma_yaml(("qa-g-caret/darwin", {"version": '"^9"'})))
    return "Actions > Versions" in out, {"rc": rc, "last": last_line(out)}


def test_gitops_patch_and_install_policy_same_slug(fid):
    """#43623 #45987: a patch policy and an install policy for the same FMA both apply, and a re-run is clean."""
    publish_and_sync("qa-g-pol/darwin", "QA G Pol", "1.0.0", unique_fixture("qa-g-pol"), patched=True)
    body = fma_yaml(("qa-g-pol/darwin", {})) + """policies:
  - name: qa-g-pol patch
    type: patch
    fleet_maintained_app_slug: qa-g-pol/darwin
    install_software: true
  - name: qa-g-pol installed
    platform: darwin
    query: "SELECT 1 FROM apps WHERE bundle_identifier = 'com.example.qa-g-pol';"
    install_software:
      fleet_maintained_app_slug: qa-g-pol/darwin
"""
    rc1, out1 = gitops("qa-g-pol", body)
    rc2, out2 = gitops("qa-g-pol", body)
    gf = fleet_by_name("qa-g-pol")
    pols = {p["name"]: p for p in list_policies(gf)} if gf else {}
    det = {"rc": [rc1, rc2], "policies": sorted(pols), "last": last_line(out2 if rc1 == 0 else out1)}
    return rc1 == rc2 == 0 and {"qa-g-pol patch", "qa-g-pol installed"} <= set(pols), det


def test_gitops_swap_same_bundle_id(fid):
    """#55140: replacing an FMA (and its patch policy) with another that has the same bundle identifier either works
    or fails with a clear error; never "sql: no rows in result set". Didn't reproduce with fixtures on 937e874."""
    ORIGIN.publish("qa-g-sa/darwin", "QA G Swap A", "1.0.0", unique_fixture("qa-g-sa"), unique_identifier="com.qa.gswap", patched=True)
    publish_and_sync("qa-g-sb/darwin", "QA G Swap B", "1.0.0", unique_fixture("qa-g-sb"), unique_identifier="com.qa.gswap", patched=True)
    pol = lambda slug: f"policies:\n  - name: qa-g-swap patch\n    type: patch\n    fleet_maintained_app_slug: {slug}\n"
    rc1, _ = gitops("qa-g-swap", fma_yaml(("qa-g-sa/darwin", {})) + pol("qa-g-sa/darwin"))
    rc2, out = gitops("qa-g-swap", fma_yaml(("qa-g-sb/darwin", {})) + pol("qa-g-sb/darwin"))
    leaky = "no rows in result set" in out or "without software title ID" in out
    return rc1 == 0 and not leaky, {"rc": [rc1, rc2], "leaky_error": leaky, "last": last_line(out)}


def test_generate_gitops_roundtrip(fid):
    """#50694 #41390 #43770 #39842: generate-gitops exports a fleet with an FMA as a file that applies back cleanly,
    with the slug (not a hash or an unsupported field) and without changing the title.
    fleetctl reads FMA manifests from Fleet's public catalog itself (its dev override only works with a --dev
    server), so this one uses a real slug served by the local origin with the fixture installer."""
    slug = "google-chrome/darwin"
    publish_and_sync(slug, "Google Chrome", "1.0.0", unique_fixture("qa-g-exp"), unique_identifier="com.google.Chrome")
    rc0, _ = gitops("qa-g-exp", fma_yaml((slug, {"self_service": "true"})))
    gf = fleet_by_name("qa-g-exp")
    tid = gf and title_in(gf, slug)
    out_dir = os.path.join(GITOPS_DIR, "export")
    g = subprocess.run([CTL, "generate-gitops", "--config", CTL_CFG, "--fleet", "qa-g-exp", "--dir", out_dir, "--force",
                        "--insecure"],  # throwaway server: real enroll secrets, else the export has placeholders that don't apply
                       capture_output=True, text=True, timeout=300)
    files = [os.path.join(r, f) for r, _, fs in os.walk(out_dir) for f in fs if f.endswith((".yml", ".yaml"))]
    fleet_file = next((f for f in files if "qa-g-exp" in open(f).read() and re.search(r"^name:", open(f).read(), re.M)), None)
    exported = open(fleet_file).read() if fleet_file else ""
    rc2, out2 = None, ""
    if fleet_file:
        # the export keeps `secrets:` even though enroll secrets are excepted from GitOps by default, so its own
        # output won't apply (#47820, open); drop that block, which isn't what this test is about
        lines, keep, skip = open(fleet_file).read().splitlines(), [], None
        for l in lines:
            ind = len(l) - len(l.lstrip())
            if skip is not None and l.strip() and (ind < skip or (ind == skip and not l.lstrip().startswith("- "))):
                skip = None
            if skip is None and l.strip() == "secrets:":
                skip = ind
                continue
            if skip is None:
                keep.append(l)
        open(fleet_file, "w").write("\n".join(keep) + "\n")
        det_secrets_dropped = len(lines) - len(keep)
        r = subprocess.run([CTL, "gitops", "--config", CTL_CFG, "-f", fleet_file], capture_output=True, text=True,
                           cwd=os.path.dirname(fleet_file), timeout=900)
        rc2, out2 = r.returncode, r.stdout + r.stderr
    tid_after = gf and title_in(gf, slug)
    det = {"generate_rc": g.returncode, "generate_err": (g.stderr or "")[-200:], "fleet_file": fleet_file and os.path.relpath(fleet_file, out_dir),
           "slug_in_export": slug in exported or any(slug in open(f).read() for f in files),
           "reapply_rc": rc2, "reapply_last": last_line(out2 or ""), "title_same": tid == tid_after,
           "secrets_lines_dropped_for_47820": det_secrets_dropped if fleet_file else None}
    return (rc0 == 0 and g.returncode == 0 and det["slug_in_export"] and rc2 == 0 and det["title_same"]), det


def ensure_label(name):
    s, d = api("POST", "/labels", {"name": name, "query": "SELECT 1;", "description": "qa-pipe fixture"})
    if s < 300:
        return (d.get("label") or {}).get("id")
    rows = api("GET", "/labels?per_page=500")[1].get("labels") or []
    return next((l["id"] for l in rows if l["name"] == name), None)


def cached_versions(tid, fid):
    return [v.get("version") for v in package(tid, fid).get("fleet_maintained_versions") or []]


def test_gitops_labels_reach_cached_versions(fid):
    """#59131 (customer escape): changing an FMA's labels_include_any in GitOps must reach every cached version, so
    the old label can be deleted afterwards. Today only the active version's row changes, and deleting the old label
    fails with a foreign key error that doesn't name the software."""
    slug, fleet = "qa-g-lbl/darwin", "qa-g-lbl"
    la, lb = "qa-g-lbl-a", "qa-g-lbl-b"
    la_id, lb_id = ensure_label(la), ensure_label(lb)
    if not (la_id and lb_id):
        return False, {"error": "precondition: couldn't create the two labels"}
    publish_and_sync(slug, "QA G Lbl", "1.0.0", unique_fixture("qa-g-lbl-1"))
    rc1, _ = gitops(fleet, fma_yaml((slug, {"labels_include_any": f"[{la}]"})))
    publish_and_sync(slug, "QA G Lbl", "2.0.0", unique_fixture("qa-g-lbl-2"))
    rc2, _ = gitops(fleet, fma_yaml((slug, {"labels_include_any": f"[{la}]"})))
    gf = fleet_by_name(fleet)
    tid = gf and title_in(gf, slug)
    if tid and "1.0.0" not in cached_versions(tid, gf):
        run_cron("maintained_apps_auto_update")
    cached = tid and cached_versions(tid, gf)
    det = {"rc": [rc1, rc2], "fleet": gf, "title": tid, "cached": cached}
    if not tid or package(tid, gf)["version"] != "2.0.0" or "1.0.0" not in (cached or []):
        det["error"] = "precondition: 2.0.0 isn't active with 1.0.0 cached"
        return False, det
    rc3, out3 = gitops(fleet, fma_yaml((slug, {"labels_include_any": f"[{lb}]"})))
    active_labels = [l.get("name") for l in package(tid, gf).get("labels_include_any") or []]
    s_del, d_del = api("DELETE", f"/labels/id/{la_id}")  # by ID: Fleet 5 removed DELETE /labels/{name} (410)
    msg = (d_del or {}).get("message", "") + " " + " ".join(e.get("reason", "") for e in (d_del or {}).get("errors") or [])
    det.update({"rc_relabel": rc3, "active_labels": active_labels, "delete_old_label_status": s_del,
                "delete_message": msg.strip()[:200], "relabel_last": last_line(out3)})
    return rc3 == 0 and active_labels == [lb] and s_del < 300, det


def variant_swap(fid, fleet, gap):
    """#57052 (customer escape): a fleet that had an FMA switches to its @variant (same unique identifier, e.g. Druva
    inSync -> Druva inSync (GovCloud)) and points a policy's install automation at the variant. The apply must leave
    the policy with the variant as its automation, never "could not resolve software title ID" and an empty
    automation. Also records the title name after the swap (#57051: it kept the base app's name)."""
    base, var = "qa-g-dv/darwin", "qa-g-dv@gov/darwin"
    pol = lambda slug: ("policies:\n  - name: qa-g-dv installed\n    platform: darwin\n"
                        "    query: \"SELECT 1 FROM apps WHERE bundle_identifier = 'com.qa.gdv';\"\n"
                        f"    install_software:\n      fleet_maintained_app_slug: {slug}\n")
    rc1, out1 = gitops(fleet, fma_yaml((base, {})) + pol(base))
    if gap:  # the customer's order: the base app leaves the fleet in one apply, the variant arrives in a later one
        gitops(fleet, "software:\n  fleet_maintained_apps: []\npolicies: []\n")
    rc2, out2 = gitops(fleet, fma_yaml((var, {})) + pol(var))
    gf = fleet_by_name(fleet)
    tid = gf and title_in(gf, var)
    pols = {p["name"]: p for p in list_policies(gf)} if gf else {}
    auto = ((pols.get("qa-g-dv installed") or {}).get("install_software") or {}).get("software_title_id")
    name = tid and api("GET", f"/software/titles/{tid}?{FP}={gf}")[1].get("software_title", {}).get("name")
    unresolved = "could not resolve software title" in out2
    det = {"rc": [rc1, rc2], "variant_title": tid, "automation_title": auto, "title_name_after_swap": name,
           "unresolved_warning": unresolved, "last": last_line(out2 if rc1 == 0 else out1)}
    return bool(rc1 == rc2 == 0 and tid and auto == tid and not unresolved), det


def test_gitops_variant_swap_keeps_install_automation(fid):
    """#57052 (customer escape): a fleet that had an FMA switches to its @variant (same unique identifier, e.g. Druva
    inSync -> Druva inSync (GovCloud)) and points a policy's install automation at the variant, in one apply or with
    the base removed in an earlier apply. Either way the policy must end with the variant as its automation, never
    "could not resolve software title ID" and an empty automation. Also records the title name after the swap
    (#57051: it keeps the base app's name)."""
    ORIGIN.publish("qa-g-dv/darwin", "QA G Druva", "1.0.0", unique_fixture("qa-g-dv"), unique_identifier="com.qa.gdv")
    publish_and_sync("qa-g-dv@gov/darwin", "QA G Druva (Gov)", "1.0.0", unique_fixture("qa-g-dvgov"), unique_identifier="com.qa.gdv")
    ok1, d1 = variant_swap(fid, "qa-g-dv", gap=False)
    ok2, d2 = variant_swap(fid, "qa-g-dv2", gap=True)
    return ok1 and ok2, {"same_apply": d1, "base_removed_first": d2}


# ---------- failed auto-updates (PLAN-gitops-autoupdate.md, Part A): the cron fails on an app that's in use ----------

def db(sql):
    """Rows from the throwaway's database, or None when the query fails (a schema without these columns)."""
    name = open(os.path.join(ST, "db")).read().strip()
    r = subprocess.run(["docker", "exec", "fleet-mysql-1", "mysql", "-uroot", "-ptoor", "-N", "-B", name, "-e", sql],
                       capture_output=True, text=True)
    return None if r.returncode else [l.split("\t") for l in r.stdout.splitlines() if l]


def ensure_fleet(name):
    fid = fleet_by_name(name)
    if fid:
        return fid
    d = api("POST", "/fleets" if FP == "fleet_id" else "/teams", {"name": name})[1]
    return (d.get("fleet") or d.get("team") or {}).get("id")


def listed(fid, tid):
    rows = api("GET", f"/software/titles?{FP}={fid}&available_for_install=true&per_page=500")[1].get("software_titles") or []
    return any(r.get("id") == tid for r in rows)


def fma_invariants(slug, expect):
    """What has to hold for an FMA after any cron pass or GitOps run, failed or not (#62334). expect maps a fleet id
    to its active version, "*" for any version, or None when the app was removed from that fleet. Returns problems."""
    problems, tids = [], set()
    for fid, want in expect.items():
        tid = title_in(fid, slug)
        if want is None:
            if tid:
                problems.append(f"fleet {fid}: removed, but the catalog still shows it as added (title {tid})")
            continue
        if not tid:
            problems.append(f"fleet {fid}: the catalog doesn't show it as added")
            continue
        tids.add(tid)
        if not listed(fid, tid):
            problems.append(f"fleet {fid}: title {tid} is missing from the fleet's software list")
        try:
            ver = package(tid, fid)["version"]
        except Exception as e:
            problems.append(f"fleet {fid}: title {tid} has no installer ({type(e).__name__}: {e})")
            continue
        if want != "*" and ver != want:
            problems.append(f"fleet {fid}: active version {ver}, expected {want}")
        for pol in list_policies(fid):
            for key in ("patch_software", "install_software"):
                t = (pol.get(key) or {}).get("software_title_id")
                if t and t != tid and pol["name"].startswith("qa-au-"):
                    problems.append(f"fleet {fid}: policy {pol['id']} {key} points at title {t}, not {tid}")
            if want != "*" and (pol.get("patch_software") or {}).get("software_title_id") == tid and f"'{want}'" not in pol.get("query", ""):
                problems.append(f"fleet {fid}: patch policy {pol['id']}'s query isn't for {want}")
    fleets = ",".join(str(f) for f in expect)
    for tid in tids:
        rows = db(f"""SELECT global_or_team_id, SUM(is_active) FROM software_installers
                      WHERE title_id = {tid} AND fleet_maintained_app_id IS NOT NULL AND global_or_team_id IN ({fleets})
                      GROUP BY global_or_team_id HAVING SUM(is_active) <> 1""")
        problems += [f"fleet {g}: {n} active installers for title {tid}, expected 1" for g, n in rows or []]
    rows = db(f"""SELECT p.id, p.team_id, p.software_installer_id, COALESCE(si.is_active, 'missing') FROM policies p
                  LEFT JOIN software_installers si ON si.id = p.software_installer_id
                  WHERE p.team_id IN ({fleets}) AND p.software_installer_id IS NOT NULL
                    AND (si.id IS NULL OR si.is_active = 0 OR si.global_or_team_id <> p.team_id)""")
    problems += [f"fleet {t}: policy {pid} automation points at installer {i} (active: {a})" for pid, t, i, a in rows or []]
    return problems


def installer_rows(tid, version):
    rows = db(f"SELECT COUNT(*) FROM software_installers WHERE title_id = {tid} AND version = '{version}'")
    return int(rows[0][0]) if rows else None


def cron_errors(log, slug):
    """{fleet id: the error} for each fleet the auto-update pass logged an error for on this slug."""
    out = {}
    for l in log.splitlines():
        if f"slug={slug}" in l and "err=" in l:
            m = re.search(r"\b(?:fleet|team)_id=(\d+)", l)  # team_id= before Fleet 5
            out.setdefault(int(m.group(1)) if m else 0, re.sub(r'.*err="?', "", l)[:160])
    return out


def au_setup(tag, n=3, pin_first=True):
    """An FMA at 1.0.0 in n new fleets (qa-au-<tag>-1..n), each with a patch policy that installs it, the first one
    pinned to 1.0.0. Returns (slug, name, title id, fleet ids)."""
    slug, name = f"qa-au-{tag}/darwin", f"QA AU {tag}"
    publish_and_sync(slug, name, "1.0.0", unique_fixture(f"qa-au-{tag}-1"), patched=True)
    fleets, tid = [], None
    for i in range(1, n + 1):
        fid = ensure_fleet(f"qa-au-{tag}-{i}")
        s, d = add(slug, fid)
        tid = d.get("software_title_id") or title_in(fid, slug)
        if not tid:
            raise RuntimeError(f"add to fleet {fid}: {s} {d.get('message')}")
        s, d = create_patch_policy(fid, tid, f"qa-au-{tag} patch")
        if s >= 300:
            raise RuntimeError(f"patch policy in fleet {fid}: {s} {d.get('message')}")
        fleets.append(fid)
    if pin_first and pin(tid, fleets[0], "1.0.0")[0] >= 300:
        raise RuntimeError("pin 1.0.0 failed")
    return slug, name, tid, fleets


def release(slug, name, version, fixture, **fault):
    """Publish a version (with any origin fault), sync the catalog, run one auto-update pass; returns its log."""
    ORIGIN.publish(slug, name, version, fixture, patched=True, **fault)
    run_cron("maintained_apps")
    return run_cron("maintained_apps_auto_update")


def failed_release(tag, **fault):
    """Shared body of the single-failure tests: 1.1.0 fails to arrive in the two unpinned fleets, every fleet keeps
    1.0.0 intact, then the vendor recovers and the next pass promotes 1.1.0 where the pin allows."""
    slug, name, tid, fleets = au_setup(tag)
    pinned, f2, f3 = fleets
    fx = unique_fixture(f"qa-au-{tag}-2")
    log = release(slug, name, "1.1.0", fx, **fault)
    det = {"fleets": fleets, "title": tid, "failed_pass": {
        "problems": fma_invariants(slug, {f: "1.0.0" for f in fleets}),
        "installer_rows_1.1.0": installer_rows(tid, "1.1.0"), "errors_logged": cron_errors(log, slug)}}
    release(slug, name, "1.1.0", fx)
    det["after_recovery"] = fma_invariants(slug, {pinned: "1.0.0", f2: "1.1.0", f3: "1.1.0"})
    ok = (not det["failed_pass"]["problems"] and det["failed_pass"]["installer_rows_1.1.0"] in (0, None)
          and not det["after_recovery"])
    return ok, det


def test_autoupdate_download_fails_keeps_app(fid):
    """The vendor's server fails the download in each way it does in the soak (404, 500, a hang past the timeout, a
    cut-off body). Every fleet keeps 1.0.0, visible and patchable, with no row for 1.1.0; once the server recovers,
    1.1.0 is promoted in the unpinned fleets and the pinned one stays."""
    results = {}
    for label, fault in (("404", {"status": 404}), ("500", {"status": 500}), ("hang", {"hang": 30}),
                         ("truncated", {"truncate": 100})):
        results[label] = failed_release(f"dl{label}", **fault)
    return all(ok for ok, _ in results.values()), {k: d for k, (_, d) in results.items()}


def test_autoupdate_hash_mismatch_keeps_app(fid):
    """The vendor re-hashed the file under the same version (Logi Options+, foobar2000, ocenaudio): the same checks,
    and the mismatch is logged for each unpinned fleet, not as one failure for the whole pass."""
    ok, det = failed_release("sha", sha="0" * 64)
    logged = set(det["failed_pass"]["errors_logged"])
    det["logged_per_fleet"] = set(det["fleets"][1:]) <= logged
    return ok and det["logged_per_fleet"], det


def test_autoupdate_corrupt_installer_keeps_app(fid):
    """The vendor serves a broken archive whose hash matches the manifest. Fleet can't tell from the hash, and doesn't
    read a .zip's metadata, so it may promote it; whichever it does, every fleet has to agree and stay consistent."""
    slug, name, tid, fleets = au_setup("corrupt")
    pinned, f2, f3 = fleets
    log = release(slug, name, "1.1.0", unique_fixture("qa-au-corrupt-2"), corrupt=True)
    v2, v3 = package(tid, f2)["version"], package(tid, f3)["version"]
    problems = fma_invariants(slug, {pinned: "1.0.0", f2: v2, f3: v3})
    det = {"fleets": fleets, "active_unpinned": [v2, v3], "problems": problems, "errors_logged": cron_errors(log, slug)}
    return not problems and v2 == v3 and v2 in ("1.0.0", "1.1.0"), det


def test_autoupdate_partial_failure_across_fleets(fid):
    """The download fails for the first fleet the pass reaches and works for the next: one fleet is promoted and the
    other isn't, both stay consistent, and the next pass catches the other up from the stored bytes."""
    slug, name, tid, fleets = au_setup("partial")
    pinned, f2, f3 = fleets
    fx = unique_fixture("qa-au-partial-2")
    ORIGIN.reset_hits()
    log = release(slug, name, "1.1.0", fx, fail_first=1)
    vers = {f: package(tid, f)["version"] for f in (f2, f3)}
    first = fma_invariants(slug, {pinned: "1.0.0", **vers})
    gets1 = installer_gets(os.path.basename(fx))
    ORIGIN.reset_hits()
    run_cron("maintained_apps_auto_update")
    second = fma_invariants(slug, {pinned: "1.0.0", f2: "1.1.0", f3: "1.1.0"})
    det = {"fleets": fleets, "after_first_pass": vers, "first_problems": first, "installer_GETs_first": gets1,
           "errors_logged": cron_errors(log, slug), "second_problems": second,
           "installer_GETs_second": installer_gets(os.path.basename(fx))}
    ok = (sorted(vers.values()) == ["1.0.0", "1.1.0"] and not first and not second and det["installer_GETs_second"] == 0)
    return ok, det


def gitops_files(bodies):
    """Start one fleetctl gitops run over several fleet files ({fleet name: body}), the way customers apply a repo."""
    os.makedirs(GITOPS_DIR, exist_ok=True)
    args = []
    for fleet, body in bodies.items():
        p = os.path.join(GITOPS_DIR, f"{fleet}.yml")
        open(p, "w").write(f"name: {fleet}\n" + body)
        args += ["-f", p]
    return subprocess.Popen([CTL, "gitops", "--config", CTL_CFG, *args], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)


# (GitOps starts first, seconds before the other starts), cycled across race rounds. A pass takes under a second and
# a GitOps run about 5 s; starts further apart than ~1 s either miss each other or find GitOps already promoted the app.
RACE_SCHEDULE = [(False, 0), (True, 0), (True, 0.5), (True, 1.0)]


def _log_epoch(line):
    m = re.match(r"ts=(\S+?)Z? ", line)
    return datetime.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S").replace(
        tzinfo=datetime.timezone.utc).timestamp() if m else None


def race_timing(log, slug, g0, g1):
    """How one race round's auto-update pass and GitOps run lined up. The server logs whole seconds, so the cron's
    window is widened to [start, finish + 1 s) and overlap_s is an upper bound; app_lines_during_gitops (the pass's
    log lines for this app inside the GitOps window) is the stronger sign that both worked on it at once."""
    cron = [l for l in log.splitlines() if "cron=maintained_apps_auto_update" in l]
    start = next((_log_epoch(l) for l in cron if "msg=starting" in l), None)
    end = next((_log_epoch(l) for l in cron if 'msg="run finished"' in l), None)
    t = {"gitops_s": round(g1 - g0, 1), "cron_start_vs_gitops_s": None, "cron_s": None, "overlap_s": 0,
         "app_lines_during_gitops": 0}
    if start is None or end is None:
        return t
    t["cron_start_vs_gitops_s"], t["cron_s"] = round(start - g0, 1), round(end + 1 - start, 1)
    t["overlap_s"] = round(max(0.0, min(g1, end + 1) - max(g0, start)), 1)
    t["app_lines_during_gitops"] = sum(1 for l in cron if f"slug={slug}" in l
                                       and (e := _log_epoch(l)) is not None and int(g0) <= e <= g1)
    return t


def test_autoupdate_promote_vs_gitops_race(fid):
    """#62334's setup: one FMA with a patch policy in 4 GitOps-managed fleets. Each round releases a new version, then
    runs the auto-update pass while a GitOps run applies all 4 fleets: two unchanged, one removing or re-adding the
    app, one pinning the previous version or going back to latest. After every round, each fleet has to be intact
    and a quiet pass has to settle it where its file says. Records how many rounds broke, and each round's timing:
    a run where the cron never worked on the app during a GitOps run didn't test the race, so it fails as
    inconclusive instead of passing."""
    slug, name = "qa-au-race/darwin", "QA AU Race"
    n_rounds, cap = int(os.environ.get("PIPE_RACE_ROUNDS", "20")), 15 * 60
    publish_and_sync(slug, name, "1.0.0", unique_fixture("qa-au-race-0"), patched=True)
    names = [f"qa-au-race-{i}" for i in range(1, 5)]
    pol = (f"policies:\n  - name: qa-au-race patch\n    type: patch\n    fleet_maintained_app_slug: {slug}\n"
           "    install_software: true\n")

    def body(present=True, version=None):
        if not present:
            return "software:\n  fleet_maintained_apps: []\npolicies: []\n"
        return fma_yaml((slug, {"version": f'"{version}"'} if version else {})) + pol

    g = gitops_files({n: body() for n in names})
    out0 = g.communicate(timeout=900)[0]
    if g.returncode:
        return False, {"error": "precondition: the first apply failed", "last": last_line(out0)}
    fleets = [fleet_by_name(n) for n in names]
    broken, timing, rounds, t0 = [], [], 0, time.time()
    for r in range(1, n_rounds + 1):
        if time.time() - t0 > cap:
            break
        v, prev = f"1.{r}.0", f"1.{r - 1}.0"
        ORIGIN.publish(slug, name, v, unique_fixture(f"qa-au-race-{r}"), patched=True)
        run_cron("maintained_apps")
        f3_present, f4_pin = r % 2 == 0, (prev if r % 2 else None)
        log = os.path.join(ST, "server.log")
        off = os.path.getsize(log)
        files = {names[0]: body(), names[1]: body(), names[2]: body(f3_present), names[3]: body(True, f4_pin)}
        # vary who starts first and by how much, so the rounds sample different interleavings
        gitops_first, delay = RACE_SCHEDULE[(r - 1) % len(RACE_SCHEDULE)]
        trigger = lambda: subprocess.run([CTL, "trigger", "--config", CTL_CFG, "--name", "maintained_apps_auto_update"],
                                         check=True, capture_output=True)
        if gitops_first:
            g0, g = time.time(), gitops_files(files)
            time.sleep(delay)
            trigger()
        else:
            trigger()
            time.sleep(delay)
            g0, g = time.time(), gitops_files(files)
        out = g.communicate(timeout=900)[0]
        g1 = time.time()
        deadline = time.time() + 900
        while time.time() < deadline:
            with open(log, "rb") as f:
                f.seek(off)
                new = f.read().decode(errors="replace")
            if re.search(r'msg="run finished".*cron=maintained_apps_auto_update( |$)|cron=maintained_apps_auto_update .*msg="run finished"', new):
                break
            time.sleep(1)
        during = fma_invariants(slug, {fleets[0]: "*", fleets[1]: "*", fleets[2]: "*" if f3_present else None, fleets[3]: "*"})
        run_cron("maintained_apps_auto_update")
        settled = fma_invariants(slug, {fleets[0]: v, fleets[1]: v, fleets[2]: v if f3_present else None,
                                        fleets[3]: f4_pin or v})
        rounds = r
        t = race_timing(new, slug, g0, g1)
        t.update(round=r, order="gitops first" if gitops_first else "cron first", delay=delay)
        timing.append(t)
        if g.returncode or during or settled:
            broken.append({"round": r, "gitops_rc": g.returncode, "gitops_last": last_line(out) if g.returncode else "",
                           "during": during, "settled": settled, "cron_errors": cron_errors(new, slug), "timing": t})
    raced = sum(1 for t in timing if t["app_lines_during_gitops"])
    det = {"fleets": fleets, "rounds": rounds, "broken_rounds": len(broken), "broken": broken[:5],
           "overlapped_rounds": sum(1 for t in timing if t["overlap_s"] > 0),
           "rounds_with_cron_work_on_the_app_during_gitops": raced,
           "timing": timing, "minutes": round((time.time() - t0) / 60, 1)}
    if rounds and not raced:
        det["error"] = "inconclusive: the cron never worked on the app during a GitOps run, so the race wasn't exercised"
    return rounds > 0 and raced > 0 and not broken, det


def test_autoupdate_then_delete_and_readd(fid):
    """#62334's 404/409: after a failed auto-update, the admin can still remove the app (once its patch policy is
    gone, which Fleet requires) and add it back, and the next pass leaves both fleets on the new version."""
    slug, name, tid, fleets = au_setup("del", n=2, pin_first=False)
    a, b = fleets
    fx = unique_fixture("qa-au-del-2")
    release(slug, name, "1.1.0", fx, sha="0" * 64)
    failed = fma_invariants(slug, {a: "1.0.0", b: "1.0.0"})
    ORIGIN.publish(slug, name, "1.1.0", fx, patched=True)  # the catalog catches up with the vendor's new hash
    run_cron("maintained_apps")
    pids = [p["id"] for p in list_policies(a) if (p.get("patch_software") or {}).get("software_title_id") == tid]
    s_pol = api("POST", policies_path(a) + "/delete", {"ids": pids})[0] if pids else None
    s_del, d_del = api("DELETE", f"/software/titles/{tid}/available_for_install?{FP}={a}")
    s_add, d_add = add(slug, a)
    tid2 = d_add.get("software_title_id") or title_in(a, slug)
    s_p2 = create_patch_policy(a, tid2, "qa-au-del patch")[0] if tid2 else None
    run_cron("maintained_apps_auto_update")
    after = fma_invariants(slug, {a: "1.1.0", b: "1.1.0"})
    msg = lambda d: ((d or {}).get("message", "") + " " + " ".join(e.get("reason", "") for e in (d or {}).get("errors") or [])).strip()[:200]
    det = {"fleets": fleets, "after_failure": failed, "delete_patch_policy": s_pol, "delete_status": s_del,
           "delete_message": msg(d_del) if s_del >= 300 else "", "readd_status": s_add,
           "readd_message": msg(d_add) if s_add >= 300 else "", "patch_policy_again": s_p2, "after": after}
    return (not failed and s_pol is not None and s_pol < 300 and s_del < 300 and s_add < 300 and s_p2 is not None
            and s_p2 < 300 and not after), det


# ---------- GitOps additions (PLAN-gitops-autoupdate.md, Part B): how customers run GitOps against FMAs ----------

def patch_yaml(fleet, slug):
    return f"policies:\n  - name: {fleet} patch\n    type: patch\n    fleet_maintained_app_slug: {slug}\n"


def team_installers(tid, fid):
    """(version, is_active) of every installer row this fleet has for the title, cached versions included."""
    return [(v, a) for v, a in db(f"SELECT version, is_active FROM software_installers WHERE title_id = {tid} "
                                  f"AND global_or_team_id = {fid} ORDER BY uploaded_at") or []]


def test_gitops_pinned_version_from_other_fleet(fid):
    """#61820 (customer escape): fleet A has 1.0.0 cached and pinned after 1.1.0 came out. A GitOps file adding the same
    app to fleet B pinned to 1.0.0 should reuse those bytes and apply, not fail with "version is not available"."""
    slug = "qa-g-pinx/darwin"
    fx1 = unique_fixture("qa-g-pinx-1")
    publish_and_sync(slug, "QA G PinX", "1.0.0", fx1, patched=True)
    rc1, _ = gitops("qa-g-pinx-a", fma_yaml((slug, {})))
    publish_and_sync(slug, "QA G PinX", "1.1.0", unique_fixture("qa-g-pinx-2"), patched=True)
    run_cron("maintained_apps_auto_update")
    rc2, _ = gitops("qa-g-pinx-a", fma_yaml((slug, {"version": '"1.0.0"'})))
    a = fleet_by_name("qa-g-pinx-a")
    tid = a and title_in(a, slug)
    det = {"rc_a": [rc1, rc2], "a_active": tid and package(tid, a)["version"], "a_cached": tid and cached_versions(tid, a)}
    if det["a_active"] != "1.0.0":
        det["error"] = "precondition: fleet A isn't on a pinned 1.0.0 with 1.1.0 published"
        return False, det
    ORIGIN.reset_hits()
    rc3, out3 = gitops("qa-g-pinx-b", fma_yaml((slug, {"version": '"1.0.0"'})))
    b = fleet_by_name("qa-g-pinx-b")
    tb = b and title_in(b, slug)
    det.update({"rc_b": rc3, "b_active": tb and package(tb, b)["version"],
                "installer_GETs_1.0.0": installer_gets(os.path.basename(fx1)), "last": last_line(out3)})
    return rc3 == 0 and det["b_active"] == "1.0.0", det


def test_gitops_multi_fleet_apply(fid):
    """One fleetctl gitops run over three fleet files with the same FMA, the way customers apply a repo: plain, pinned
    to the current version, and limited to a label. All three apply, each fleet is intact, and the installer is
    downloaded once for all of them."""
    slug = "qa-g-multi/darwin"
    fx = unique_fixture("qa-g-multi")
    publish_and_sync(slug, "QA G Multi", "1.0.0", fx, patched=True)
    lbl = "qa-g-multi-lbl"
    if not ensure_label(lbl):
        return False, {"error": "precondition: couldn't create the label"}
    names = ["qa-g-multi-1", "qa-g-multi-2", "qa-g-multi-3"]
    bodies = {names[0]: fma_yaml((slug, {})) + patch_yaml(names[0], slug),
              names[1]: fma_yaml((slug, {"version": '"1.0.0"'})) + patch_yaml(names[1], slug),
              names[2]: fma_yaml((slug, {"labels_include_any": f"[{lbl}]"})) + patch_yaml(names[2], slug)}
    ORIGIN.reset_hits()
    g = gitops_files(bodies)
    out = g.communicate(timeout=900)[0]
    fleets = [fleet_by_name(n) for n in names]
    det = {"rc": g.returncode, "fleets": fleets, "installer_GETs": installer_gets(os.path.basename(fx)),
           "last": last_line(out)}
    if g.returncode or not all(fleets):
        return False, det
    det["problems"] = fma_invariants(slug, {f: "1.0.0" for f in fleets})
    t3 = title_in(fleets[2], slug)
    det["labeled_fleet_labels"] = [l.get("name") for l in package(t3, fleets[2]).get("labels_include_any") or []] if t3 else None
    det["pinned_fleet_pin"] = package(title_in(fleets[1], slug), fleets[1]).get("pinned_version")
    return (not det["problems"] and det["labeled_fleet_labels"] == [lbl] and det["pinned_fleet_pin"] == "1.0.0"
            and det["installer_GETs"] == 1), det


def test_gitops_after_failed_autoupdate(fid):
    """#62334's GitOps symptom: after the auto-update cron fails on an app (here a vendor re-hash), reapplying the
    fleet's unchanged file must work, or fail only with a message naming the hash, and leave the fleet intact; once
    the catalog catches up, the same file applies and the fleet moves to the new version."""
    slug, fleet = "qa-g-afail/darwin", "qa-g-afail"
    publish_and_sync(slug, "QA G AFail", "1.0.0", unique_fixture("qa-g-afail-1"), patched=True)
    body = fma_yaml((slug, {})) + patch_yaml(fleet, slug)
    rc1, _ = gitops(fleet, body)
    gf = fleet_by_name(fleet)
    fx2 = unique_fixture("qa-g-afail-2")
    log = release(slug, "QA G AFail", "1.1.0", fx2, sha="0" * 64)
    after_cron = fma_invariants(slug, {gf: "1.0.0"})
    rc2, out2 = gitops(fleet, body)
    while_broken = fma_invariants(slug, {gf: "1.0.0"})
    ORIGIN.publish(slug, "QA G AFail", "1.1.0", fx2, patched=True)
    run_cron("maintained_apps")
    rc3, out3 = gitops(fleet, body)
    recovered = fma_invariants(slug, {gf: "1.1.0"})
    det = {"fleet": gf, "rc_first": rc1, "cron_errors": cron_errors(log, slug), "after_cron": after_cron,
           "reapply_while_broken_rc": rc2, "reapply_while_broken_last": last_line(out2), "while_broken": while_broken,
           "reapply_after_fix_rc": rc3, "reapply_after_fix_last": last_line(out3), "recovered": recovered}
    broken_ok = rc2 == 0 or re.search(r"hash|sha", out2, re.I)
    return (rc1 == 0 and not after_cron and bool(broken_ok) and not while_broken and rc3 == 0 and not recovered), det


def test_gitops_remove_while_cached_versions(fid):
    """Removing an FMA from a fleet that has a pin and an older cached version takes all of it away (no installer rows
    left, nothing listed, the catalog doesn't show it as added), and adding it back starts clean on the newest
    version."""
    slug, fleet = "qa-g-rmc/darwin", "qa-g-rmc"
    publish_and_sync(slug, "QA G RmC", "1.0.0", unique_fixture("qa-g-rmc-1"), patched=True)
    rc1, _ = gitops(fleet, fma_yaml((slug, {})) + patch_yaml(fleet, slug))
    gf = fleet_by_name(fleet)
    release(slug, "QA G RmC", "1.1.0", unique_fixture("qa-g-rmc-2"))
    rc2, _ = gitops(fleet, fma_yaml((slug, {"version": '"1.0.0"'})) + patch_yaml(fleet, slug))
    tid = title_in(gf, slug)
    det = {"fleet": gf, "rc_setup": [rc1, rc2], "before": tid and team_installers(tid, gf)}
    if not tid or package(tid, gf)["version"] != "1.0.0" or len(det["before"] or []) < 2:
        det["error"] = "precondition: not pinned to 1.0.0 with two cached versions"
        return False, det
    rc3, out3 = gitops(fleet, "software:\n  fleet_maintained_apps: []\npolicies: []\n")
    det.update({"rc_remove": rc3, "remove_last": last_line(out3), "rows_after_remove": team_installers(tid, gf),
                "removed": fma_invariants(slug, {gf: None}), "listed_after_remove": listed(gf, tid)})
    rc4, out4 = gitops(fleet, fma_yaml((slug, {})) + patch_yaml(fleet, slug))
    det.update({"rc_readd": rc4, "readd_last": last_line(out4), "readded": fma_invariants(slug, {gf: "1.1.0"})})
    t2 = title_in(gf, slug)
    det["pin_after_readd"] = t2 and package(t2, gf).get("pinned_version")
    return (rc3 == 0 and not det["rows_after_remove"] and not det["removed"] and not det["listed_after_remove"]
            and rc4 == 0 and not det["readded"] and not det["pin_after_readd"]), det


# Tests that fail by design until an open bug is fixed. On an RC run they read "known open bug", so a new failure
# stands out; when one starts passing, retest that issue (fleet-bug-retest). Once the fix is in a build, give the
# entry the release that ships it, ("#n", "X.Y.Z"): builds older than X.Y.Z still read KNOWN; on X.Y.Z, its RCs and
# main a pass is a plain PASS and a failure is a FAIL (the bug came back). Remove the entry once the release target
# is X.Y.Z or later.
KNOWN_OPEN = {"test_hash_mismatch_error": "#55360", "test_download_failure_error": "#56891",
              "test_pinned_script_refresh": ("#53009", "5.1.0"), "test_unsatisfiable_caret_rejected": ("#53008", "5.1.0"),
              "test_gitops_duplicate_fma_rejected": ("#56507", "5.1.0"),
              "test_gitops_version_error_names_versions": ("#56508", "5.1.0"),
              "test_gitops_labels_reach_cached_versions": "#59131",
              "test_gitops_pinned_version_from_other_fleet": "#61820"}


def release_of(version):
    """(5, 1, 0) for "5.1.0" or an RC of it ("5.1.0-rc.2612151645"); None for a build that isn't one (main)."""
    m = re.match(r"v?(\d+)\.(\d+)\.(\d+)", version or "")
    return tuple(map(int, m.groups())) if m else None


def known_bug(test, version):
    """The open bug this test's failure is expected from on this build, or None. Main counts as newer than any
    release: fixes land there first."""
    entry = KNOWN_OPEN.get(test)
    if isinstance(entry, tuple):
        build = release_of(version)
        return entry[0] if build is not None and build < release_of(entry[1]) else None
    return entry


def verdict(test, ok, version):
    known = known_bug(test, version)
    if ok:
        return f"PASS (was failing for {known}: retest it)" if known else "PASS"
    return f"KNOWN {known}" if known else "FAIL"

TESTS = [test_newest_version_active, test_script_only_refresh, test_admin_script_edit_kept,
         test_no_redownload_hashless, test_hash_mismatch_error, test_download_failure_error,
         test_patch_policy_follows_promotion, test_pin_holds_on_new_release, test_pin_moves_patch_policy,
         test_pinned_script_refresh, test_unsatisfiable_caret_rejected, test_pin_uncached_version_rejected,
         test_gitops_adds_fma, test_gitops_reapply_no_redownload, test_gitops_dry_run_no_download,
         test_gitops_duplicate_fma_rejected, test_gitops_caret_unsatisfiable_rejected,
         test_gitops_version_error_names_versions, test_gitops_patch_and_install_policy_same_slug,
         test_gitops_swap_same_bundle_id, test_generate_gitops_roundtrip,
         test_gitops_labels_reach_cached_versions, test_gitops_variant_swap_keeps_install_automation,
         test_autoupdate_download_fails_keeps_app, test_autoupdate_hash_mismatch_keeps_app,
         test_autoupdate_corrupt_installer_keeps_app, test_autoupdate_partial_failure_across_fleets,
         test_autoupdate_promote_vs_gitops_race, test_autoupdate_then_delete_and_readd,
         test_gitops_pinned_version_from_other_fleet, test_gitops_multi_fleet_apply,
         test_gitops_after_failed_autoupdate, test_gitops_remove_while_cached_versions]


def main():
    k = sys.argv[sys.argv.index("-k") + 1] if "-k" in sys.argv else ""
    # the API's /version: Fleet 5 removed the public root /version (410 Gone)
    ver = json.load(urllib.request.urlopen(urllib.request.Request("http://localhost:8120/api/latest/fleet/version",
                                                                  headers={"Authorization": "Bearer " + token()})))
    fid = fleet_id()
    detect_api(fid)
    results = []
    for t in TESTS:
        if k and k not in t.__name__:
            continue
        t0 = time.time()
        try:
            ok, det = t(fid)
        except Exception as e:
            ok, det = False, {"error": f"{type(e).__name__}: {e}"}
        v = verdict(t.__name__, ok, ver["version"])
        entry = KNOWN_OPEN.get(t.__name__)
        if v == "FAIL" and isinstance(entry, tuple):
            det = {"came_back": f"{entry[0]}, fixed in {entry[1]}", **det}
        results.append({"test": t.__name__, "passed": ok, "verdict": v, "seconds": round(time.time() - t0), **det})
        print(f"{v:12}  {t.__name__:32} {json.dumps(det)[:180]}")
    stamp = datetime.date.today().isoformat()
    out = {"run_at": datetime.datetime.now().isoformat(timespec="seconds"), "build": f"{ver['version']} ({ver['revision'][:10]})", "results": results}
    os.makedirs(os.path.join(HERE, "..", "results"), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, "..", "results", f"pipeline-{stamp}-{BUILD}.json"), "w"), indent=1)
    L = [f"# L1 update-pipeline suite — {stamp}", "", f"Build: {out['build']}", "", "| Test | Result | Details |", "|---|---|---|"]
    icon = lambda r: "✅" if r["passed"] else ("⏳" if r["verdict"].startswith("KNOWN") else "❌")
    L += [f"| {r['test']} | {icon(r)} {r['verdict']} | {json.dumps({x: y for x, y in r.items() if x not in ('test', 'passed', 'verdict', 'seconds')})[:160]} |" for r in results]
    new_fail = [r["test"] for r in results if r["verdict"] == "FAIL"]
    L += ["", f"New failures: {', '.join(new_fail) if new_fail else 'none'}"]
    open(os.path.join(HERE, "..", "results", f"pipeline-{stamp}-{BUILD}.md"), "w").write("\n".join(L) + "\n")
    print(f"\n{sum(r['passed'] for r in results)}/{len(results)} passed · new failures: {len(new_fail)} · build {out['build']}")
    sys.exit(1 if new_fail else 0)


if __name__ == "__main__":
    main()
