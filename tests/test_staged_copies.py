"""runner.staged_copy_script / cleanup_leftovers: a self-updating app's staged copy (Herdr.app.new.noindex) is removed
by bundle id, so the app leaves harness_installed. Run: python3 -m unittest discover tests"""
import os, sys, unittest
from unittest import mock

os.environ.setdefault("FMA_SOAK_TOKEN", "test")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soak"))
import runner  # noqa: E402
import sample  # noqa: E402

HERDR_Q = "SELECT 1 FROM apps WHERE bundle_identifier = 'dev.herdr.app';"


class StagedCopyScript(unittest.TestCase):
    def test_matches_only_the_apps_bundle_id(self):
        body = runner.staged_copy_script(HERDR_Q)
        self.assertIn('= "dev.herdr.app" ]', body)
        self.assertIn("/Applications/*.new.noindex", body)
        self.assertNotIn("/Applications/*.app\n", body)

    def test_none_without_a_plain_bundle_id_match(self):
        self.assertIsNone(runner.staged_copy_script("SELECT 1 FROM apps WHERE name LIKE 'Herdr%';"))
        self.assertIsNone(runner.staged_copy_script("SELECT 1 FROM programs WHERE name = 'Herdr';"))
        self.assertIsNone(runner.staged_copy_script(None))

    def test_refuses_shell_metacharacters(self):
        self.assertIsNone(runner.staged_copy_script("SELECT 1 FROM apps WHERE bundle_identifier = 'a\"; rm -rf /';"))

    def test_parses_removed_paths(self):
        out = "staged removed /Applications/Herdr.app.new.noindex\n"
        with mock.patch.object(runner, "run_script", return_value={"exit_code": 0, "output": out}):
            self.assertEqual(runner.remove_staged_copies(860, HERDR_Q), ["/Applications/Herdr.app.new.noindex"])


class CleanupLeftovers(unittest.TestCase):
    def run_cleanup(self, slug, present_seq, staged, sw_status=None):
        state = {"harness_titles": {}, "harness_installed": {f"{slug}@860": True}}
        presence = iter(present_seq)
        rs = mock.Mock(return_value=staged)
        with mock.patch.multiple(runner, cancel_stale_queue=mock.DEFAULT, busy_slugs=mock.Mock(return_value=set()),
                                 load_state=mock.Mock(return_value=state), save_state=mock.DEFAULT,
                                 ensure_title=mock.Mock(return_value=(7, None)),
                                 catalog_manifest=mock.Mock(return_value={"versions": [{"queries": {"exists": HERDR_Q}}]}),
                                 host_sw=mock.Mock(return_value={"status": sw_status}),
                                 present=mock.Mock(side_effect=lambda *a, **k: next(presence)),
                                 uninstall=mock.DEFAULT, api=mock.Mock(return_value=(200, {})),
                                 remove_staged_copies=rs), \
                mock.patch.object(sample, "remove_if_added", return_value="kept"):
            out = runner.cleanup_leftovers(860)
        return state, out, rs

    def test_staged_copy_removed_clears_the_leftover(self):
        state, out, rs = self.run_cleanup("herdr/darwin", [True, True, False], ["/Applications/Herdr.app.new.noindex"])
        rs.assert_called_once_with(860, HERDR_Q)
        self.assertEqual(state["harness_installed"], {})
        self.assertIn("removed staged copy /Applications/Herdr.app.new.noindex", out[0][1])

    def test_no_staged_copy_keeps_the_leftover(self):
        state, out, _ = self.run_cleanup("herdr/darwin", [True, True], [])
        self.assertIn("herdr/darwin@860", state["harness_installed"])
        self.assertIn("still on the host", out[0][1])

    def test_failed_uninstall_is_not_touched(self):
        state, _, rs = self.run_cleanup("herdr/darwin", [True, True], ["x"], sw_status="failed_uninstall")
        rs.assert_not_called()
        self.assertIn("herdr/darwin@860", state["harness_installed"])

    def test_windows_is_not_touched(self):
        _, _, rs = self.run_cleanup("herdr/windows", [True, True], ["x"])
        rs.assert_not_called()


if __name__ == "__main__":
    unittest.main()
