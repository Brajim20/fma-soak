"""held.py: leftovers covered by triage.json are listed as triaged, not alerted. Run: python3 -m unittest discover tests"""
import datetime, io, json, os, sys, tempfile, unittest
from contextlib import redirect_stdout
from unittest import mock

os.environ.setdefault("FMA_SOAK_TOKEN", "test")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soak"))
import digest  # noqa: E402
import held  # noqa: E402

NOW = datetime.datetime.now()
TODAY = NOW.date().isoformat()


class Held(unittest.TestCase):
    def run_check(self, triage, installed=("herdr/darwin@860",), quarantine=None, age_days=10, closed=None):
        d = tempfile.mkdtemp()
        json.dump({"harness_installed": {k: True for k in installed}}, open(os.path.join(d, "state-860.json"), "w"))
        if quarantine:
            json.dump(quarantine, open(os.path.join(d, "quarantine.json"), "w"))
        since = (NOW - datetime.timedelta(days=age_days)).isoformat(timespec="seconds")
        seen = {f"leftover {k}": since for k in installed}
        seen.update({f"quarantine {k}": since for k in (quarantine or {})})
        json.dump({"first_seen": seen}, open(os.path.join(d, "held.json"), "w"))
        out = io.StringIO()
        with mock.patch.object(held, "STATE", d), mock.patch.object(held, "PATH", os.path.join(d, "held.json")), \
                mock.patch.object(digest, "TRIAGE", triage), mock.patch.object(digest, "CLOSED", closed or {}), \
                redirect_stdout(out):
            ok = held.check(now_flag=True)
        return ok, out.getvalue()

    def test_untriaged_leftover_alerts(self):
        ok, out = self.run_check([])
        self.assertFalse(ok)
        self.assertIn("::error::leftover herdr/darwin@860", out)

    def test_broad_app_verdict_hides_it(self):
        ok, out = self.run_check([{"app": "herdr/darwin", "verdict": "not a bug: staged update", "added": TODAY}])
        self.assertTrue(ok)
        self.assertNotIn("::error::", out)
        self.assertIn("triaged leftover herdr/darwin@860", out)
        self.assertIn("1 held, 0 for 3+ days, 1 more triaged", out)

    def test_expired_broad_verdict_alerts_again(self):
        old = (NOW.date() - datetime.timedelta(days=digest.EXPIRE_DAYS + 1)).isoformat()
        ok, out = self.run_check([{"app": "herdr/darwin", "verdict": "not a bug", "added": old}])
        self.assertFalse(ok)
        self.assertIn("::error::leftover herdr/darwin@860", out)

    def test_host_scoped_and_held_shape(self):
        ok, _ = self.run_check([{"app": "herdr/darwin@860", "shape": "held", "verdict": "known", "added": TODAY}])
        self.assertTrue(ok)
        ok, _ = self.run_check([{"app": "herdr/darwin@865", "shape": "held", "verdict": "known", "added": TODAY}])
        self.assertFalse(ok)

    def test_s3_still_on_host_verdict_counts(self):
        ok, _ = self.run_check([{"app": "herdr/darwin", "shape": "S3", "msg_contains": "app still on host",
                                 "verdict": "known", "added": TODAY}])
        self.assertTrue(ok)

    def test_other_shapes_do_not_count(self):
        ok, _ = self.run_check([{"app": "herdr/darwin", "shape": "S1", "verdict": "known", "added": TODAY}])
        self.assertFalse(ok)

    def test_filed_bug_stops_hiding_once_closed(self):
        t = [{"app": "herdr/darwin", "verdict": "filed #61000", "added": TODAY}]
        self.assertTrue(self.run_check(t)[0])
        closed = {61000: {"closedAt": (NOW - datetime.timedelta(days=1)).astimezone().isoformat(),
                          "stateReason": "COMPLETED"}}
        self.assertFalse(self.run_check(t, closed=closed)[0])

    def test_quarantine_is_always_alerted(self):
        q = {"herdr/darwin@860": "hung the queue from 2026-12-01T00:00:00; manual"}
        ok, out = self.run_check([{"app": "herdr/darwin", "verdict": "not a bug", "added": TODAY}], installed=(),
                                 quarantine=q)
        self.assertFalse(ok)
        self.assertIn("::error::quarantine herdr/darwin@860", out)

    def test_mixed_alerts_only_the_untriaged(self):
        ok, out = self.run_check([{"app": "herdr/darwin", "verdict": "not a bug", "added": TODAY}],
                                 installed=("herdr/darwin@860", "notion/windows@860"))
        self.assertFalse(ok)
        self.assertIn("::error::leftover notion/windows@860", out)
        self.assertNotIn("::error::leftover herdr", out)


if __name__ == "__main__":
    unittest.main()
