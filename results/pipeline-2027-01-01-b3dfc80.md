# L1 update-pipeline suite — 2027-01-01

Build: 5.1.0-rc.2612232310 (b3dfc80fba)

| Test | Result | Details |
|---|---|---|
| test_newest_version_active | ✅ PASS | {"active": "151.0.7922.109", "versions": ["151.0.7922.109", "151.0.7922.76"]} |
| test_script_only_refresh | ✅ PASS | {"install_script": "#!/bin/sh\necho install B"} |
| test_admin_script_edit_kept | ✅ PASS | {"edit_status": 200, "install_script": "#!/bin/sh\necho admin edit"} |
| test_no_redownload_hashless | ✅ PASS | {"installer_GETs_over_2_passes": 0} |
| test_hash_mismatch_error | ⏳ KNOWN #55360 | {"status": 500, "message": "mismatch in maintained app SHA256 hash mismatch in maintained app SHA256 hash", "problems": ["status 500, expected a 4xx"]} |
| test_download_failure_error | ⏳ KNOWN #56891 | {"status": 408, "message": "Request Timeout The request timed out.", "problems": ["message doesn't say what failed (expected /download/)"]} |
| test_patch_policy_follows_promotion | ✅ PASS | {"active": "2.0.0", "query_v1_has_1.0.0": true, "query_now_has_2.0.0": true, "query_still_has_1.0.0": false, "install_automation_title": true, "host_reported":  |
| test_pin_holds_on_new_release | ✅ PASS | {"pin_status": 200, "active_after_pin": "1.0.0", "active_after_release": "1.0.0", "pin_after_release": "1.0.0", "latest_status": 200, "active_after_latest": "3. |
| test_pin_moves_patch_policy | ✅ PASS | {"latest_has_2.0.0": true, "pinned_has_1.0.0": true, "pinned_still_has_2.0.0": false, "back_has_2.0.0": true} |
| test_pinned_script_refresh | ✅ PASS | {"pin_status": 200, "pinned": "1.0.0", "install_script": "#!/bin/sh\necho install B"} |
| test_unsatisfiable_caret_rejected | ✅ PASS | {"caret_1_status": 200, "active_after_caret_1": "1.0.0", "literal_9.9.9_status": 404, "caret_9_status": 404, "active_after_caret_9": "1.0.0", "pin_after_caret_9 |
| test_pin_uncached_version_rejected | ✅ PASS | {"cached": ["3.0.0", "1.0.0"], "active_before": "3.0.0", "pin_status": 404, "message": "Not Found specified version is not available. Available versions are lis |
| test_gitops_adds_fma | ✅ PASS | {"rc": 0, "fleet": 4, "title": 11, "version": "1.0.0", "last": "Your license for Fleet Premium is about to expire. If you\u2019d like to renew or have questions |
| test_gitops_reapply_no_redownload | ✅ PASS | {"rc": [0, 0], "installer_GETs_on_rerun": 0, "deleted_lines": []} |
| test_gitops_dry_run_no_download | ✅ PASS | {"rc": 0, "installer_GETs": 0, "fleet_created": null, "last": "Your license for Fleet Premium is about to expire. If you\u2019d like to renew or have questions  |
| test_gitops_duplicate_fma_rejected | ✅ PASS | {"rc": 1, "last": "\t* duplicate fleet_maintained_apps slugs: [qa-g-dup/darwin]"} |
| test_gitops_caret_unsatisfiable_rejected | ✅ PASS | {"rc": 1, "server_alive": true, "last": "Error: applying software installers for fleet \"qa-g-caret\": specified major version is not available. Available versi |
| test_gitops_version_error_names_versions | ✅ PASS | {"rc": 1, "last": "Error: applying software installers for fleet \"qa-g-caret\": specified major version is not available. Available versions are listed in the  |
| test_gitops_patch_and_install_policy_same_slug | ✅ PASS | {"rc": [0, 0], "policies": ["qa-g-pol installed", "qa-g-pol patch"], "last": "Your license for Fleet Premium is about to expire. If you\u2019d like to renew or  |
| test_gitops_swap_same_bundle_id | ✅ PASS | {"rc": [0, 0], "leaky_error": false, "last": "Your license for Fleet Premium is about to expire. If you\u2019d like to renew or have questions about downgrading |
| test_generate_gitops_roundtrip | ✅ PASS | {"generate_rc": 0, "generate_err": " license for Fleet Premium is about to expire. If you\u2019d like to renew or have questions about downgrading, please navig |
| test_gitops_labels_reach_cached_versions | ⏳ KNOWN #59131 | {"rc": [0, 0], "fleet": 10, "title": 16, "cached": ["2.0.0", "1.0.0"], "rc_relabel": 0, "active_labels": ["qa-g-lbl-b"], "delete_old_label_status": 422, "delete |
| test_gitops_variant_swap_keeps_install_automation | ✅ PASS | {"same_apply": {"rc": [0, 0], "variant_title": 17, "automation_title": 17, "title_name_after_swap": "QA G Druva", "unresolved_warning": false, "last": "Your lic |
| test_autoupdate_download_fails_keeps_app | ✅ PASS | {"404": {"fleets": [13, 14, 15], "title": 18, "failed_pass": {"problems": [], "installer_rows_1.1.0": 0, "errors_logged": {"14": "downloading app installer: val |
| test_autoupdate_hash_mismatch_keeps_app | ✅ PASS | {"fleets": [25, 26, 27], "title": 22, "failed_pass": {"problems": [], "installer_rows_1.1.0": 0, "errors_logged": {"26": "mismatch in maintained app SHA256 hash |
| test_autoupdate_corrupt_installer_keeps_app | ✅ PASS | {"fleets": [28, 29, 30], "active_unpinned": ["1.1.0", "1.1.0"], "problems": [], "errors_logged": {"0": "zip: not a valid zip file\""}} |
| test_autoupdate_partial_failure_across_fleets | ✅ PASS | {"fleets": [31, 32, 33], "after_first_pass": {"32": "1.0.0", "33": "1.1.0"}, "first_problems": [], "installer_GETs_first": 2, "errors_logged": {"32": "downloadi |
| test_autoupdate_promote_vs_gitops_race | ✅ PASS | {"fleets": [34, 35, 36, 37], "rounds": 20, "broken_rounds": 0, "broken": [], "overlapped_rounds": 20, "rounds_with_cron_work_on_the_app_during_gitops": 20, "tim |
| test_autoupdate_then_delete_and_readd | ✅ PASS | {"fleets": [38, 39], "after_failure": [], "delete_patch_policy": 200, "delete_status": 204, "delete_message": "", "readd_status": 200, "readd_message": "", "pat |
| test_gitops_pinned_version_from_other_fleet | ⏳ KNOWN #61820 | {"rc_a": [0, 0], "a_active": "1.0.0", "a_cached": ["1.1.0", "1.0.0"], "rc_b": 1, "b_active": null, "installer_GETs_1.0.0": 0, "last": "Error: applying software  |
| test_gitops_multi_fleet_apply | ✅ PASS | {"rc": 0, "fleets": [42, 43, 44], "installer_GETs": 1, "last": "[!] gitops succeeded", "problems": [], "labeled_fleet_labels": ["qa-g-multi-lbl"], "pinned_fleet |
| test_gitops_after_failed_autoupdate | ✅ PASS | {"fleet": 45, "rc_first": 0, "cron_errors": {"45": "mismatch in maintained app SHA256 hash\""}, "after_cron": [], "reapply_while_broken_rc": 1, "reapply_while_b |
| test_gitops_remove_while_cached_versions | ✅ PASS | {"fleet": 46, "rc_setup": [0, 0], "before": [["1.0.0", "1"], ["1.1.0", "0"]], "rc_remove": 0, "remove_last": "Your license for Fleet Premium is about to expire. |

New failures: none
