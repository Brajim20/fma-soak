"""Frozen-input alerts in INBOX.md (triage_queue.frozen_alerts) and the shallow-clone date fix in audit.check_frozen.
Run: python3 -m unittest discover tests"""
import datetime, json, os, subprocess, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "soak"))
sys.path.insert(0, os.path.join(ROOT, "audit"))
import digest as D  # noqa: E402
import triage_queue as T  # noqa: E402


def audit(dirname, frozen, day="2026-12-04"):
    json.dump({"checks": {"frozen_inputs": frozen}}, open(os.path.join(dirname, f"audit-{day}.json"), "w"))


F = lambda slug, since=None, days=None, before=None, mn=None: {
    "slug": slug, "kind": "frozen_input", "frozen_since": since, "days_frozen": days, "frozen_before": before,
    "days_frozen_min": mn, "commit": "abc12345 Freeze it (#1)" if since else None, "version": None}


class FrozenAlerts(unittest.TestCase):
    def setUp(self):
        self.saved, self.dir = list(D.TRIAGE), tempfile.mkdtemp()
        self.root = tempfile.mkdtemp()
        p = mock.patch.object(T, "AUDIT_DIR", self.dir)
        p.start(); self.addCleanup(p.stop)
        D.TRIAGE[:] = []

    def tearDown(self):
        D.TRIAGE[:] = self.saved

    def slugs(self):
        return [f["slug"] for f in T.frozen_alerts()]

    def test_audit_older_than_the_version_fields_lists_nothing(self):
        old = [{k: v for k, v in F("claude/windows", "2026-10-30", 35).items() if k != "version"}]
        audit(self.dir, old)
        self.assertEqual(self.slugs(), [])
        self.assertIn("predates", T.frozen_audit_note())

    def test_current_audit_has_no_note(self):
        audit(self.dir, [F("claude/windows", "2026-10-30", 35)])
        self.assertIsNone(T.frozen_audit_note())
        self.assertEqual(self.slugs(), ["claude/windows"])

    def test_only_freezes_a_week_or_older(self):
        audit(self.dir, [F("claude/windows", "2026-10-30", 35), F("new/darwin", "2026-12-01", 3), F("wk/darwin", "2026-11-27", 7)])
        self.assertEqual(self.slugs(), ["claude/windows", "wk/darwin"])

    def test_lower_bound_from_a_shallow_clone_counts(self):
        audit(self.dir, [F("evernote/darwin", before="2026-11-24", mn=10)])
        self.assertEqual(self.slugs(), ["evernote/darwin"])

    def test_latest_audit_wins(self):
        audit(self.dir, [F("old/darwin", "2026-10-01", 60)], day="2026-12-03")
        audit(self.dir, [F("claude/windows", "2026-10-30", 35)], day="2026-12-04")
        self.assertEqual(self.slugs(), ["claude/windows"])

    def test_entry_after_the_freeze_takes_it_off(self):
        audit(self.dir, [F("claude/windows", "2026-10-30", 35), F("evernote/darwin", before="2026-11-24", mn=10)])
        D.TRIAGE[:] = [{"app": "claude/windows", "shape": "frozen_input", "verdict": "ok: waiting on winget PR", "added": "2026-11-01"},
                       {"app": "evernote/darwin", "shape": "frozen_input", "verdict": "ok", "added": "2026-12-04"}]
        self.assertEqual(self.slugs(), [])

    def test_entry_older_than_a_new_freeze_does_not(self):
        audit(self.dir, [F("claude/windows", "2026-11-20", 14)])
        D.TRIAGE[:] = [{"app": "claude/windows", "shape": "frozen_input", "verdict": "ok", "added": "2026-11-01"}]
        self.assertEqual(self.slugs(), ["claude/windows"])

    def test_other_shapes_do_not_cover_it(self):
        audit(self.dir, [F("claude/windows", "2026-10-30", 35)])
        D.TRIAGE[:] = [{"app": "claude/windows", "shape": "install", "verdict": "x", "added": "2026-12-04"}]
        self.assertEqual(self.slugs(), ["claude/windows"])

    def test_version_bumped_by_hand_is_not_an_alert(self):
        # Evernote: frozen since 2026-02, version bumped from the vendor's release notes on 12-01
        audit(self.dir, [dict(F("evernote/darwin", "2026-02-01", 306), version="11.45.7", version_since="2026-12-01",
                              days_version_unchanged=3),
                         dict(F("claude/windows", "2026-10-30", 31), version="4.4212.0", version_since="2026-10-30",
                              days_version_unchanged=31)])
        self.assertEqual(self.slugs(), ["claude/windows"])

    def test_version_unchanged_lower_bound_counts(self):
        audit(self.dir, [dict(F("x/darwin", before="2026-11-24", mn=10), version="1.0", version_before="2026-11-24",
                              days_version_unchanged_min=10)])
        self.assertEqual(self.slugs(), ["x/darwin"])  # no change in the whole 10-day clone counts, though 10 < 14

    def test_version_column(self):
        audit(self.dir, [dict(F("claude/windows", "2026-10-30", 35), version="4.4212.0", version_since="2026-10-30",
                              days_version_unchanged=35)])
        T.inbox(self.root)
        self.assertIn("| claude/windows | since 2026-10-30 (35 d) | 4.4212.0, since 2026-10-30 | abc12345 Freeze it (#1) |",
                      open(os.path.join(self.root, "INBOX.md")).read())

    def test_level_with_upstream_is_not_an_alert(self):
        # Whispering: frozen since 07-30, 7.11.0 is still Homebrew's (and the vendor's) latest
        audit(self.dir, [dict(F("whispering/darwin", "2026-07-30", 127), version="7.11.0", version_since="2026-06-09",
                              days_version_unchanged=178, upstream_source="brew", upstream="7.11.0", level_with_upstream=True),
                         dict(F("powershell/windows", "2026-11-11", 23), version="7.6.10.0", version_since="2026-11-11",
                              days_version_unchanged=23, upstream_source="winget", upstream="7.7.0.0", level_with_upstream=False)])
        self.assertEqual(self.slugs(), ["powershell/windows"])
        T.inbox(self.root)
        self.assertIn("7.6.10.0, since 2026-11-11; winget has 7.7.0.0", open(os.path.join(self.root, "INBOX.md")).read())

    def test_failed_upstream_lookup_keeps_the_alert(self):
        audit(self.dir, [dict(F("x/darwin", "2026-10-01", 60), version="1.0", version_since="2026-10-01",
                              days_version_unchanged=60, upstream_source="brew", upstream="ERR HTTPError", level_with_upstream=None)])
        self.assertEqual(self.slugs(), ["x/darwin"])
        T.inbox(self.root)
        self.assertIn("1.0, since 2026-10-01; brew lookup failed", open(os.path.join(self.root, "INBOX.md")).read())

    def test_no_audit_no_alerts(self):
        self.assertEqual(T.frozen_alerts(), [])

    def test_inbox_section_and_summary(self):
        audit(self.dir, [F("claude/windows", "2026-10-30", 35), F("evernote/darwin", before="2026-11-24", mn=10)])
        self.assertEqual(T.inbox(self.root), (0, 0))
        text = open(os.path.join(self.root, "INBOX.md")).read()
        line3 = text.splitlines()[2]
        self.assertIn("2 frozen inputs to look at", line3.split(".")[1])  # what watch.sh / notify-slack.sh show
        self.assertIn("| claude/windows | since 2026-10-30 (35 d) | — | abc12345 Freeze it (#1) |", text)
        self.assertIn("| evernote/darwin | before 2026-11-24 (≥ 10 d) | — | — |", text)

    def test_inbox_without_frozen_inputs_is_unchanged(self):
        self.assertEqual(T.inbox(self.root), (0, 0))
        text = open(os.path.join(self.root, "INBOX.md")).read()
        self.assertNotIn("frozen", text.lower())


class ShallowFreezeDate(unittest.TestCase):
    """check_frozen in a shallow clone: a freeze older than the clone must not be dated to the boundary commit."""
    def git(self, *a, env=None):
        return subprocess.run(["git", "-C", self.repo, *a], capture_output=True, text=True, check=True,
                              env={**os.environ, **(env or {})}).stdout

    def commit(self, slug, body, msg, date, out=None):
        if out is not None:
            o = os.path.join(self.src, "ee/maintained-apps/outputs", slug, "darwin.json")
            os.makedirs(os.path.dirname(o), exist_ok=True)
            with open(o, "w") as fh:
                json.dump({"versions": [{"version": out, "install_script_ref": "x"}]}, fh, indent=2)
        p = os.path.join(self.src, "ee/maintained-apps/inputs/homebrew", f"{slug}.json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as fh:
            json.dump(body, fh)
        e = {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
        subprocess.run(["git", "-C", self.src, "add", "-A"], check=True)
        subprocess.run(["git", "-C", self.src, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", msg],
                       check=True, env={**os.environ, **e})

    def setUp(self):
        self.src = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q", "-b", "main", self.src], check=True)
        self.commit("old", {"frozen": True}, "freeze old", "2026-02-01T00:00:00Z", out="1.0")
        self.commit("other", {}, "unrelated", "2026-11-24T00:00:00Z")
        self.commit("new", {"frozen": True}, "freeze new", "2026-11-30T00:00:00Z")
        self.repo = os.path.join(tempfile.mkdtemp(), "c")
        subprocess.run(["git", "clone", "-q", "--depth", "2", f"file://{self.src}", self.repo], check=True)
        import audit as A
        self.A = A
        p = mock.patch.object(A, "REPO", self.repo)
        p.start(); self.addCleanup(p.stop)

    def test_freeze_before_the_clone_is_a_lower_bound(self):
        out = {f["slug"]: f for f in self.A.check_frozen("HEAD", {"old/darwin": {"frozen": True}, "new/darwin": {"frozen": True}})}
        self.assertIsNone(out["old/darwin"]["frozen_since"])
        self.assertEqual(out["old/darwin"]["frozen_before"], "2026-11-24")
        self.assertIsNone(out["old/darwin"]["commit"])
        self.assertEqual(out["new/darwin"]["frozen_since"], "2026-11-30")
        self.assertTrue(out["new/darwin"]["commit"].endswith("freeze new"))

    def test_refreeze_is_dated_to_the_newest_freeze(self):
        self.commit("old", {}, "unfreeze old", "2026-12-01T00:00:00Z")
        self.commit("old", {"frozen": True}, "freeze old again", "2026-12-02T00:00:00Z")
        with mock.patch.object(self.A, "REPO", self.src):
            out = self.A.check_frozen("HEAD", {"old/darwin": {"frozen": True}})
        self.assertEqual(out[0]["frozen_since"], "2026-12-02")
        self.assertTrue(out[0]["commit"].endswith("freeze old again"))

    def test_version_moved_by_hand_after_the_freeze(self):
        self.commit("old", {"frozen": True, "note": 1}, "input-only change", "2026-12-01T00:00:00Z", out="1.0")
        self.commit("old", {"frozen": True}, "bump old to 2.0 by hand", "2026-12-02T00:00:00Z", out="2.0")
        with mock.patch.object(self.A, "REPO", self.src), mock.patch.object(self.A.datetime, "date", wraps=datetime.date) as d:
            d.today.return_value = datetime.date(2026, 12, 4)
            out = self.A.check_frozen("HEAD", {"old/darwin": {"frozen": True}})
        self.assertEqual((out[0]["version"], out[0]["version_since"], out[0]["days_version_unchanged"]), ("2.0", "2026-12-02", 2))

    def test_version_unchanged_in_a_shallow_clone_is_a_lower_bound(self):
        out = self.A.check_frozen("HEAD", {"old/darwin": {"frozen": True}})
        self.assertEqual((out[0]["version"], out[0]["version_since"], out[0]["version_before"]), ("1.0", None, "2026-11-24"))

    def test_mark_frozen_upstream(self):
        fr = [{"slug": "a/darwin", "version": "7.11.0"}, {"slug": "b/windows", "version": "7.6.10.0"},
              {"slug": "c/darwin", "version": "1.0"}, {"slug": "d/darwin", "version": "11.45.7"}, {"slug": "e/darwin", "version": "1"}]
        self.A.mark_frozen_upstream(fr, {"a/darwin": ("brew", "7.11.0"), "b/windows": ("winget", "7.7.0.0"),
                                         "c/darwin": ("brew", "ERR HTTPError"), "d/darwin": ("brew", "10.105.4")})
        self.assertEqual([f["level_with_upstream"] for f in fr], [True, False, None, True, None])
        self.assertEqual((fr[1]["upstream_source"], fr[1]["upstream"]), ("winget", "7.7.0.0"))

    def test_older_macos_build_counts_as_level(self):
        # Itsycal: Homebrew serves 0.15.15 to macOS 26 and older, 0.29.0 (needs macOS 27) to newer
        fr = [{"slug": "itsycal/darwin", "version": "0.15.15"}, {"slug": "x/darwin", "version": "0.15.14"}]
        older = frozenset({"0.15.15"})
        self.A.mark_frozen_upstream(fr, {"itsycal/darwin": ("brew", "0.29.0", older), "x/darwin": ("brew", "0.29.0", older)})
        self.assertEqual([f["level_with_upstream"] for f in fr], [True, False])
        self.assertEqual(fr[0]["upstream_older_macos"], "0.15.15")
        self.assertNotIn("upstream_older_macos", fr[1])

    def test_brew_lookup_keeps_os_splits_not_arch_splits(self):
        os_split = {"version": "0.29.0", "variations": {"tahoe": {"version": "0.15.15"}, "arm64_tahoe": {"version": "0.15.15"},
                                                         "x86_64_linux": None, "arm64_linux": {"version": "0.1"}}}
        arch_split = {"version": "2.0", "variations": {"sequoia": {"version": "1.0"}, "tahoe": {"version": "1.0"}}}
        with mock.patch.object(self.A, "http_json", side_effect=[os_split, arch_split]):
            self.assertEqual(self.A.brew_lookup("itsycal"), ("0.29.0", frozenset({"0.15.15"})))
            self.assertEqual(self.A.brew_lookup("archy"), ("2.0", frozenset()))
        with mock.patch.object(self.A, "http_json", side_effect=OSError):
            self.assertEqual(self.A.brew_lookup("down"), ("ERR OSError", frozenset()))

    def test_full_clone_dates_it_exactly(self):
        with mock.patch.object(self.A, "REPO", self.src):
            out = self.A.check_frozen("HEAD", {"old/darwin": {"frozen": True}})
        self.assertEqual(out[0]["frozen_since"], "2026-02-01")
        self.assertNotIn("frozen_before", out[0])


if __name__ == "__main__":
    unittest.main()
