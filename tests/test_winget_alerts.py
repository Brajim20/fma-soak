"""Winget-source alerts in INBOX.md (triage_queue.winget_source_alerts): audit 1.11/1.12 findings reach the inbox.
Run: python3 -m unittest discover tests"""
import json, os, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "soak"))
import digest as D  # noqa: E402
import triage_queue as T  # noqa: E402

SUCC = {"slug": "pycharm-ce/windows", "package": "JetBrains.PyCharm.Community", "ours": "2025.2.6.1",
        "winget_latest": "2025.2.6.1", "successor": "JetBrains.PyCharm", "successor_latest": "2026.3.2", "kind": "parent package"}
LINE = {"slug": "snagit/windows", "package": "TechSmith.Snagit.2026", "ours": "26.4.0", "winget_latest": "26.4.0",
        "successor": "TechSmith.Snagit.2027", "kind": "newer release line"}
DORM = {"slug": "wechat/windows", "package": "Tencent.WeChat", "ours": "3.9.12.57", "winget_latest": "3.9.12.57",
        "latest_added": "2025-09-03", "days": 475, "macos": "wechat/darwin", "macos_version": "4.2.1.100"}


class WingetAlerts(unittest.TestCase):
    def setUp(self):
        self.saved, self.dir, self.root = list(D.TRIAGE), tempfile.mkdtemp(), tempfile.mkdtemp()
        p = mock.patch.object(T, "AUDIT_DIR", self.dir)
        p.start(); self.addCleanup(p.stop)
        D.TRIAGE[:] = []

    def tearDown(self):
        D.TRIAGE[:] = self.saved

    def audit(self, day, succ=(), dorm=()):
        json.dump({"checks": {"successor_package": list(succ), "dormant_source": list(dorm), "frozen_inputs": []}},
                  open(os.path.join(self.dir, f"audit-{day}.json"), "w"))

    def alerts(self):
        return [(f["slug"], f["check"], f["since"]) for f in T.winget_source_alerts()]

    def test_no_audit_no_alerts(self):
        self.assertEqual(T.winget_source_alerts(), [])

    def test_both_checks_listed_oldest_first(self):
        self.audit("2026-11-17", [SUCC])
        self.audit("2026-12-22", [SUCC, LINE], [DORM])
        self.assertEqual(self.alerts(), [("pycharm-ce/windows", "successor", "2026-11-17"),
                                         ("snagit/windows", "successor", "2026-12-22"),
                                         ("wechat/windows", "dormant", "2026-12-22")])

    def test_since_is_the_start_of_the_unbroken_run(self):
        self.audit("2026-11-17", [SUCC])
        self.audit("2026-11-20", [])
        self.audit("2026-12-01", [SUCC])
        self.audit("2026-12-22", [SUCC])
        self.assertEqual(self.alerts(), [("pycharm-ce/windows", "successor", "2026-12-01")])

    def test_only_the_latest_audit_decides_what_is_open(self):
        self.audit("2026-12-01", [SUCC])
        self.audit("2026-12-22", [])
        self.assertEqual(self.alerts(), [])

    def test_entry_after_since_takes_it_off(self):
        self.audit("2026-11-17", [SUCC])
        self.audit("2026-12-22", [SUCC, LINE])
        D.TRIAGE[:] = [{"app": "pycharm-ce/windows", "shape": "winget_source", "added": "2026-12-23", "verdict": "filed #1"}]
        self.assertEqual([a[0] for a in self.alerts()], ["snagit/windows"])

    def test_entry_before_since_or_other_shape_does_not(self):
        self.audit("2026-12-01", [SUCC])
        self.audit("2026-12-22", [SUCC])
        D.TRIAGE[:] = [{"app": "pycharm-ce/windows", "shape": "winget_source", "added": "2026-11-20", "verdict": "old"},
                       {"app": "pycharm-ce/windows", "shape": "install", "added": "2026-12-22", "verdict": "other finding"}]
        self.assertEqual([a[0] for a in self.alerts()], ["pycharm-ce/windows"])

    def test_inbox_section_and_summary(self):
        self.audit("2026-11-17", [SUCC])
        self.audit("2026-12-22", [SUCC, LINE], [DORM])
        self.assertEqual(T.inbox(self.root), (0, 0))
        text = open(os.path.join(self.root, "INBOX.md")).read()
        line3 = text.splitlines()[2]
        self.assertIn("3 winget sources stopped updating", line3.split(".")[1])  # what watch.sh / notify-slack.sh show
        self.assertIn("| pycharm-ce/windows | successor | JetBrains.PyCharm.Community | 2025.2.6.1 | "
                      "JetBrains.PyCharm has 2026.3.2 | 2026-11-17 |", text)
        self.assertIn("| snagit/windows | successor | TechSmith.Snagit.2026 | 26.4.0 | newer line TechSmith.Snagit.2027 | 2026-12-22 |", text)
        self.assertIn("| wechat/windows | dormant | Tencent.WeChat | 3.9.12.57 | "
                      "no new version since 2025-09-03; macOS is at 4.2.1.100 | 2026-12-22 |", text)

    def test_inbox_without_findings_is_unchanged(self):
        self.audit("2026-12-22")
        T.inbox(self.root)
        self.assertNotIn("winget", open(os.path.join(self.root, "INBOX.md")).read().lower())


if __name__ == "__main__":
    unittest.main()
