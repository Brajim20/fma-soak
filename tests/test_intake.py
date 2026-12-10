"""intake.py: contract checks, range summary, bundle verdict, and contract coverage of the harness's API calls.
Run: python3 -m unittest discover -s tests"""
import glob, json, os, re, sys, unittest

os.environ.setdefault("FMA_SOAK_TOKEN", "test")
WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(WS, "soak"))
import intake as I  # noqa: E402

MARKERS = I.load_contract()["markers"]


class Fields(unittest.TestCase):
    def test_nested_and_list(self):
        d = {"host": {"id": 1}, "hosts": [{"fleet_id": 65}]}
        self.assertEqual(I.check_fields(d, ["host.id", "hosts[].fleet_id"]), ([], []))

    def test_fleet5_team_id_rename_is_missing(self):
        # Fleet 5 host JSON: team_id gone, fleet_id instead. A contract on team_id must break.
        self.assertEqual(I.check_fields({"host": {"fleet_id": 65}}, ["host.team_id"]), (["host.team_id"], []))

    def test_alternatives_cover_software_package_to_packages(self):
        # #58849: Fleet 5 replaced software_title.software_package with a packages list
        f = ["software_title.packages[].version|software_title.software_package.version"]
        self.assertEqual(I.check_fields({"software_title": {"packages": [{"version": "1"}]}}, f), ([], []))
        self.assertEqual(I.check_fields({"software_title": {"software_package": {"version": "1"}}}, f), ([], []))
        self.assertEqual(I.check_fields({"software_title": {"versions": []}}, f), (f, []))

    def test_empty_list_is_unverified_not_missing(self):
        self.assertEqual(I.check_fields({"hosts": []}, ["hosts[].id"]), ([], ["hosts[].id"]))


class Removal(unittest.TestCase):
    def test_410_is_a_removal(self):
        self.assertTrue(I.removal(410, {"message": "Gone"}, MARKERS))

    def test_removed_key_message_is_a_removal(self):
        # pkg/removednames ParameterFormat, the 422 Fleet 5 gave for team_id / patch_software_title_id
        body = {"message": "Validation Failed", "errors": [{"name": "team_id", "reason":
                'The "team_id" parameter is not available anymore. What to use instead: https://fleetdm.com/guides/x'}]}
        self.assertTrue(I.removal(422, body, MARKERS))

    def test_ordinary_validation_error_is_not(self):
        self.assertIsNone(I.removal(422, {"message": "Validation Failed", "errors": [{"reason": "name is required"}]}, MARKERS))
        self.assertIsNone(I.removal(404, {"message": "Resource Not Found"}, MARKERS))


class Fill(unittest.TestCase):
    def test_whole_value_becomes_int(self):
        self.assertEqual(I.fill({"fleet_id": "{fleet}", "ids": [0]}, {"fleet": 65}), {"fleet_id": 65, "ids": [0]})

    def test_in_path(self):
        self.assertEqual(I.fill("/fleets/{fleet}/policies?x={zero_uuid}", {"fleet": 65, "zero_uuid": "z"}),
                         "/fleets/65/policies?x=z")


class RunProbe(unittest.TestCase):
    def setUp(self):
        self.api = I.R.api

    def tearDown(self):
        I.R.api = self.api

    def answer(self, st, d):
        I.R.api = lambda *a, **k: (st, d)

    def test_reject_probe_refused_passes(self):
        self.answer(404, {"message": "not found"})
        r = I.run_probe({"id": "x", "call": "POST /scripts/run", "expect": "reject", "body": {"host_id": 0}}, {}, MARKERS)
        self.assertEqual(r["result"], "pass")

    def test_auth_failure_is_an_error_not_a_pass(self):
        # first local run: an expired token made every reject probe "pass" with 401
        self.answer(401, {"message": "Authentication required"})
        r = I.run_probe({"id": "x", "call": "POST /scripts/run", "expect": "reject", "body": {}}, {}, MARKERS)
        self.assertEqual(r["result"], "error")

    def test_removed_path_breaks_even_without_auth(self):
        # Fleet answers 410 for a removed path before it checks the token (#59255 policies endpoints)
        self.answer(410, {"message": 'Gone: The "POST /fleets/{fleet_id}/policies" endpoint is not available anymore.'})
        r = I.run_probe({"id": "p", "call": "POST /fleets/{fleet}/policies", "expect": "reject", "body": {}}, {"fleet": 2}, MARKERS)
        self.assertEqual(r["result"], "break")

    def test_reject_probe_refused_for_a_removed_key_breaks(self):
        self.answer(422, {"message": 'The "fleet_id" parameter is not available anymore.'})
        r = I.run_probe({"id": "x", "call": "POST /software/fleet_maintained_apps", "expect": "reject", "body": {}}, {}, MARKERS)
        self.assertEqual(r["result"], "break")

    def test_reject_probe_accepted_is_unexpected_and_cleans_up(self):
        calls = []

        def api(method, path, body=None, **k):
            calls.append((method, path, body))
            return (200, {"policy": {"id": 77}}) if path.endswith("/policies") else (200, {})
        I.R.api = api
        r = I.run_probe({"id": "p", "call": "POST /policies", "expect": "reject", "body": {},
                         "cleanup": "policy"}, {"fleet": 65}, MARKERS)
        self.assertEqual(r["result"], "unexpected")
        self.assertIn(("POST", "/policies/delete", {"ids": [77]}), calls)

    def test_ok_probe_missing_field_breaks(self):
        self.answer(200, {"host": {"team_id": 65}})
        r = I.run_probe({"id": "h", "call": "GET /hosts/{host}", "expect": "ok", "fields": ["host.fleet_id"]}, {"host": 1}, MARKERS)
        self.assertEqual(r["result"], "break")

    def test_needs_title_skips(self):
        r = I.run_probe({"id": "t", "call": "GET /software/titles/{title}", "expect": "ok", "needs": "title"}, {}, MARKERS)
        self.assertEqual(r["result"], "skipped")


class Range(unittest.TestCase):
    def cmp(self, files, msgs, total=None):
        return {"status": "ahead", "ahead_by": len(msgs), "total_commits": total or len(msgs),
                "commits": [{"commit": {"message": m}} for m in msgs], "files": [{"filename": f} for f in files]}

    def test_prs_and_areas(self):
        r = I.summarize_range(self.cmp(["frontend/a.tsx", "server/service/hosts.go", "ee/server/service/x.go"],
                                       ["Fix thing (#61098)\n\nbody (#1)", "Merge pull request #61046 from x/y", "no pr"]))
        self.assertEqual(r["prs"], [61046, 61098])
        self.assertTrue(r["frontend"])
        self.assertEqual(r["areas"], {"frontend": 1, "server": 1, "ee server": 1})
        self.assertFalse(r["truncated"])

    def test_big_jump_is_truncated(self):
        self.assertTrue(I.summarize_range(self.cmp(["a"], ["x"], total=4000))["truncated"])


class Bundle(unittest.TestCase):
    def test_stale_when_frontend_changed_but_bundle_did_not(self):
        b = {"js": "bundle-1.js"}
        self.assertEqual(I.bundle_verdict(b, dict(b), {"frontend": True})[0], "stale")

    def test_same_without_frontend_change_is_fine(self):
        b = {"js": "bundle-1.js"}
        self.assertEqual(I.bundle_verdict(b, dict(b), {"frontend": False})[0], "same")

    def test_new(self):
        self.assertEqual(I.bundle_verdict({"js": "bundle-1.js"}, {"js": "bundle-2.js"}, {"frontend": True})[0], "new")

    def test_regex_reads_fleet_markup(self):
        html = '<link href="/assets/bundle-2bbcd300abe51d872e45.css"><script src="/assets/bundle-69f4dc393d0605b57735.js">'
        self.assertEqual(I.BUNDLE_RE.findall(html), ["bundle-2bbcd300abe51d872e45.css", "bundle-69f4dc393d0605b57735.js"])


# ---------- coverage: every Fleet API call in soak/ and audit/ has a contract row ----------

CALL_RES = [
    re.compile(r'\b(?:api|call)\(\s*"(GET|POST|PATCH|PUT|DELETE)",\s*f?"([^"]+)"'),
    # multipart / download calls built by hand on the Fleet API base URL
    re.compile(r'urllib\.request\.Request\(\s*f"\{(?:R\.)?BASE\}([^"]+)"(?:[^)]*?method="(\w+)")?'),
]


def norm(path):
    """/hosts/{h['id']}/software/0/install?x=1 -> /hosts/{}/software/{}/install"""
    path = re.sub(r"\{[^{}]*(\{[^{}]*\}[^{}]*)*\}", "{}", path.split("?")[0])
    return "/".join("{}" if seg.isdigit() or seg == "intake-probe" else seg for seg in path.split("/"))


def harness_calls():
    found = set()
    for f in glob.glob(os.path.join(WS, "soak", "*.py")) + glob.glob(os.path.join(WS, "audit", "*.py")):
        if f.endswith("intake.py"):
            continue
        with open(f) as fh:
            src = fh.read()
        for m in CALL_RES[0].finditer(src):
            if m.group(2).startswith("/"):
                found.add((m.group(1), norm(m.group(2)), os.path.basename(f)))
        for m in CALL_RES[1].finditer(src):
            found.add((m.group(2) or "GET", norm(m.group(1)), os.path.basename(f)))
    return found


class Coverage(unittest.TestCase):
    def test_every_harness_call_is_in_the_contract(self):
        c = I.load_contract()
        listed = {(x["call"].split(" ", 1)[0], norm(x["call"].split(" ", 1)[1])) for x in c["probes"] + c["not_probed"]}
        missing = sorted(f"{m} {p} ({f})" for m, p, f in harness_calls() if (m, p) not in listed)
        self.assertEqual(missing, [], "add these calls to soak/contract.json (probes or not_probed with a why)")

    def test_scanner_finds_calls(self):
        # guard against the regex silently matching nothing
        self.assertGreater(len(harness_calls()), 20)

    def test_probe_ids_unique(self):
        ids = [p["id"] for p in I.load_contract()["probes"]]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
