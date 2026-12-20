# RC regression report: 5.1.0-rc.2612151645 (84763bd38a)

Baseline: **5.0.0-rc.2612080136 (640c9bed79)** · app runs on the current build: 5993 · compared on both builds: 318

**1 regression suspect** in the Fleet build (passed on the baseline, or a new failure shape, failing now, same catalog). Bugs the baseline already had aren't listed: customers have those already.

| App | Path | Why | Retry | Findings now | Triaged as |
|---|---|---|---|---|---|
| openvpn-connect/windows@862 | lifecycle | passed on the baseline | — | leftover: the uninstall left 1 item the install created, still there 37 min later: service:ovpn-dco<br>leftover: the uninstall left 1 item the install created, still there 171 min later: service:ovpn-dco | not a bug: ovpn-dco and tap_ovpnconnect are STOPPED, start DISABLED, DeleteFlag=1 on 859 (live 2026-12-04 ~23:45Z, no reboot since): removed at reboot, same as tailscale/cloudflare-warp/3dxware-10. Co |

Next: check each against the baseline's code (is the failing step in Fleet's code or the app's manifest?). Catalog causes aren't release blockers: the catalog ships on its own.

**Catalog changes (14)**: failing now, but the app's manifest or the vendor's installer changed between the two runs, so the build isn't the suspect. Not release blockers (the catalog ships on its own); they still go through triage.

| App | Path | What changed | Findings now | Triaged as |
|---|---|---|---|---|
| cursor/windows@859 | lifecycle | 3.33.34 -> 3.35.4 | S1: inventory never reported the app after install + refetch | filed #62398: catalog name and unique_identifier are 'Grok Build' (#60283) while the shipped build registers as 'Cursor', so installs never link to the FMA title; 859/861/862 on 2026-12-17 |
| cursor/windows@861 | lifecycle | 3.33.38 -> 3.35.4 | S1: inventory never reported the app after install + refetch | filed #62398: catalog name and unique_identifier are 'Grok Build' (#60283) while the shipped build registers as 'Cursor', so installs never link to the FMA title; 859/861/862 on 2026-12-17 |
| cursor/windows@862 | lifecycle | 3.33.34 -> 3.35.4 | S1: inventory never reported the app after install + refetch | filed #62398: catalog name and unique_identifier are 'Grok Build' (#60283) while the shipped build registers as 'Cursor', so installs never link to the FMA title; 859/861/862 on 2026-12-17 |
| docker/windows@862 | lifecycle | 4.102.0 -> 4.103.0 | install: first install ended as failed_install<br>install: second install ended as failed_install | **new** |
| docker/windows@862 | update_path | same version, manifest changed (scripts, hash or queries) | S6: upgrade to 4.103.0 with the app open: the install over the open app ended as failed_install<br>install: upgrade over 4.102.0 ended as failed_install | already-filed #60282: install over an existing 4.102.0 fails with exit 3 with the app CLOSED too (861, 2026-12-11, no Docker processes before the install; qa-reports/2026-12-11/docker_closed_reinstall |
| figma/windows@861 | lifecycle | 126.13.5 -> 126.13.7 | S1: inventory also lists 126.11.9 at unknown path beside 126.13.7: Fleet offers an update on an up-to-date host (#61840 shape) | already-filed #58659: host 861 has 'Figma Agent' 126.11.9 (publisher Figma, Inc.), which the 'Figma ' name-prefix match moves onto the Figma title, so Fleet lists Figma as installed before the harness |
| figma/windows@863 | lifecycle | 126.13.5 -> 126.13.7 | S3: before it was installed, Fleet lists it as installed ['126.13.7']: another app's inventory matches this title (#51299 shape) | arch policy: x64 FMA on a Windows on ARM host (emulation or the installer's own arch check); not filed unless it also fails on an x64 host |
| foobar2000/windows@859 | lifecycle | the vendor's installer no longer matches the manifest's hash | add: add failed 500: mismatch in maintained app SHA256 hash | upstream: foobar2000 replaced foobar2000-x64_v2.26.4.exe on 2026-12-15 (live sha256 457347f6...), winget re-hashed on 2026-12-18 (winget-pkgs #510259); the catalog fix is in nightly PR #62383. Comes b |
| foobar2000/windows@861 | lifecycle | the vendor's installer no longer matches the manifest's hash | add: add failed 500: mismatch in maintained app SHA256 hash | upstream: foobar2000 replaced foobar2000-x64_v2.26.4.exe on 2026-12-15 (live sha256 457347f6...), winget re-hashed on 2026-12-18 (winget-pkgs #510259); the catalog fix is in nightly PR #62383. Comes b |
| foobar2000/windows@862 | lifecycle | the vendor's installer no longer matches the manifest's hash | add: add failed 500: mismatch in maintained app SHA256 hash | upstream: foobar2000 replaced foobar2000-x64_v2.26.4.exe on 2026-12-15 (live sha256 457347f6...), winget re-hashed on 2026-12-18 (winget-pkgs #510259); the catalog fix is in nightly PR #62383. Comes b |
| google-chrome/darwin@865 | lifecycle | 159.0.8154.59 -> 159.0.8154.113 | leftover: the uninstall left 1 item the install created, still there 31 min later: /Library/LaunchDaemons/com.google.GoogleUpdater.wake.system.plist | by design: keystone/GoogleUpdater launchd items are in the cask's zap only (uninstall is just quit), and Fleet doesn't promise zap; 860's keystone.xpcservice plist also cleared on its own by 2026-11-2 |
| google-chrome/windows@862 | update_path | same version, manifest changed (scripts, hash or queries) | install: install of 159.0.8154.108 ended as failed_install; upgrade not tested | **new** |
| logi-options+/windows@859 | lifecycle | the vendor's installer no longer matches the manifest's hash | add: add failed 500: mismatch in maintained app SHA256 hash | filed #62399: the add fails 500 'mismatch in maintained app SHA256 hash' again at 3.0.1033036 (the version #60950 was fixed to); 859 and 861 2/2 on 2026-12-18 |
| ocenaudio/windows@859 | lifecycle | the vendor's installer no longer matches the manifest's hash | add: add failed 500: mismatch in maintained app SHA256 hash | filed #62017: catalog pins 3.22.3 / 819d3092... to an unversioned URL that now redirects to v3.22.4 (sha256 dfcd0d46...), so every add fails 500 'mismatch in maintained app SHA256 hash' (same class as |

**Changed on the same build (2)**: passed on this build first, failing since, so the build isn't what changed (the host, the vendor or timing did). Not release blockers; they still go through triage.

| App | Path | Last pass on this build | Findings now | Triaged as |
|---|---|---|---|---|
| microsoft-defender/darwin@865 | update_path | 2026-12-18T09:44 | S6: upgrade to 101.26102.0009: the app wasn't open, but it's running after the update (#48638 shape) | **new** |
| teleport-suite/darwin@865 | lifecycle | 2026-12-18T22:44 | leftover: the uninstall left 1 item the install created, still there 32 min later: /Library/LaunchAgents/com.google.keystone.agent.plist<br>leftover: the uninstall left 1 item the install created, still there 211 min later: /Library/LaunchAgents/com.google.keystone.agent.plist | **new** |

Fixed on this build (17): 1password/windows@864 (lifecycle), 3dxware-10/windows@861 (lifecycle), 3dxware-10/windows@862 (lifecycle), aegisub/windows@862 (lifecycle), airparrot/windows@859 (lifecycle), anydesk/windows@862 (lifecycle), aptakube/windows@629 (transition), brave-browser/windows@859 (lifecycle), chatgpt/darwin@865 (lifecycle), dbeaverlite/windows@862 (lifecycle), dbeaverultimate/windows@862 (lifecycle), google-chrome/windows@859 (update_path), kicad/windows@859 (lifecycle), lenovo-system-update/windows@862 (lifecycle), minikube/windows@862 (lifecycle), visual-studio-code/windows@863 (update_path), winlogbeat/windows@859 (lifecycle)
