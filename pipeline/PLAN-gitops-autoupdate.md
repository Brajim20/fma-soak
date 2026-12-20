# Plan: cover GitOps and failed auto-updates (draft, 2026-12-19)

## Why

These are customer FMA bugs since October that the soak didn't catch first:

| Issue | Area | Status | Covered today? |
|---|---|---|---|
| #62334 | A failed `maintained_apps_auto_update` leaves the app hidden; DELETE returns 404, re-add returns 409 | open | No. No L1 test makes the cron fail after the app is added. |
| #61820 | GitOps can't add a pinned version that's already cached in another fleet | open | No |
| #59131 | GitOps label changes don't reach cached versions | open | Yes: `test_gitops_labels_reach_cached_versions` (failing, as expected) |
| #55140 | GitOps swap to a variant with the same bundle ID | closed | Yes: `test_gitops_swap_same_bundle_id` |
| #53475 | The cron re-downloads hashless apps | closed | Yes: `test_no_redownload_hashless` |

The GitOps gap is narrower than I first said: L1 has 10 GitOps tests. What it doesn't cover:
- applying several fleets at once;
- GitOps and the cron running against the same app at the same time;
- what GitOps does after a failed auto-update.

The auto-update gap is real. `test_hash_mismatch_error` and `test_download_failure_error` only fail the **add**, so no test makes the cron fail on an app that's already in use.

## Where the cron can fail (ee/server/service/maintained_apps_auto_update.go on main)

The fake origin can cause failures 1–4. Failure 5 is the #62334 one, and only the state around it can be set up.

1. Download: `downloading app installer` (L258). The origin returns 404 or 500, hangs, or sends a truncated body.
2. Hash: `mismatch in maintained app SHA256 hash` (L268).
3. Metadata: `extracting installer metadata` (L284). The origin serves a corrupt archive whose hash is correct.
4. Store or cache: `storing installer` / `caching new fleet-maintained app version` (L398/L423).
5. Promote: `setting active installer` (L162). `SetFleetMaintainedAppActiveInstaller` switches the active installer and re-points policies. #62334 failed here in 4 fleets at once ("getting active installer for patch policy", "re-pointing policies").

## Part A: L1 failed-auto-update tests (throwaway server, fake origin)

### Origin changes (`origin.py`)

The new `publish(...)` options:
- `status=<code>`
- `fail_first=<n>`: fail the first n GETs, then serve normally. This gives one fleet that fails and one that succeeds in the same pass.
- `truncate=<bytes>`
- `hang=<seconds>`
- `corrupt=True`: a broken zip, with the sha set to its real hash.

`hits()` already records GETs.

### The checks after every cron pass (`assert_fma_invariants(slug, fleets)`)

API checks, for each fleet:
- The title is in `GET /software/titles?fleet_id=` and has `software_package`.
- The catalog row (`/software/fleet_maintained_apps?fleet_id=`) has the same `software_title_id`. #62334 is a mismatch here: the catalog marks the app as added while the fleet's list doesn't have it.
- The active version is what was expected: unchanged after a failure, or the new one after recovery.
- The patch policy and any install automation point at this title.

Database checks (the throwaway gives `docker exec fleet-mysql-1`):
- Each (title, team) has exactly one active installer.
- No policy's `software_installer_id` points at a missing or inactive row.
- No cached versions are orphaned.

Recovery check, on a scratch fleet so the others stay intact:
- DELETE `/software/titles/:id/available_for_install` returns 200;
- re-add returns 200;
- reapplying the same fleet file with GitOps succeeds and changes nothing.

### Tests

| Test | Setup | Failure | Then |
|---|---|---|---|
| `test_autoupdate_download_fails_keeps_app` | App at 1.0 in 3 fleets, each with a patch policy; one fleet pinned to 1.0 | 1.1 published with 404, then 500, then hang | Checks hold, 1.0 stays active, no installer row for 1.1. Fix the origin, run the cron: 1.1 is promoted in the 2 unpinned fleets; the pinned fleet stays. |
| `test_autoupdate_hash_mismatch_keeps_app` | Same | 1.1 with a wrong sha (the Logi/foobar2000/ocenaudio situation) | Same checks, and the error is logged per fleet, not as one failure for the whole run. |
| `test_autoupdate_corrupt_installer_keeps_app` | Same | `corrupt=True` | Same checks. |
| `test_autoupdate_partial_failure_across_fleets` | Same | `fail_first=1` | One fleet is promoted and the others are not, and every fleet still passes the checks. The next pass catches up the rest. |
| `test_autoupdate_promote_vs_gitops_race` | App in 4 fleets with patch policies (#62334's setup) | None injected: run the cron while `fleetctl gitops` applies the same 4 fleets (one removes the app, one changes its pin), repeated 20 times | Checks hold after every round. This is the best chance of reproducing #62334's step-5 failure. Record how many rounds out of 20 broke a check. |
| `test_autoupdate_then_delete_and_readd` | After any failure above | None | DELETE, then re-add, then the cron, all return 200. A direct regression test for the 404/409 in #62334. |

## Part B: L1 GitOps additions

| Test | What it covers |
|---|---|
| `test_gitops_pinned_version_from_other_fleet` | #61820. Fleet A pins 1.0 while 1.1 is current. A GitOps file for fleet B adds the same app pinned to 1.0: it's expected to succeed without downloading again. |
| `test_gitops_multi_fleet_apply` | One `fleetctl gitops` with 3 fleet files, including the same FMA in all three, one pinned, one with labels. This is how customers run it. Checks that the downloads are shared and that the `hits()` count is 1. |
| `test_gitops_after_failed_autoupdate` | After the Part A failure tests, reapply the fleet files unchanged. #62334 reported "patch policy references a Fleet-maintained app that isn't added". |
| `test_gitops_remove_while_cached_versions` | Remove the FMA from a fleet that has cached versions and a pin, then add it back. |
| `test_gitops_real_variants` (nightly, no hosts) | Uses the real catalog instead of the fake origin: for each app family with variants (`@` slugs, e.g. zoom and zoom@government), apply with GitOps, swap to the variant, swap back. This catches catalog/GitOps problems that synthetic apps can't. Sample 10 per run, with the same deck rotation as `sample.py`. |

## Part C: L2 read-only checks on qa.fleetdm.com (fleet 65 only)

The real hourly cron already runs against the soak's resident apps, and real vendor drift (Logi Options+, foobar2000) makes it fail. Nothing is triggered and nothing is written:
- **After every watcher pass**, run the Part A API checks over every title in fleet 65: residents, and titles the harness added that are still present.
- **A check breaks:** record it under a new failure shape, **S7 FMA state** ("title, catalog and policies disagree"), with the title's JSON and the last cron run time, if `/api/latest/fleet/cron` or activities show one.
- **The app has an open SHA or download finding** (like Logi today): flag it, so its next auto-update failure is noticed as it happens instead of being missed.

## Not doing

- No GitOps on qa.fleetdm.com. A fleet file replaces the fleet's whole software and policy list, which would wipe the resident apps and their patch policies, and the instance is shared. If real-host GitOps is ever wanted, it needs its own fleet, and that's Brayan's call.
- No forced failures on qa.fleetdm.com: the catalog can't be pointed at the fake origin there.

## Cost and order

1. Origin options, and `assert_fma_invariants`, which is also useful in the current tests. About half a day.
2. The Part A tests. #62334 is open now, so `test_autoupdate_promote_vs_gitops_race` and `test_autoupdate_then_delete_and_readd` go first.
3. Part C checks: small, read-only, and they use the API calls L2 already makes.
4. Part B, with `test_gitops_real_variants` last, since it downloads real installers. Keep it to about 10 apps a night.

L1 runtime: the race test is the long one (20 rounds × cron + gitops); cap it at 15 min.
