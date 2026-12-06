"""runner.pkg_of / title_pkg: Fleet 5 title responses carry `packages` instead of `software_package` (#58849).
Run: python3 -m unittest discover tests"""
import os, sys, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "soak"))
os.environ.setdefault("FMA_SOAK_TOKEN", "test")
import runner as R  # noqa: E402


class PkgOf(unittest.TestCase):
    def test_fleet5_packages_list(self):
        t = {"packages": [{"fleet_id": R.FID, "version": "0.85.0", "hash_sha256": "aaa"}]}
        self.assertEqual(R.pkg_of(t)["version"], "0.85.0")

    def test_picks_this_fleets_package(self):
        t = {"packages": [{"fleet_id": -1, "version": "1"}, {"fleet_id": R.FID, "version": "2"}]}
        self.assertEqual(R.pkg_of(t)["version"], "2")

    def test_fleet4_software_package(self):
        self.assertEqual(R.pkg_of({"software_package": {"version": "3"}})["version"], "3")

    def test_nothing(self):
        self.assertEqual(R.pkg_of({}), {})
        self.assertEqual(R.pkg_of(None), {})

    def test_title_pkg_reads_fleet5_response(self):
        resp = (200, {"software_title": {"packages": [{"fleet_id": R.FID, "version": "0.85.0"}]}})
        with mock.patch.object(R, "api", lambda *a, **k: resp):
            self.assertEqual(R.title_pkg(23462).get("version"), "0.85.0")


if __name__ == "__main__":
    unittest.main()
