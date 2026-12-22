"""L1 verdicts against KNOWN_OPEN, by build version, and the cron log parsing. Run: python3 -m unittest discover tests"""
import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pipeline"))
import suite  # noqa: E402

KNOWN = {"t_open": "#1", "t_fixed": ("#2", "5.1.0")}


class Verdicts(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(suite.KNOWN_OPEN, KNOWN, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def test_untracked_test(self):
        self.assertEqual(suite.verdict("t_other", True, "4.96.1"), "PASS")
        self.assertEqual(suite.verdict("t_other", False, "4.96.1"), "FAIL")

    def test_open_bug_without_fix_release_applies_everywhere(self):
        for v in ("4.96.1", "5.1.0-rc.2612151645", "main"):
            self.assertEqual(suite.verdict("t_open", False, v), "KNOWN #1")
            self.assertEqual(suite.verdict("t_open", True, v), "PASS (was failing for #1: retest it)")

    def test_older_release_still_known(self):
        self.assertEqual(suite.verdict("t_fixed", False, "4.96.1"), "KNOWN #2")
        self.assertEqual(suite.verdict("t_fixed", False, "5.0.9"), "KNOWN #2")
        self.assertEqual(suite.verdict("t_fixed", True, "4.96.1"), "PASS (was failing for #2: retest it)")

    def test_fix_release_its_rcs_later_and_main(self):
        for v in ("5.1.0", "5.1.0-rc.2612151645", "5.1.1", "5.2.0", "6.0.0", "main"):
            self.assertEqual(suite.verdict("t_fixed", True, v), "PASS", v)
            self.assertEqual(suite.verdict("t_fixed", False, v), "FAIL", v)

    def test_release_of(self):
        self.assertEqual(suite.release_of("5.1.0-rc.2612151645"), (5, 1, 0))
        self.assertEqual(suite.release_of("4.96.1"), (4, 96, 1))
        self.assertIsNone(suite.release_of("main"))
        self.assertIsNone(suite.release_of(""))


class CronErrors(unittest.TestCase):
    def test_fleet_id_and_pre_fleet5_team_id(self):
        log = "\n".join([
            'level=ERROR msg="downloading new fleet-maintained app version" title_id=24 fleet_id=27 slug=qa-au-sha/darwin err="mismatch"',
            'level=ERROR msg="downloading new fleet-maintained app version" title_id=24 team_id=28 slug=qa-au-sha/darwin err="mismatch"',
            'level=ERROR msg="x" slug=qa-au-sha/darwin err="no fleet"',
            'level=ERROR msg="x" fleet_id=29 slug=other/darwin err="other app"'])
        self.assertEqual(sorted(suite.cron_errors(log, "qa-au-sha/darwin")), [0, 27, 28])


if __name__ == "__main__":
    unittest.main()
