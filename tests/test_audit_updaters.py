"""audit.check_updater_exclusions (1.14): apps a vendor updater serves must exclude its cache in the patched query.
Run: python3 -m unittest discover tests"""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "audit"))
import audit  # noqa: E402

EDGE_CACHE = "/Library/Application Support/Microsoft/EdgeUpdater/"


def manifest(patched, script="", bundle="com.example.app"):
    return {"versions": [{"version": "2.0", "install_script_ref": "i", "uninstall_script_ref": "u",
                          "queries": {"exists": f"SELECT 1 FROM apps WHERE bundle_identifier = '{bundle}';",
                                      "patched": patched}}],
            "refs": {"i": "installer -pkg x.pkg -target /", "u": script}}


def patched(bundle, extra=""):
    return (f"SELECT 1 WHERE NOT EXISTS (SELECT 1 FROM apps WHERE bundle_identifier = '{bundle}'{extra} "
            f"AND version_compare(bundle_short_version, '2.0') < 0);")


class UpdaterExclusions(unittest.TestCase):
    def test_copilot_shape_is_flagged(self):  # #61840 as shipped in the catalog
        m = manifest(patched("com.microsoft.m365copilot"),
                     "remove_launchctl_service 'com.microsoft.EdgeUpdater.wake.system'")
        out = audit.check_updater_exclusions({"microsoft-365-copilot/darwin": m})
        self.assertEqual([(x["slug"], x["updater"]) for x in out],
                         [("microsoft-365-copilot/darwin", "Microsoft EdgeUpdater")])

    def test_edge_fix_is_clean(self):  # #52652
        m = manifest(patched("com.microsoft.edgemac", f" AND path NOT LIKE '%{EDGE_CACHE}%'"),
                     "trash \"$LOGGED_IN_USER\" '~/Library/Application Support/Microsoft/EdgeUpdater'")
        self.assertEqual(audit.check_updater_exclusions({"microsoft-edge/darwin": m}), [])

    def test_shorter_exclusion_counts(self):
        m = manifest(patched("com.microsoft.edgemac", " AND path NOT LIKE '%EdgeUpdater%'"), "EdgeUpdater")
        self.assertEqual(audit.check_updater_exclusions({"x/darwin": m}), [])

    def test_narrower_exclusion_counts(self):
        m = manifest(patched("com.microsoft.m365copilot",
                             f" AND path NOT LIKE '%{EDGE_CACHE}apps/mscopilot-stable/%'"), "EdgeUpdater")
        self.assertEqual(audit.check_updater_exclusions({"x/darwin": m}), [])

    def test_unrelated_exclusion_does_not_count(self):  # Syncovery's nested-app exclusion
        m = manifest(patched("com.microsoft.m365copilot", " AND path NOT LIKE '%.app/Contents/%'"), "EdgeUpdater")
        self.assertEqual(len(audit.check_updater_exclusions({"x/darwin": m})), 1)

    def test_escaped_like_literal(self):  # webex writes Webexteams\_upgrades\_
        m = manifest(patched("Cisco-Systems.Spark",
                             " AND path NOT LIKE '%/Library/Application Support/Cisco Spark/Webexteams\\_upgrades\\_%'"),
                     'rm -rf "$home/Library/Application Support/Cisco Spark/Webexteams_upgrades_"*')
        self.assertEqual(audit.check_updater_exclusions({"webex/darwin": m}), [])

    def test_no_marker_is_skipped(self):
        self.assertEqual(audit.check_updater_exclusions({"x/darwin": manifest(patched("com.example.app"))}), [])

    def test_patched_query_without_apps_is_skipped(self):  # nothing for a stale bundle to break
        m = manifest("SELECT 1 FROM package_receipts WHERE package_id = 'com.x' AND version >= '2.0';", "EdgeUpdater")
        self.assertEqual(audit.check_updater_exclusions({"x/darwin": m}), [])

    def test_windows_is_skipped(self):
        m = manifest(patched("com.microsoft.m365copilot"), "EdgeUpdater")
        self.assertEqual(audit.check_updater_exclusions({"x/windows": m}), [])


if __name__ == "__main__":
    unittest.main()
