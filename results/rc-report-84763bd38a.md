# RC regression report: 5.1.0-rc.2612151645 (84763bd38a)

Baseline: **5.0.0-rc.2612080136 (640c9bed79)** · app runs on the current build: 3596 · compared on both builds: 248

**No regression suspects** in the Fleet build (passed on the baseline, or a new failure shape, failing now, same catalog). Bugs the baseline already had aren't listed: customers have those already.

**Catalog changes (9)**: failing now, but the app's manifest or the vendor's installer changed between the two runs, so the build isn't the suspect. Not release blockers (the catalog ships on its own); they still go through triage.

| App | Path | What changed | Findings now | Triaged as |
|---|---|---|---|---|
| cursor/windows@859 | lifecycle | 3.33.34 -> 3.34.23 | S1: inventory never reported the app after install + refetch | **new** |
| cursor/windows@861 | lifecycle | 3.33.38 -> 3.34.23 | S1: inventory never reported the app after install + refetch | **new** |
| docker/windows@862 | lifecycle | 4.102.0 -> 4.103.0 | install: first install ended as failed_install<br>install: second install ended as failed_install | **new** |
| docker/windows@862 | update_path | same version, manifest changed (scripts, hash or queries) | S6: upgrade to 4.103.0 with the app open: the install over the open app ended as failed_install<br>install: upgrade over 4.102.0 ended as failed_install | already-filed #60282: install over an existing 4.102.0 fails with exit 3 with the app CLOSED too (861, 2026-12-11, no Docker processes before the install; qa-reports/2026-12-11/docker_closed_reinstall |
| google-chrome/darwin@865 | lifecycle | 159.0.8154.59 -> 159.0.8154.108 | leftover: the uninstall left 1 item the install created, still there 32 min later: /Library/LaunchDaemons/com.google.GoogleUpdater.wake.system.plist | by design: keystone/GoogleUpdater launchd items are in the cask's zap only (uninstall is just quit), and Fleet doesn't promise zap; 860's keystone.xpcservice plist also cleared on its own by 2026-11-2 |
| google-chrome/windows@861 | update_path | same version, manifest changed (scripts, hash or queries) | S4: pinned 157.0.8103.79, but the host has ['159.0.8154.59'] after installing it (#56873 shape)<br>S1: patched query passes with 157.0.8103.79 installed: the patch policy can't see this host is outdated | **new** |
| google-chrome/windows@862 | update_path | same version, manifest changed (scripts, hash or queries) | install: install of 159.0.8154.108 ended as failed_install; upgrade not tested | **new** |
| logi-options+/windows@859 | lifecycle | the vendor's installer no longer matches the manifest's hash | add: add failed 500: mismatch in maintained app SHA256 hash | **new** |
| ocenaudio/windows@859 | lifecycle | the vendor's installer no longer matches the manifest's hash | add: add failed 500: mismatch in maintained app SHA256 hash | filed #62017: catalog pins 3.22.3 / 819d3092... to an unversioned URL that now redirects to v3.22.4 (sha256 dfcd0d46...), so every add fails 500 'mismatch in maintained app SHA256 hash' (same class as |

**Already on the baseline on another host (1)**: the baseline showed the same failure for this app on another host with the same CPU; the baseline run on this host stopped earlier or got lucky. Not new in this build; they still go through triage.

| App | Path | Baseline showed it on | Findings now | Triaged as |
|---|---|---|---|---|
| microsoft-defender/darwin@865 | update_path | 860 | S6: upgrade to 101.26102.0009: the app wasn't open, but it's running after the update (#48638 shape) | **new** |

Fixed on this build (8): 1password/windows@864 (lifecycle), 3dxware-10/windows@861 (lifecycle), 3dxware-10/windows@862 (lifecycle), airparrot/windows@859 (lifecycle), kicad/windows@859 (lifecycle), lenovo-system-update/windows@862 (lifecycle), visual-studio-code/windows@863 (update_path), winlogbeat/windows@859 (lifecycle)
