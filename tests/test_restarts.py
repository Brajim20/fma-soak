import datetime, os, sys, tempfile, unittest
from unittest import mock
os.environ.setdefault("FMA_SOAK_TOKEN", "test")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soak"))
import runner, restarts

utc = lambda t: datetime.datetime.fromisoformat(t)
NOV21 = utc("2026-11-21T03:00:00+00:00")

GD = ("Installing software... Failed Install exit code: 1610 (a previous Google Drive install or uninstall is "
      "waiting on a restart; restart the host, then install again)")


class Detect(unittest.TestCase):
    def test_google_drive_1610(self):
        self.assertIn("1610", runner.restart_needed({"first_install_output_tail": GD}))

    def test_3010(self):
        self.assertIn("3010", runner.restart_needed({"second_uninstall_output_tail": "Uninstall exit code: 3010"}))

    def test_preexisting_and_other_codes_ignored(self):
        self.assertIsNone(runner.restart_needed({"preexisting_uninstall_output_tail": GD,
                                                 "first_install_output_tail": "exit code: 13010 / exit code: 1603"}))


class Handle(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.p = mock.patch.object(runner, "WS", self.tmp)
        self.p.start()
        self.cfg = mock.patch.dict(runner.CFG, {"restart": {"hosts": [863], "max_per_day": 2, "wait_minutes": 1}})
        self.cfg.start()

    def tearDown(self):
        self.p.stop(); self.cfg.stop()

    def test_unlisted_host_blocks(self):
        self.assertFalse(restarts.handle(861, "google-drive/windows", "windows"))
        self.assertIn("google-drive/windows", restarts.load(861)["blocked"])

    def test_daily_limit_blocks(self):
        today = restarts.now_utc().isoformat(timespec="seconds")
        restarts.save(863, {"history": [today, today], "blocked": {}})
        self.assertFalse(restarts.handle(863, "google-drive/windows", "windows"))
        self.assertIn("google-drive/windows", restarts.load(863)["blocked"])

    def test_restart_then_settled(self):
        import stuck
        ups = iter([86400, 300, 300])
        with mock.patch.object(restarts, "uptime", lambda h: next(ups)), mock.patch.object(stuck, "restart", lambda h: "sent"), \
                mock.patch.object(runner, "queue_idle", lambda h: True), mock.patch.object(restarts.time, "sleep"), \
                mock.patch.object(runner, "wait_online", lambda h: True):
            self.assertTrue(restarts.handle(863, "google-drive/windows", "windows"))
        s = restarts.load(863)
        self.assertEqual(len(s["history"]), 1)
        self.assertEqual(s["blocked"], {})

    def test_block_lifts_after_a_later_restart(self):
        restarts.save(863, {"history": [], "blocked": {"google-drive/windows": "2026-11-21T01:00:00+00:00"}})
        with mock.patch.object(runner, "api", lambda *a, **k: (200, {"host": {"last_restarted_at": "2026-11-20T00:00:00Z"}})):
            self.assertEqual(restarts.blocked(863, now=NOV21), {"google-drive/windows"})
        with mock.patch.object(runner, "api", lambda *a, **k: (200, {"host": {"last_restarted_at": "2026-11-21T02:00:00Z"}})):
            self.assertEqual(restarts.blocked(863, now=NOV21), set())

    def test_block_ends_after_block_hours_without_a_restart(self):
        restarts.save(863, {"history": [], "blocked": {"google-drive/windows": "2026-12-05T14:28:58+00:00"}})
        stale = lambda *a, **k: (200, {"host": {"last_restarted_at": "2026-12-05T14:13:25Z"}})
        with mock.patch.object(runner, "api", stale):
            self.assertEqual(restarts.blocked(863, now=utc("2026-12-06T10:00:00+00:00")), {"google-drive/windows"})
            self.assertEqual(restarts.blocked(863, now=utc("2026-12-06T14:30:00+00:00")), set())
        self.assertEqual(restarts.load(863)["blocked"], {})


GD_UNINSTALL = ("Uninstall exit code: 3010\nUninstall succeeded. Restart the host before installing Google Drive again.\n")


class AfterUninstall(unittest.TestCase):
    """Google Drive: restart right after an uninstall that leaves a restart pending, inside the cycle."""
    def test_pending_restarts_and_is_not_needed_after(self):
        calls = []
        rec = {"first_uninstall_output_tail": GD_UNINSTALL}
        self.assertTrue(restarts.after_uninstall(863, "windows", rec, "first_uninstall",
                                                 restart=lambda h, why: calls.append(h) or "restarted"))
        self.assertEqual(calls, [863])
        self.assertEqual(rec["restarted_after"], ["first_uninstall"])
        self.assertIsNone(runner.restart_needed(rec))

    def test_restart_records_when_it_was_requested(self):
        rec = {"first_uninstall_output_tail": GD_UNINSTALL}
        restarts.after_uninstall(863, "windows", rec, "first_uninstall", restart=lambda h, why: "restarted")
        r = rec["restarts_in_cycle"][0]
        self.assertLessEqual(r["requested"], r["at"])

    def test_clean_uninstall_no_restart(self):
        rec = {"first_uninstall_output_tail": "Uninstall exit code: 0\n"}
        self.assertFalse(restarts.after_uninstall(863, "windows", rec, "first_uninstall",
                                                  restart=lambda h, why: self.fail("restarted")))
        self.assertNotIn("restarts_in_cycle", rec)

    def test_macos_never(self):
        rec = {"first_uninstall_output_tail": GD_UNINSTALL}
        self.assertFalse(restarts.after_uninstall(90005, "darwin", rec, "first_uninstall",
                                                  restart=lambda h, why: self.fail("restarted")))

    def test_not_restarted_stays_needed(self):
        rec = {"first_uninstall_output_tail": GD_UNINSTALL}
        self.assertFalse(restarts.after_uninstall(862, "windows", rec, "first_uninstall",
                                                  restart=lambda h, why: "host not in restart.hosts"))
        self.assertEqual(rec["restarts_in_cycle"][0]["result"], "host not in restart.hosts")
        self.assertIn("3010", runner.restart_needed(rec))

    def test_only_restarted_outputs_ignored(self):
        rec = {"first_uninstall_output_tail": GD_UNINSTALL, "second_uninstall_output_tail": GD_UNINSTALL,
               "restarted_after": ["first_uninstall"]}
        self.assertTrue(runner.restart_needed(rec).startswith("second_uninstall"))


class OwnRestart(unittest.TestCase):
    """A restart the cycle made itself (after Google Drive's uninstall) isn't the host dropping out."""
    def setUp(self):
        runner.HOST_OFFLINE_SEEN.clear()

    def rec(self, end_restarted, restarts_in_cycle):
        snap = lambda r: {"status": "online", "seen": "2026-12-14T13:19:57Z", "restarted": r,
                          "software_updated": "2026-12-14T13:19:29Z"}
        return {"host_at_start": {**snap("2026-12-11T21:54:37Z"), "software_updated": "2026-12-14T12:55:14Z"},
                "host_at_end": snap(end_restarted), "restarts_in_cycle": restarts_in_cycle}

    def test_863_2026_12_14_own_restart_is_not_a_disruption(self):
        own = [{"after": "first_uninstall", "result": "restarted", "requested": "2026-12-14T12:58:30+00:00",
                "at": "2026-12-14T13:14:12+00:00"}]
        self.assertEqual(runner.disruption(self.rec("2026-12-14T13:04:13.46923Z", own)), [])

    def test_older_record_without_requested_uses_the_window_before_at(self):
        own = [{"after": "first_uninstall", "result": "restarted", "at": "2026-12-14T13:14:12+00:00"}]
        self.assertEqual(runner.disruption(self.rec("2026-12-14T13:04:13Z", own)), [])

    def test_restart_outside_the_own_window_still_counts(self):
        own = [{"after": "first_uninstall", "result": "restarted", "requested": "2026-12-14T12:58:30+00:00",
                "at": "2026-12-14T13:14:12+00:00"}]
        self.assertEqual(runner.disruption(self.rec("2026-12-14T13:40:00Z", own)), ["restarted at 2026-12-14T13:40:00Z"])

    def test_restart_that_failed_is_not_own(self):
        own = [{"after": "first_uninstall", "result": "no restart seen within 25 min (uptime 9000)",
                "requested": "2026-12-14T12:58:30+00:00", "at": "2026-12-14T13:24:00+00:00"}]
        self.assertEqual(runner.disruption(self.rec("2026-12-14T13:04:13Z", own)), ["restarted at 2026-12-14T13:04:13Z"])

    def test_no_in_cycle_restart_still_counts(self):
        self.assertEqual(runner.disruption(self.rec("2026-12-14T13:04:13Z", None)), ["restarted at 2026-12-14T13:04:13Z"])


class Unblock(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.p = mock.patch.object(runner, "WS", self.tmp)
        self.p.start()
        self.cfg = mock.patch.dict(runner.CFG, {"restart": {"hosts": [863], "max_per_day": 4,
                                                            "unblock": {"google-drive/windows": "2026-11-29T12:00:00+00:00"}}})
        self.cfg.start()

    def tearDown(self):
        self.p.stop(); self.cfg.stop()

    def test_old_block_ends_new_block_and_others_stay(self):
        restarts.save(863, {"history": [], "blocked": {"google-drive/windows": "2026-11-25T12:39:57+00:00",
                                                       "visual-studio-2022-community/windows": "2026-11-24T14:42:08+00:00"}})
        with mock.patch.object(runner, "api", lambda *a, **k: (200, {"host": {"last_restarted_at": "2026-11-20T00:00:00Z"}})):
            self.assertEqual(restarts.blocked(863, now=utc("2026-11-25T13:00:00+00:00")), {"visual-studio-2022-community/windows"})
            restarts.save(863, {"history": [], "blocked": {"google-drive/windows": "2026-11-30T01:00:00+00:00"}})
            self.assertEqual(restarts.blocked(863, now=utc("2026-11-30T02:00:00+00:00")), {"google-drive/windows"})


if __name__ == "__main__":
    unittest.main()
