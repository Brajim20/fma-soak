"""prcheck.py: GitHub's 5xx and timeouts are retried, and a PR that still can't be read is skipped for the run instead
of failing the plan for every PR (2026-12-02 00:15: one 503 on one manifest stopped all 14). Run: python3 -m unittest
discover -s tests"""
import io, json, os, subprocess, sys, tempfile, unittest, urllib.error
from unittest import mock

os.environ.setdefault("FMA_SOAK_TOKEN", "test")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soak"))
import prcheck as P  # noqa: E402


def http(code, reason="x"):
    return urllib.error.HTTPError("https://raw.githubusercontent.com/x", code, reason, {}, io.BytesIO(b""))


def body(obj):
    r = mock.MagicMock()
    r.__enter__.return_value.read.return_value = json.dumps(obj).encode()
    return r


class Retry(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(P, "RETRY_WAIT", 0); p.start(); self.addCleanup(p.stop)

    def test_fetch_retries_a_503_then_reads(self):
        with mock.patch.object(P.urllib.request, "urlopen",
                               side_effect=[http(503, "between bytes timeout"), body({"versions": []})]) as u:
            self.assertEqual(P.fetch("s" * 40, "ee/maintained-apps/outputs/foo/darwin.json"), {"versions": []})
        self.assertEqual(u.call_count, 2)

    def test_fetch_retries_a_timeout(self):
        with mock.patch.object(P.urllib.request, "urlopen", side_effect=[TimeoutError("read"), body({"a": 1})]):
            self.assertEqual(P.fetch("s" * 40, "p.json"), {"a": 1})

    def test_fetch_404_is_none_without_retry(self):
        with mock.patch.object(P.urllib.request, "urlopen", side_effect=[http(404)]) as u:
            self.assertIsNone(P.fetch("s" * 40, "p.json"))
        self.assertEqual(u.call_count, 1)

    def test_fetch_gives_up_after_the_tries(self):
        with mock.patch.object(P.urllib.request, "urlopen", side_effect=[http(503)] * P.TRIES) as u:
            with self.assertRaises(P.GitHubError) as c:
                P.fetch("s" * 40, "p.json")
        self.assertEqual(u.call_count, P.TRIES)
        self.assertIn("HTTP 503", str(c.exception))

    def test_fetch_403_is_not_retried(self):
        with mock.patch.object(P.urllib.request, "urlopen", side_effect=[http(403)]) as u:
            self.assertRaises(P.GitHubError, P.fetch, "s" * 40, "p.json")
        self.assertEqual(u.call_count, 1)

    def run_gh(self, results):
        done = [subprocess.CompletedProcess([], rc, out, err) for rc, out, err in results]
        with mock.patch.object(P.subprocess, "run", side_effect=done) as r:
            try:
                return P.gh("repos/x"), r.call_count
            except P.GitHubError as e:
                return e, r.call_count

    def test_gh_retries_a_502(self):
        got, n = self.run_gh([(1, "", "gh: Server Error (HTTP 502)"), (0, '{"ok": true}', "")])
        self.assertEqual((got, n), ({"ok": True}, 2))

    def test_gh_404_raises_at_once(self):
        got, n = self.run_gh([(1, "", "gh: Not Found (HTTP 404)")])
        self.assertIsInstance(got, P.GitHubError)
        self.assertEqual(n, 1)

    def test_gh_timeout_is_retried(self):
        with mock.patch.object(P.subprocess, "run", side_effect=[subprocess.TimeoutExpired("gh", 120),
                                                                 subprocess.CompletedProcess([], 0, "[]", "")]):
            self.assertEqual(P.gh("repos/x"), [])


class SkipOnePR(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for name, val in (("DRAFTS", os.path.join(self.tmp, "prs")), ("STATE", os.path.join(self.tmp, "prs.json"))):
            p = mock.patch.object(P, name, val); p.start(); self.addCleanup(p.stop)
        p = mock.patch.object(P.R, "build", return_value="5.0.0 (abc)"); p.start(); self.addCleanup(p.stop)

    def test_unreadable_pr_is_skipped_and_kept_for_next_run(self):
        prs = [{"number": n, "title": f"t{n}", "url": "u", "author": "a", "association": "MEMBER", "draft": False,
                "head": f"{n}" * 40, "base": "b" * 40, "files": []} for n in (1, 2, 3)]
        json.dump({"2": {"head": "old", "verdict": "pass"}}, open(P.STATE, "w"))

        def check(pr, *a, **k):
            if pr["number"] == 2:
                raise P.GitHubError("https://raw.githubusercontent.com/...: HTTP 503: between bytes timeout")
            return []
        with mock.patch.object(P, "open_prs", return_value=prs), mock.patch.object(P, "check_pr", side_effect=check):
            P.run()
        st = json.load(open(P.STATE))
        self.assertEqual(sorted(st), ["1", "2", "3"])
        self.assertEqual(st["2"], {"head": "old", "verdict": "pass"})   # untouched: checked again next run
        self.assertEqual(st["1"]["head"], "1" * 40)
        self.assertTrue(os.path.exists(os.path.join(P.DRAFTS, "3.md")))
        self.assertFalse(os.path.exists(os.path.join(P.DRAFTS, "2.md")))


if __name__ == "__main__":
    unittest.main()
