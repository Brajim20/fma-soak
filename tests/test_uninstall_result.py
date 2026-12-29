import datetime, os, sys, unittest
from unittest import mock
os.environ.setdefault("FMA_SOAK_TOKEN", "test")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soak"))
import runner

ASKED = datetime.datetime(2026, 12, 29, 2, 4, 20, tzinfo=datetime.timezone.utc)
GD = "Uninstall exit code: 3010\nUninstall succeeded. Restart the host before installing Google Drive again.\n"


def sw(eid=None, name="Slack", status=None):
    pkg = {"last_uninstall": {"script_execution_id": eid}} if eid else {}
    return {"id": 7, "name": name, "status": status, "software_package": pkg}


def act(eid, name="Slack", at="2026-12-29T02:04:52Z", kind="uninstalled_software"):
    return {"type": kind, "created_at": at, "details": {"software_title": name, "script_execution_id": eid}}


class ResultId(unittest.TestCase):
    """Fleet can show an uninstall as ended a moment before its result is linked (Slack on 859, 2026-12-29)."""
    def setUp(self):
        self.p = [mock.patch.object(runner.time, "sleep"), mock.patch.object(runner, "api", self.api)]
        for p in self.p:
            p.start()
        self.acts = []

    def tearDown(self):
        for p in self.p:
            p.stop()

    def api(self, method, path, *a, **k):
        assert path.startswith("/hosts/859/activities"), path
        return 200, {"activities": self.acts}

    def test_new_id_already_there(self):
        rec = {}
        self.assertEqual(runner.uninstall_result_id(859, 7, sw("new"), "old", ASKED, rec, "u"), "new")
        self.assertEqual(rec, {})

    def test_id_shows_up_on_a_later_poll(self):
        polls = iter([sw(), sw("new")])
        with mock.patch.object(runner, "host_sw", lambda h, t: next(polls)):
            rec = {}
            self.assertEqual(runner.uninstall_result_id(859, 7, sw(), None, ASKED, rec, "u"), "new")
        self.assertEqual(rec, {})

    def test_previous_id_is_not_the_new_result(self):
        polls = iter([sw("old"), sw("new")])
        with mock.patch.object(runner, "host_sw", lambda h, t: next(polls)):
            self.assertEqual(runner.uninstall_result_id(859, 7, sw("old"), "old", ASKED, {}, "u"), "new")

    def test_falls_back_to_the_activity(self):
        self.acts = [act("other", name="Zoom"), act("287dced2"), act("old"),
                     act("earlier", at="2026-12-29T02:02:30Z")]
        with mock.patch.object(runner, "host_sw", lambda h, t: sw()):
            rec = {}
            self.assertEqual(runner.uninstall_result_id(859, 7, sw(), "old", ASKED, rec, "u", wait=0), "287dced2")
        self.assertEqual(rec, {"u_result_from": "activities"})

    def test_activity_before_the_request_or_another_type_is_ignored(self):
        self.acts = [act("installed", kind="installed_software"), act("earlier", at="2026-12-29T02:02:30Z")]
        with mock.patch.object(runner, "host_sw", lambda h, t: sw()):
            rec = {}
            self.assertIsNone(runner.uninstall_result_id(859, 7, sw(), None, ASKED, rec, "u", wait=0))
        self.assertEqual(rec, {"u_result_missing": True})


class Uninstall(unittest.TestCase):
    """End to end through uninstall(): the 3010 output reaches the record, so restarts.after_uninstall sees it."""
    def test_google_drive_3010_is_read_after_the_race(self):
        state = {"n": 0}
        def host_sw(h, t):
            state["n"] += 1
            return sw(name="Google Drive") if state["n"] < 4 else sw("gd-new", name="Google Drive")
        def api(method, path, *a, **k):
            if method == "POST":
                return 202, {}
            if path == "/scripts/results/gd-new":
                return 200, {"output": GD, "exit_code": 0}
            return 200, {"activities": []}
        with mock.patch.object(runner, "host_sw", host_sw), mock.patch.object(runner, "api", api), \
                mock.patch.object(runner, "wait_status", lambda h, t, p: (sw(name="Google Drive"), 31)), \
                mock.patch.object(runner.time, "sleep"):
            rec = {}
            runner.uninstall(863, 7, rec, "first_uninstall")
        self.assertEqual(rec["first_uninstall_exit_code"], 0)
        self.assertIn("3010", rec["first_uninstall_output_tail"])
        self.assertIn("3010", runner.restart_needed(rec))

    def test_timed_out_uninstall_doesnt_wait_for_a_result(self):
        def api(method, path, *a, **k):
            if method == "POST" and path.endswith("/uninstall"):
                return 202, {}
            raise AssertionError(f"unexpected {method} {path}")
        with mock.patch.object(runner, "host_sw", lambda h, t: sw(status="pending_uninstall")), \
                mock.patch.object(runner, "api", api), \
                mock.patch.object(runner, "wait_status", lambda h, t, p: (sw(status="pending_uninstall"), None)), \
                mock.patch.object(runner, "cancel_pending", lambda h, t: "cancelled"), \
                mock.patch.object(runner.time, "sleep", side_effect=AssertionError("waited")):
            rec = {}
            runner.uninstall(863, 7, rec, "first_uninstall")
        self.assertNotIn("first_uninstall_result_missing", rec)


if __name__ == "__main__":
    unittest.main()
