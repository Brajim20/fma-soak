"""Tests for disk.py: the low-disk alert, its daily reminder and the recovery. Run: python3 -m unittest discover tests"""
import datetime, json, os, sys, tempfile, unittest
from unittest import mock

os.environ.setdefault("FMA_SOAK_TOKEN", "test")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soak"))
import runner  # noqa: E402
import disk  # noqa: E402

T0 = datetime.datetime(2026, 12, 15, 4, 30, tzinfo=datetime.timezone.utc)


def host(free):
    return lambda m, p, *a, **k: (200, {"host": {"gigs_disk_space_available": free, "hostname": "fma-win11-03",
                                                 "seen_time": "2026-12-15T04:30:00Z"}})


class DiskAlert(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp()
        for p in (mock.patch.dict(runner.CFG, {"disk": {"min_gb": 5, "hysteresis_gb": 2, "remind_hours": 24},
                                              "hosts": {"windows": [862]}}),
                  mock.patch.object(runner, "WS", self.ws),
                  mock.patch.object(disk, "PATH", os.path.join(self.ws, "results", "state", "disk.json"))):
            p.start()
            self.addCleanup(p.stop)

    def record(self, day, name, outcome):
        d = os.path.join(self.ws, "results", "soak", day)
        os.makedirs(d, exist_ok=True)
        json.dump({"outcome": outcome}, open(os.path.join(d, name), "w"))

    def run_check(self, free, now):
        with mock.patch.object(runner, "api", host(free)), mock.patch("builtins.print") as out:
            ok = disk.check(now=now)
        return ok, [c.args[0] for c in out.call_args_list if c.args and c.args[0].startswith("::error::")]

    def test_first_low_alerts_once(self):
        ok, errs = self.run_check(4, T0)
        self.assertFalse(ok)
        self.assertIn("4 GB free, below 5 GB", errs[0])
        ok, errs = self.run_check(4, T0 + datetime.timedelta(hours=1))
        self.assertTrue(ok)
        self.assertEqual(errs, [])

    def test_reminds_after_remind_hours_with_skip_count(self):
        self.run_check(4, T0)
        skip = "skipped: host low on disk (4 GB free of 129, below disk.min_gb 5)"
        self.record("2026-12-15", "a_windows-862-050000.json", skip)
        self.record("2026-12-16", "b_windows-862-010000.json", skip)
        self.record("2026-12-16", "c_windows-862-020000.json", "findings")
        self.record("2026-12-16", "d_windows-861-020000.json", skip)  # another host
        self.record("2026-12-14", "e_windows-862-020000.json", skip)  # before it went low
        ok, errs = self.run_check(3, T0 + datetime.timedelta(hours=23))
        self.assertTrue(ok)
        ok, errs = self.run_check(3, T0 + datetime.timedelta(hours=25))
        self.assertFalse(ok)
        self.assertIn("still below 5 GB after 25 h", errs[0])
        self.assertIn("2 soak cycles skipped", errs[0])
        # the next reminder is a day after this one, not after the first alert
        ok, _ = self.run_check(3, T0 + datetime.timedelta(hours=30))
        self.assertTrue(ok)
        ok, _ = self.run_check(3, T0 + datetime.timedelta(hours=49))
        self.assertFalse(ok)

    def test_no_reminder_in_hysteresis_band(self):
        self.run_check(4, T0)
        ok, _ = self.run_check(6, T0 + datetime.timedelta(hours=30))  # above min_gb, below min_gb + hysteresis
        self.assertTrue(ok)

    def test_recovery_clears(self):
        self.run_check(4, T0)
        with mock.patch.object(runner, "api", host(58)), mock.patch("builtins.print") as out:
            self.assertTrue(disk.check(now=T0 + datetime.timedelta(days=4)))
        self.assertTrue(any("disk OK again, 58 GB free (was 4 GB)" in str(c.args[0]) for c in out.call_args_list))
        self.assertEqual(json.load(open(disk.PATH)), {})

    def test_state_from_before_reminders_uses_since(self):
        os.makedirs(os.path.dirname(disk.PATH), exist_ok=True)
        json.dump({"862": {"since": "2026-12-15T04:30:00Z", "free_gb": 4}}, open(disk.PATH, "w"))
        ok, errs = self.run_check(2, T0 + datetime.timedelta(hours=25))
        self.assertFalse(ok)
        self.assertIn("after 25 h", errs[0])


if __name__ == "__main__":
    unittest.main()
