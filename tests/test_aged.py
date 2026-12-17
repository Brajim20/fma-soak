"""soak/aged.py: the aged-host scenario (#61840). Run: python3 -m unittest discover tests"""
import datetime, os, plistlib, shlex, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

os.environ.setdefault("FMA_SOAK_TOKEN", "test")  # runner reads a token at import; nothing here calls the API
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "soak"))
import aged  # noqa: E402

COPILOT = "com.microsoft.m365copilot"
PATCHED = (f"SELECT 1 WHERE NOT EXISTS (SELECT 1 FROM apps WHERE bundle_identifier = '{COPILOT}' "
           "AND path NOT LIKE '/Library/Application Support/Microsoft/EdgeUpdater/apps/mscopilot-%' "
           "AND version_compare(bundle_short_version, '159.0.4402.55') < 0);")
SYS_SEED = "/Library/Application Support/Microsoft/EdgeUpdater/apps/mscopilot-stable/1.0.0.0/Copilot.app"
USER_SEED = "/Users/u/Library/Application Support/Microsoft/EdgeUpdater/apps/mscopilot-stable/1.0.0.1/Copilot.app"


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

    def test_seed_versions_differ(self):  # inventory rows tell the two copies apart
        self.assertNotEqual(aged.SEED_VERSIONS["system"], aged.SEED_VERSIONS["user"])


class Pick(unittest.TestCase):
    def test_rotates_daily(self):
        s, d = ["a/darwin", "b/darwin"], datetime.date(2026, 12, 16)
        self.assertNotEqual(aged.pick(s, d), aged.pick(s, d + datetime.timedelta(days=1)))

    def test_nothing_ready(self):
        self.assertIsNone(aged.pick([], datetime.date(2026, 12, 16)))


class Scripts(unittest.TestCase):
    """The seed and cleanup scripts run for real, against a temp system root and a temp home."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.sys_root = os.path.join(self.dir, "sys", aged.UPDATER_APPS)
        self.home = os.path.join(self.dir, "home")
        self.user_root = os.path.join(self.home, aged.UPDATER_APPS)
        os.makedirs(self.home)
        # a stub lsregister that logs its calls: the real one would register a fake Copilot on this machine
        self.ls_log = os.path.join(self.dir, "lsregister.log")
        stub = os.path.join(self.dir, "lsregister")
        with open(stub, "w") as f:
            f.write(f'#!/bin/sh\necho "$@" >> "{self.ls_log}"\n')
        os.chmod(stub, 0o755)
        for name, value in {"LSREGISTER": stub, "SEED_ROOT": self.sys_root,
                            "CONSOLE_SH": f"u=$(id -un); h={shlex.quote(self.home)}"}.items():
            p = mock.patch.object(aged, name, value)
            p.start()
            self.addCleanup(p.stop)

    def ls_calls(self):
        if not os.path.exists(self.ls_log):
            return []
        with open(self.ls_log) as f:
            return f.read().splitlines()

    def sh(self, body):
        return subprocess.run(["sh", "-c", body], capture_output=True, text=True)

    def app(self, bundle=COPILOT, name="Copilot.app"):
        src = os.path.join(self.dir, name)
        os.makedirs(os.path.join(src, "Contents"))
        with open(os.path.join(src, "Contents", "Info.plist"), "wb") as f:
            plistlib.dump({"CFBundleIdentifier": bundle, "CFBundleShortVersionString": "159.0.4402.55",
                           "CFBundleVersion": "159.0.4402.55"}, f)
        return src

    def version(self, app):
        with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
            return plistlib.load(f)["CFBundleShortVersionString"]

    def plant(self, root, channel, version):
        d = os.path.join(root, channel, version)
        os.makedirs(os.path.join(d, "Copilot.app"))
        open(os.path.join(d, aged.MARKER), "w").close()
        return os.path.join(d, "Copilot.app")

    @unittest.skipUnless(sys.platform == "darwin", "PlistBuddy is macOS only")
    def test_system_seed(self):
        src = self.app()
        out = self.sh(aged.seed_script(src, COPILOT, "mscopilot-stable", "system"))
        dst = os.path.join(self.sys_root, "mscopilot-stable", "1.0.0.0", "Copilot.app")
        self.assertIn(f"seeded {dst}", out.stdout, out.stderr)
        self.assertEqual(self.version(dst), "1.0.0.0")
        self.assertEqual(self.version(src), "159.0.4402.55")  # source untouched
        self.assertTrue(os.path.exists(os.path.join(os.path.dirname(dst), aged.MARKER)))
        self.assertEqual(self.ls_calls(), [f"-f {dst}"])  # osquery only sees a registered copy

    @unittest.skipUnless(sys.platform == "darwin", "PlistBuddy is macOS only")
    def test_user_seed_goes_in_the_console_users_home(self):
        src = self.app()
        out = self.sh(aged.seed_script(src, COPILOT, "mscopilot-stable", "user"))
        dst = os.path.join(self.user_root, "mscopilot-stable", "1.0.0.1", "Copilot.app")
        self.assertIn(f"seeded {dst}", out.stdout, out.stderr)
        self.assertEqual(self.version(dst), "1.0.0.1")
        self.assertEqual(os.stat(os.path.join(self.home, "Library")).st_uid, os.getuid())
        self.assertEqual(self.ls_calls(), [f"-f {dst}"])

    @unittest.skipUnless(sys.platform == "darwin", "PlistBuddy is macOS only")
    def test_user_seed_needs_a_console_user(self):
        with mock.patch.object(aged, "CONSOLE_SH", "u=root; h=/var/root"):
            out = self.sh(aged.seed_script(self.app(), COPILOT, "mscopilot-stable", "user"))
        self.assertEqual(out.returncode, 7)
        self.assertIn("no console user", out.stdout)
        self.assertEqual(self.ls_calls(), [])

    @unittest.skipUnless(sys.platform == "darwin", "PlistBuddy is macOS only")
    def test_seed_refuses_another_bundle(self):
        out = self.sh(aged.seed_script(self.app("com.example.other", "Other.app"), COPILOT, "c", "system"))
        self.assertEqual(out.returncode, 2)
        self.assertFalse(os.path.exists(os.path.join(self.sys_root, "c")))

    def test_remove_cleans_both_folders_and_keeps_the_updaters_own(self):
        sys_seed = self.plant(self.sys_root, "mscopilot-stable", "1.0.0.0")
        user_seed = self.plant(self.user_root, "mscopilot-stable", "1.0.0.1")
        real = os.path.join(self.user_root, "mscopilot-stable", "158.0.4370.63", "Copilot.app")  # EdgeUpdater's
        os.makedirs(real)
        out = self.sh(aged.remove_script("mscopilot-stable"))
        self.assertIn("seed clean", out.stdout)
        self.assertEqual(out.stdout.count("seed removed"), 2)
        self.assertFalse(os.path.exists(sys_seed) or os.path.exists(user_seed))
        self.assertTrue(os.path.isdir(real))
        self.assertEqual(sorted(self.ls_calls()), sorted([f"-u {sys_seed}", f"-u {user_seed}"]))

    def test_remove_tidies_what_it_emptied_in_the_home(self):
        self.plant(self.user_root, "mscopilot-stable", "1.0.0.1")
        self.sh(aged.remove_script("mscopilot-stable"))
        self.assertFalse(os.path.exists(os.path.join(self.home, "Library/Application Support/Microsoft")))
        self.assertTrue(os.path.isdir(os.path.join(self.home, "Library/Application Support")))

    def test_runs_on_one_host_keep_each_others_seeds(self):  # Copilot and Edge side by side on one host
        for root in (self.sys_root, self.user_root):
            self.plant(root, "mscopilot-stable", "1.0.0.0")
            theirs = self.plant(root, "msedge-stable", "1.0.0.0")
        self.sh(aged.remove_script("mscopilot-stable"))
        for root in (self.sys_root, self.user_root):
            self.assertFalse(os.path.exists(os.path.join(root, "mscopilot-stable")))
            self.assertTrue(os.path.exists(os.path.join(root, "msedge-stable", "1.0.0.0", aged.MARKER)))

    def test_remove_unregisters_seeds_the_app_already_deleted(self):  # the install script removed them first
        out = self.sh(aged.remove_script("mscopilot-stable", [SYS_SEED, USER_SEED]))
        self.assertEqual(self.ls_calls(), [f"-u {SYS_SEED}", f"-u {USER_SEED}"])
        self.assertEqual(out.stdout.strip(), "seed clean")

    def test_remove_without_a_console_user_still_cleans_system(self):
        sys_seed = self.plant(self.sys_root, "mscopilot-stable", "1.0.0.0")
        with mock.patch.object(aged, "CONSOLE_SH", "u=; h="):
            out = self.sh(aged.remove_script("mscopilot-stable"))
        self.assertFalse(os.path.exists(sys_seed))
        self.assertEqual(out.stdout.strip().splitlines()[-1], "seed clean")

    def test_remove_with_nothing_seeded(self):
        self.assertEqual(self.sh(aged.remove_script("mscopilot-stable")).stdout.strip(), "seed clean")

    def test_channel_must_be_one_folder_name(self):
        for bad in ("", "..", "a/b", "*", "x y"):
            with self.assertRaises(ValueError):
                aged.remove_script(bad)
            with self.assertRaises(ValueError):
                aged.seed_script("/A.app", COPILOT, bad, "system")


class Judge(unittest.TestCase):
    def judge(self, system=None, user=None, record_only=None, rec_out=None, **obs):
        seeds = {"system": {"path": SYS_SEED, "version": "1.0.0.0", "patched_with": True, **(system or {})},
                 "user": {"path": USER_SEED, "version": "1.0.0.1", "patched_with": True, **(user or {})}}
        rec = {"seeds": seeds, "inventory_with_seed_seen": True, "update_over_seed_status": "installed",
               "inventory_paths_with_seed": {"1.0.0.0": [SYS_SEED], "1.0.0.1": [USER_SEED]},
               "inventory_after_update": ["159.0.4402.55"],
               "inventory_paths_after_update": {"159.0.4402.55": ["/Applications/Copilot.app"]},
               "patched_after_update": True, **obs}
        found = []
        aged.judge(rec, "159.0.4402.55", lambda shape, msg: found.append((shape, msg)), record_only)
        if rec_out is not None:
            rec_out.update(rec)
        return found

    def test_clean(self):
        self.assertEqual(self.judge(), [])

    def test_system_copy_fails_the_patched_query(self):  # #61840 before #62064
        found = self.judge(system={"patched_with": False}, user={"patched_with": False})
        self.assertEqual(len(found), 1)
        self.assertIn(f"old copy at {SYS_SEED}", found[0][1])

    def test_only_the_per_user_copy_fails_the_patched_query(self):  # #62064's query is anchored at /Library
        found = self.judge(user={"patched_with": False})
        self.assertEqual(len(found), 1)
        self.assertIn(f"per-user old copy at {USER_SEED}", found[0][1])
        self.assertIn("system-wide copy alone passes", found[0][1])

    def test_per_user_copy_left_after_the_update(self):  # Copilot's install cleans only the system-wide folder
        found = self.judge(user={"patched_with": False, "seen_after_update": True}, patched_after_update=False,
                           inventory_after_update=["159.0.4402.55", "1.0.0.1"],
                           inventory_paths_after_update={"159.0.4402.55": ["/Applications/Copilot.app"],
                                                         "1.0.0.1": [USER_SEED]})
        msgs = [m for s, m in found if s == "S1"]
        self.assertEqual(len(msgs), 3)
        self.assertTrue(any(f"1.0.0.1 at {USER_SEED}" in m for m in msgs))
        self.assertTrue(any(f"({USER_SEED} still there)" in m and "never clears" in m for m in msgs))

    def test_seeds_never_inventoried_is_harness_only(self):
        found = self.judge(inventory_with_seed_seen=False,
                           inventory_paths_with_seed={"1.0.0.0": [SYS_SEED]})
        self.assertEqual([s for s, _ in found], ["harness"])
        self.assertIn(USER_SEED, found[0][1])
        self.assertNotIn(SYS_SEED, found[0][1])

    def test_update_failed(self):
        found = self.judge(update_over_seed_status="failed_install")
        self.assertEqual(found, [("install", "update over the seeded copies ended as failed_install")])

    LEFT = dict(user={"patched_with": False, "seen_after_update": True}, patched_after_update=False,
                inventory_after_update=["159.0.4402.55", "1.0.0.1"],
                inventory_paths_after_update={"159.0.4402.55": ["/Applications/Copilot.app"], "1.0.0.1": [USER_SEED]})

    def test_record_only_per_user_copy_is_recorded_not_found(self):  # Copilot on main (#62064)
        rec = {}
        found = self.judge(record_only={"user": "on purpose"}, rec_out=rec, **self.LEFT)
        self.assertEqual(found, [])
        self.assertEqual(len(rec["recorded"]), 3)
        self.assertTrue(all(r["why"] == "on purpose" and USER_SEED in r["msg"] for r in rec["recorded"]))

    def test_record_only_doesnt_hide_the_system_copy(self):
        rec = {}
        found = self.judge(system={"patched_with": False}, user={"patched_with": False},
                           record_only={"user": "on purpose"}, rec_out=rec)
        self.assertEqual([s for s, _ in found], ["S1"])
        self.assertIn(SYS_SEED, found[0][1])
        self.assertNotIn("recorded", rec)

    def test_record_only_doesnt_hide_both_left(self):  # one judged copy left makes it a finding
        found = self.judge(record_only={"user": "on purpose"}, patched_after_update=False,
                           system={"seen_after_update": True}, user={"seen_after_update": True},
                           inventory_after_update=["159.0.4402.55", "1.0.0.0", "1.0.0.1"],
                           inventory_paths_after_update={"159.0.4402.55": ["/Applications/Copilot.app"],
                                                         "1.0.0.0": [SYS_SEED], "1.0.0.1": [USER_SEED]})
        self.assertEqual(len([s for s, _ in found if s == "S1"]), 2)

    def test_record_only_doesnt_hide_a_missing_current_version(self):  # an app problem, not a seed's
        found = self.judge(record_only={"user": "on purpose"}, inventory_after_update=["1.0.0.1"],
                           inventory_paths_after_update={"1.0.0.1": [USER_SEED]})
        self.assertEqual(len(found), 1)

    def test_record_only_copy_fleet_never_listed_is_recorded(self):
        rec = {}
        found = self.judge(record_only={"user": "on purpose"}, rec_out=rec,
                           system={"seen_by_osquery": True}, user={"seen_by_osquery": True},
                           inventory_paths_with_seed={"1.0.0.0": [SYS_SEED]})
        self.assertEqual(found, [])
        self.assertEqual(rec["recorded"][0]["shape"], "harness")


class InventoryWait(unittest.TestCase):
    def test_reaches(self):
        rows = iter([[], [{"version": "1.0.0.0", "installed_paths": ["/x"]}, {"version": "2.0"}]])
        with mock.patch.object(aged.R, "api"), \
             mock.patch.object(aged.R, "host_sw", lambda h, t: {"installed_versions": next(rows)}):
            got = aged.inventory_wait(1, 2, lambda vs, p: "/x" in p.get("1.0.0.0", []), sleep=lambda s: None)
        self.assertEqual(got, (True, ["1.0.0.0", "2.0"], {"1.0.0.0": ["/x"], "2.0": []}))

    def test_times_out(self):
        with mock.patch.object(aged.R, "api"), \
             mock.patch.object(aged.R, "host_sw", lambda h, t: {"installed_versions": [{"version": "2.0"}]}):
            reached, vs, _ = aged.inventory_wait(1, 2, lambda vs, p: False, timeout=0.01, sleep=lambda s: None)
        self.assertEqual((reached, vs), (False, ["2.0"]))  # the last versions seen, for the record


class Flow(unittest.TestCase):
    """aged_host against a fake host. Defaults model Edge on main: the patched query excludes both folders and the
    install script removes both copies."""
    PATHS = {"system": SYS_SEED, "user": USER_SEED}

    def run_flow(self, fail_at=None, install_cleans=("system", "user"), excluded=("system", "user"),
                 osquery_sees=("system", "user"), bundle=COPILOT):
        host = self.host = {"seeded": set(), "installed": False, "scripts": []}

        def install(h, tid, rec, label, via="admin"):
            if label == fail_at:
                raise RuntimeError("boom")
            host["installed"] = True
            if label == "update_over_seed":
                host["seeded"] -= set(install_cleans)
            rec[f"{label}_status"] = "installed"

        def uninstall(h, tid, rec, label):
            host["installed"] = False
            rec[f"{label}_status"] = None

        def run_script(h, body, timeout=900, raw=False):
            host["scripts"].append(body)
            for scope in aged.SCOPES:
                if f"# scope: {scope}" in body:
                    host["seeded"].add(scope)
                    out = f"seeded {self.PATHS[scope]}\n"
                    return {"exit_code": 0, "output": out.replace("/Users/u/", "/Users/<user>/"), "raw_output": out}
            host["seeded"].clear()
            return {"exit_code": 0, "output": "seed clean"}

        def present(h, q, tries=4):
            if "WHERE path = " in q:
                scope = next(s for s, p in self.PATHS.items() if p in q)
                return scope in host["seeded"] and scope in osquery_sees
            if q.startswith("SELECT 1 FROM apps WHERE bundle_identifier"):
                return host["installed"]
            return not any(s in host["seeded"] and s not in excluded for s in aged.SCOPES)  # patched query

        def host_sw(h, tid):
            iv = [{"version": "159.0.4402.55", "installed_paths": ["/Applications/Copilot.app"]}] if host["installed"] else []
            iv += [{"version": aged.SEED_VERSIONS[s], "installed_paths": [self.PATHS[s]]} for s in sorted(host["seeded"])]
            return {"software_package": {"version": "159.0.4402.55"}, "installed_versions": iv}

        state = {"harness_installed": {}}
        patches = [mock.patch.object(aged.R, n, f) for n, f in {
            "catalog_manifest": lambda s: manifest(bundle), "build": lambda: "5.1.0-rc", "start_watch": lambda h: {},
            "load_state": lambda h: state, "save_state": lambda s, h: None, "ensure_title": lambda s, st, h: (7, False),
            "queue_idle": lambda h: True, "present": present, "run_script": run_script, "install": install,
            "uninstall": uninstall, "host_sw": host_sw, "api": lambda *a, **k: (200, {}),
            "context": lambda h, q: {"path": "/Applications/Copilot.app"}, "finish": lambda rec: rec}.items()]
        patches.append(mock.patch.object(aged.time, "sleep", lambda s: None))
        patches.append(mock.patch.object(aged, "INVENTORY_TIMEOUT", 0.05))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        return aged.aged_host("microsoft-365-copilot/darwin", 865), host, state

    def test_both_folders_handled_passes(self):
        rec, host, state = self.run_flow()
        self.assertEqual(rec["outcome"], "pass", rec["findings"])
        self.assertEqual(rec["seeds"]["user"]["path"], USER_SEED)  # the raw path, not the scrubbed one
        self.assertTrue(rec["inventory_with_seed_seen"])
        self.assertTrue(rec["inventory_cleared"])
        self.assertFalse(host["installed"])
        self.assertEqual(state["harness_installed"], {})

    def test_copilot_on_main_records_the_per_user_copy(self):  # #62064: /Library only, on purpose
        rec, host, _ = self.run_flow(install_cleans=("system",), excluded=("system",))
        self.assertEqual(rec["outcome"], "pass", rec["findings"])
        self.assertTrue(rec["inventory_cleared"])  # the judged (system-wide) copy cleared; no wait on the other
        msgs = " | ".join(r["msg"] for r in rec["recorded"])
        self.assertIn(f"per-user old copy at {USER_SEED}", msgs)
        self.assertIn(f"1.0.0.1 at {USER_SEED}", msgs)
        self.assertIn("never clears", msgs)
        self.assertEqual(host["seeded"], set())

    def test_copilot_system_copy_is_still_judged(self):
        rec, _, _ = self.run_flow(install_cleans=(), excluded=())
        self.assertIn(f"old copy at {SYS_SEED}", " | ".join(f["msg"] for f in rec["findings"]))

    def test_same_gap_on_another_app_is_a_finding(self):
        rec, host, _ = self.run_flow(install_cleans=("system",), excluded=("system",), bundle="com.microsoft.edgemac")
        msgs = " | ".join(f["msg"] for f in rec["findings"])
        self.assertEqual({f["shape"] for f in rec["findings"]}, {"S1"}, msgs)
        self.assertIn(f"per-user old copy at {USER_SEED}", msgs)
        self.assertIn(f"1.0.0.1 at {USER_SEED}", msgs)
        self.assertIn("never clears", msgs)
        self.assertEqual(host["seeded"], set())  # the harness removed its seeds anyway

    def test_copilot_per_user_copy_osquery_cant_see_is_recorded(self):
        rec, host, _ = self.run_flow(osquery_sees=("system",))
        self.assertEqual(rec["outcome"], "pass", rec["findings"])
        self.assertEqual(rec["recorded"][0]["shape"], "harness")
        self.assertTrue(rec["inventory_cleared"])  # the system-wide checks still ran
        self.assertEqual(host["seeded"], set())

    def test_osquery_cant_see_the_per_user_copy_stops_at_once(self):
        rec, host, _ = self.run_flow(osquery_sees=("system",), bundle="com.microsoft.edgemac")
        self.assertEqual([f["shape"] for f in rec["findings"]], ["harness"])
        self.assertIn("user seeded copy", rec["findings"][0]["msg"])
        self.assertNotIn("inventory_with_seed_seen", rec)  # no 15 min wait on Fleet
        self.assertEqual(host["seeded"], set())
        self.assertFalse(host["installed"])

    def test_cleanup_names_both_seeds(self):
        self.run_flow()
        last = self.host["scripts"][-1]
        self.assertIn(shlex.quote(SYS_SEED), last)
        self.assertIn(shlex.quote(USER_SEED), last)

    def test_error_still_cleans_up(self):
        with self.assertRaises(RuntimeError):
            self.run_flow(fail_at="update_over_seed")
        self.assertFalse(self.host["installed"])
        self.assertEqual(self.host["seeded"], set())


if __name__ == "__main__":
    unittest.main()
