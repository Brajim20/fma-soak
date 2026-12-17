"""soak/aged.py: the aged-host scenario (#61840). Run: python3 -m unittest discover tests"""
import datetime, os, plistlib, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

os.environ.setdefault("FMA_SOAK_TOKEN", "test")  # runner reads a token at import; nothing here calls the API
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soak"))
import aged  # noqa: E402

COPILOT = "com.microsoft.m365copilot"
PATCHED = (f"SELECT 1 WHERE NOT EXISTS (SELECT 1 FROM apps WHERE bundle_identifier = '{COPILOT}' "
           "AND path NOT LIKE '/Library/Application Support/Microsoft/EdgeUpdater/apps/mscopilot-%' "
           "AND version_compare(bundle_short_version, '159.0.4402.55') < 0);")


def manifest(bundle=COPILOT, script="remove_launchctl_service 'com.microsoft.EdgeUpdater.wake.system'"):
    return {"versions": [{"version": "159.0.4402.55", "install_script_ref": "i", "uninstall_script_ref": "u",
                          "queries": {"exists": f"SELECT 1 FROM apps WHERE bundle_identifier = '{bundle}';",
                                      "patched": PATCHED}}],
            "refs": {"i": "installer -pkg x.pkg -target /", "u": script}}


class Eligible(unittest.TestCase):
    def test_copilot(self):
        self.assertEqual(aged.eligible(manifest()), (COPILOT, "mscopilot-stable", None))

    def test_not_an_edgeupdater_app(self):
        self.assertEqual(aged.eligible(manifest(script="rm -rf x"))[2], "not an EdgeUpdater app")

    def test_unknown_channel_says_where_to_add_it(self):
        why = aged.eligible(manifest(bundle="com.microsoft.newapp"))[2]
        self.assertIn("com.microsoft.newapp", why)
        self.assertIn("aged.CHANNELS", why)

    def test_seed_path(self):
        self.assertEqual(aged.seed_path("mscopilot-stable", "/Applications/Copilot.app"),
                         "/Library/Application Support/Microsoft/EdgeUpdater/apps/mscopilot-stable/1.0.0.0/Copilot.app")


class Pick(unittest.TestCase):
    def test_rotates_daily(self):
        s, d = ["a/darwin", "b/darwin"], datetime.date(2026, 12, 16)
        self.assertNotEqual(aged.pick(s, d), aged.pick(s, d + datetime.timedelta(days=1)))

    def test_nothing_ready(self):
        self.assertIsNone(aged.pick([], datetime.date(2026, 12, 16)))


class Scripts(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        # a stub lsregister that logs its calls: the real one would register a fake Copilot on this machine
        self.ls_log = os.path.join(self.dir, "lsregister.log")
        stub = os.path.join(self.dir, "lsregister")
        with open(stub, "w") as f:
            f.write(f'#!/bin/sh\necho "$@" >> "{self.ls_log}"\n')
        os.chmod(stub, 0o755)
        p = mock.patch.object(aged, "LSREGISTER", stub)
        p.start()
        self.addCleanup(p.stop)

    def ls_calls(self):
        if not os.path.exists(self.ls_log):
            return []
        with open(self.ls_log) as f:
            return f.read().splitlines()

    @unittest.skipUnless(sys.platform == "darwin", "PlistBuddy is macOS only")
    def test_seed_clones_and_relabels(self):
        src = os.path.join(self.dir, "Copilot.app")
        os.makedirs(os.path.join(src, "Contents"))
        with open(os.path.join(src, "Contents", "Info.plist"), "wb") as f:
            plistlib.dump({"CFBundleIdentifier": COPILOT, "CFBundleShortVersionString": "159.0.4402.55",
                           "CFBundleVersion": "159.0.4402.55"}, f)
        dst = os.path.join(self.dir, "apps", "mscopilot-stable", aged.SEED_VERSION, "Copilot.app")
        out = subprocess.run(["sh", "-c", aged.seed_script(src, dst, COPILOT)], capture_output=True, text=True)
        self.assertIn(f"seeded {dst}", out.stdout)
        self.assertEqual(self.ls_calls(), [f"-f {dst}"])  # osquery only sees a registered copy
        with open(os.path.join(dst, "Contents", "Info.plist"), "rb") as f:
            info = plistlib.load(f)
        self.assertEqual(info["CFBundleShortVersionString"], aged.SEED_VERSION)
        self.assertTrue(os.path.exists(os.path.join(os.path.dirname(dst), aged.MARKER)))
        with open(os.path.join(src, "Contents", "Info.plist"), "rb") as f:
            self.assertEqual(plistlib.load(f)["CFBundleShortVersionString"], "159.0.4402.55")  # source untouched

    @unittest.skipUnless(sys.platform == "darwin", "PlistBuddy is macOS only")
    def test_seed_refuses_another_bundle(self):
        src = os.path.join(self.dir, "Other.app")
        os.makedirs(os.path.join(src, "Contents"))
        with open(os.path.join(src, "Contents", "Info.plist"), "wb") as f:
            plistlib.dump({"CFBundleIdentifier": "com.example.other"}, f)
        dst = os.path.join(self.dir, "apps", "c", aged.SEED_VERSION, "Other.app")
        out = subprocess.run(["sh", "-c", aged.seed_script(src, dst, COPILOT)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 2)
        self.assertFalse(os.path.exists(os.path.dirname(dst)))

    def remove(self, root, channel, seed=None):
        with mock.patch.object(aged, "SEED_ROOT", root):
            return subprocess.run(["sh", "-c", aged.remove_script(channel, seed)], capture_output=True, text=True)

    def test_remove_unregisters_before_deleting(self):
        root = os.path.join(self.dir, "EdgeUpdater", "apps")
        app = os.path.join(root, "mscopilot-stable", aged.SEED_VERSION, "Copilot.app")
        os.makedirs(app)
        open(os.path.join(os.path.dirname(app), aged.MARKER), "w").close()
        self.remove(root, "mscopilot-stable")
        self.assertEqual(self.ls_calls(), [f"-u {app}"])
        self.assertFalse(os.path.exists(app))

    def test_remove_unregisters_a_seed_the_app_already_deleted(self):  # the install script removed it first
        root = os.path.join(self.dir, "EdgeUpdater", "apps")
        gone = os.path.join(root, "mscopilot-stable", aged.SEED_VERSION, "Copilot.app")
        out = self.remove(root, "mscopilot-stable", seed=gone)
        self.assertEqual(self.ls_calls(), [f"-u {gone}"])
        self.assertEqual(out.stdout.strip(), "seed clean")

    def test_remove_takes_only_marked_folders(self):
        root = os.path.join(self.dir, "EdgeUpdater", "apps")
        seeded = os.path.join(root, "mscopilot-stable", aged.SEED_VERSION)
        real = os.path.join(root, "mscopilot-stable", "158.0.4370.63", "Copilot.app")  # the updater's own copy
        os.makedirs(seeded); os.makedirs(real)
        open(os.path.join(seeded, aged.MARKER), "w").close()
        out = self.remove(root, "mscopilot-stable")
        self.assertIn("seed clean", out.stdout)
        self.assertEqual(out.stdout.count("seed removed"), 1)
        self.assertFalse(os.path.exists(seeded))
        self.assertTrue(os.path.isdir(real))

    def test_runs_on_one_host_keep_each_others_seed(self):  # Copilot and Edge side by side on one host
        root = os.path.join(self.dir, "EdgeUpdater", "apps")
        mine = os.path.join(root, "mscopilot-stable", aged.SEED_VERSION)
        theirs = os.path.join(root, "msedge-stable", aged.SEED_VERSION)
        for d in (mine, theirs):
            os.makedirs(d)
            open(os.path.join(d, aged.MARKER), "w").close()
        self.remove(root, "mscopilot-stable")
        self.assertFalse(os.path.exists(os.path.join(root, "mscopilot-stable")))  # emptied, so removed
        self.assertTrue(os.path.exists(os.path.join(theirs, aged.MARKER)))
        self.remove(root, "msedge-stable")
        self.assertFalse(os.path.exists(os.path.join(self.dir, "EdgeUpdater")))  # last one out removes the rest

    def test_remove_with_nothing_seeded(self):
        out = self.remove(os.path.join(self.dir, "missing", "apps"), "mscopilot-stable")
        self.assertEqual(out.stdout.strip(), "seed clean")

    def test_channel_must_be_one_folder_name(self):
        for bad in ("", "..", "a/b", "*", "x y"):
            with self.assertRaises(ValueError):
                aged.remove_script(bad)


class Judge(unittest.TestCase):
    SEED = "/Library/Application Support/Microsoft/EdgeUpdater/apps/mscopilot-stable/1.0.0.0/Copilot.app"

    def judge(self, **obs):
        rec = {"seed_path": self.SEED, "patched_with_seed": True, "inventory_with_seed_seen": True,
               "update_over_seed_status": "installed", "inventory_after_update": ["159.0.4402.55"],
               "inventory_paths_after_update": {"159.0.4402.55": ["/Applications/Copilot.app"]},
               "patched_after_update": True, **obs}
        found = []
        aged.judge(rec, "159.0.4402.55", lambda shape, msg: found.append((shape, msg)))
        return found

    def test_fixed_catalog_is_clean(self):
        self.assertEqual(self.judge(), [])

    def test_pre_fix_copilot(self):  # #61840 as reported: the copy stays and the patched query fails
        found = self.judge(patched_with_seed=False, patched_after_update=False,
                           inventory_after_update=["1.0.0.0", "159.0.4402.55"],
                           inventory_paths_after_update={"1.0.0.0": [self.SEED],
                                                         "159.0.4402.55": ["/Applications/Copilot.app"]})
        msgs = [m for s, m in found if s == "S1"]
        self.assertEqual(len(msgs), 3)
        self.assertTrue(any("patched query fails with EdgeUpdater's old copy" in m for m in msgs))
        self.assertTrue(any(f"1.0.0.0 at {self.SEED}" in m for m in msgs))
        self.assertTrue(any("update never clears" in m for m in msgs))

    def test_seed_never_inventoried_is_harness_only(self):
        found = self.judge(inventory_with_seed_seen=False)
        self.assertEqual([s for s, _ in found], ["harness"])

    def test_update_failed(self):
        found = self.judge(update_over_seed_status="failed_install")
        self.assertEqual(found, [("install", "update over the seeded copy ended as failed_install")])


class InventoryWait(unittest.TestCase):
    def test_reaches(self):
        rows = iter([[], [{"version": "1.0.0.0", "installed_paths": ["/x"]}, {"version": "2.0"}]])
        with mock.patch.object(aged.R, "api"), \
             mock.patch.object(aged.R, "host_sw", lambda h, t: {"installed_versions": next(rows)}):
            got = aged.inventory_wait(1, 2, lambda vs: "1.0.0.0" in vs, sleep=lambda s: None)
        self.assertEqual(got, (True, ["1.0.0.0", "2.0"], {"1.0.0.0": ["/x"], "2.0": []}))

    def test_times_out(self):
        with mock.patch.object(aged.R, "api"), \
             mock.patch.object(aged.R, "host_sw", lambda h, t: {"installed_versions": [{"version": "2.0"}]}):
            reached, vs, _ = aged.inventory_wait(1, 2, lambda vs: False, timeout=0.01, sleep=lambda s: None)
        self.assertEqual((reached, vs), (False, ["2.0"]))  # the last versions seen, for the record


class Flow(unittest.TestCase):
    """aged_host against a fake host: Fleet's install script removes the seed (the fixed catalog)."""

    def run_flow(self, fail_at=None, install_cleans=True, osquery_sees_seed=True):
        host = self.host = {"seeded": False, "installed": False, "scripts": []}

        def install(h, tid, rec, label, via="admin"):
            if label == fail_at:
                raise RuntimeError("boom")
            host["installed"] = True
            if label == "update_over_seed" and install_cleans:
                host["seeded"] = False
            rec[f"{label}_status"] = "installed"

        def uninstall(h, tid, rec, label):
            host["installed"] = False
            rec[f"{label}_status"] = None

        def run_script(h, body, timeout=900, raw=False):
            host["scripts"].append(body)
            if "seeded $dst" in body:
                host["seeded"] = True
                return {"exit_code": 0, "output": "seeded /x"}
            host["seeded"] = False
            return {"exit_code": 0, "output": "seed clean"}

        def present(h, q, tries=4):
            if q.startswith("SELECT 1 FROM apps WHERE bundle_identifier") and "path LIKE" not in q:
                return host["installed"]
            if "path LIKE" in q:
                return host["seeded"]
            if "WHERE path = " in q:
                return host["seeded"] and osquery_sees_seed
            return True  # patched query: the fixed catalog excludes the folder

        def host_sw(h, tid):
            iv = [{"version": "159.0.4402.55", "installed_paths": ["/Applications/Copilot.app"]}] if host["installed"] else []
            if host["seeded"]:
                iv.append({"version": aged.SEED_VERSION, "installed_paths": ["/seed"]})
            return {"software_package": {"version": "159.0.4402.55"}, "installed_versions": iv}

        state = {"harness_installed": {}}
        patches = [mock.patch.object(aged.R, n, f) for n, f in {
            "catalog_manifest": lambda s: manifest(), "build": lambda: "5.1.0-rc", "start_watch": lambda h: {},
            "load_state": lambda h: state, "save_state": lambda s, h: None, "ensure_title": lambda s, st, h: (7, False),
            "queue_idle": lambda h: True, "present": present, "run_script": run_script, "install": install,
            "uninstall": uninstall, "host_sw": host_sw, "api": lambda *a, **k: (200, {}),
            "context": lambda h, q: {"path": "/Applications/Copilot.app"}, "finish": lambda rec: rec}.items()]
        patches.append(mock.patch.object(aged.time, "sleep", lambda s: None))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        return aged.aged_host("microsoft-365-copilot/darwin", 865), host, state

    def test_fixed_catalog_passes(self):
        rec, host, state = self.run_flow()
        self.assertEqual(rec["outcome"], "pass", rec["findings"])
        self.assertTrue(rec["inventory_with_seed_seen"])
        self.assertTrue(rec["inventory_cleared"])
        self.assertFalse(host["installed"])
        self.assertEqual(state["harness_installed"], {})

    def test_install_that_keeps_the_seed_is_a_finding(self):
        with mock.patch.object(aged, "INVENTORY_TIMEOUT", 0.01):
            rec, host, _ = self.run_flow(install_cleans=False)
        self.assertIn("#61840 shape", " ".join(f["msg"] for f in rec["findings"]))
        self.assertFalse(host["seeded"])  # the harness removed its seed anyway

    def test_seed_osquery_cant_see_stops_at_once(self):  # 865/860 2026-12-17: Spotlight off, copy unregistered
        rec, host, _ = self.run_flow(osquery_sees_seed=False)
        self.assertEqual([f["shape"] for f in rec["findings"]], ["harness"])
        self.assertIn("doesn't list the seeded copy", rec["findings"][0]["msg"])
        self.assertNotIn("inventory_with_seed_seen", rec)  # no 15 min wait on Fleet
        self.assertNotIn("update_over_seed_status", rec)
        self.assertFalse(host["seeded"])
        self.assertFalse(host["installed"])

    def test_cleanup_names_the_seed(self):
        rec, host, _ = self.run_flow()
        self.assertIn(aged.shlex.quote(rec["seed_path"]), host["scripts"][-1])

    def test_error_still_cleans_up(self):
        with self.assertRaises(RuntimeError):
            self.run_flow(fail_at="update_over_seed")
        self.assertFalse(self.host["installed"])
        self.assertFalse(self.host["seeded"])


if __name__ == "__main__":
    unittest.main()
