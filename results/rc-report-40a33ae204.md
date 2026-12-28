# RC regression report: 5.1.0-rc.2612182147 (40a33ae204)

Baseline: **5.1.0-rc.2612151645 (84763bd38a)** · app runs on the current build: 3048 · compared on both builds: 702

**4 regression suspects** in the Fleet build (passed on the baseline, or a new failure shape, failing now, same catalog). Bugs the baseline already had aren't listed: customers have those already.

| App | Path | Why | Retry | Findings now | Triaged as |
|---|---|---|---|---|---|
| chrome-remote-desktop-host/darwin@865 | lifecycle | passed on the baseline | — | leftover: the uninstall left 3 items the install created, still there 30 min later: /Library/LaunchAgents/com.google.keystone.agent.plist, /Library/LaunchAgents/com.google.keystone.xpcservice.plist, /Library/LaunchDaemons/com.google.keystone.daemon.plist | not a bug: Keystone/GoogleUpdater launchd items self-clear (860: 3 keystone items gone in 38 min 2026-11-30; GoogleUpdater.wake gone within ~2.6 h on 1974); only reported on pool runners, which skip t |
| paint-dot-net-arm64/windows@863 | lifecycle | passed on the baseline | reproduced | S1: inventory never reported the app after install + refetch | **new** |
| paint-dot-net/windows@861 | lifecycle | passed on the baseline | reproduced | S1: inventory never reported the app after install + refetch | **new** |
| sublime-text/windows@862 | lifecycle | new failure shape S1 | reproduced | S1: inventory shows [''] after installing 4.2.1.5; the patch query passes, so only the version Fleet displays is behind | **new** |

Next: check each against the baseline's code (is the failing step in Fleet's code or the app's manifest?). Catalog causes aren't release blockers: the catalog ships on its own.

**Catalog changes (4)**: failing now, but the app's manifest or the vendor's installer changed between the two runs, so the build isn't the suspect. Not release blockers (the catalog ships on its own); they still go through triage.

| App | Path | What changed | Findings now | Triaged as |
|---|---|---|---|---|
| brave-browser/windows@861 | lifecycle | 159.1.101.67 -> 159.1.101.68 | leftover: the uninstall left 2 items the install created, still there 34 min later: task:\BraveSoftwareUpdateTaskUserS-1-5-21-931869457-683489797-4032596054-1000Core{8BA1B6DD-3846-4B85-8B3A-B375694D2580}, task:\BraveSoftwareUpdateTaskUserS-1-5-21-931869457-683489797-4032596054-1000UA{3F32086D-4AFE-4 | **new** |
| brave-browser/windows@862 | lifecycle | 159.1.101.67 -> 159.1.101.68 | leftover: the uninstall left 2 items the install created, still there 33 min later: task:\BraveSoftwareUpdateTaskUserS-1-5-21-317055473-2139834807-2198717243-1000Core{F57A6B7C-4D13-4568-9037-CB3525CC6691}, task:\BraveSoftwareUpdateTaskUserS-1-5-21-317055473-2139834807-2198717243-1000UA{2651AE53-4723 | **new** |
| megasync/windows@862 | lifecycle | the vendor's installer no longer matches the manifest's hash | add: add failed 500: mismatch in maintained app SHA256 hash | filed #62806: mega.nz/MEGAsyncSetup64.exe now serves 7.0.1 (970ea138...), catalog frozen at 7.0.0.3 (06d223da...) by #61550; winget 7.0.1.0 has the right hash, so unfreeze |
| sql-server-management-studio/windows@862 | lifecycle | 22.13.0 -> 22.13.2 | leftover: the uninstall left 1 item the install created, still there 32 min later: key:HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{B8F87A96-2998-43A5-93BC-379FF776784F}<br>leftover: the uninstall left 1 item the install created, still there 177 min later: key:HKEY_LOCAL_M | not a bug (self-clearing): the SSMS 22 Uninstall key left after the exit-0 uninstall clears later on its own. 859's {3BDB4B75-...} (last SSMS uninstall 14:51Z 2026-12-15, no SSMS activity since) was g |

**Changed on the same build (3)**: passed on this build first, failing since, so the build isn't what changed (the host, the vendor or timing did). Not release blockers; they still go through triage.

| App | Path | Last pass on this build | Findings now | Triaged as |
|---|---|---|---|---|
| 010-editor/darwin@865 | update_path | 2026-12-24T00:07 | S4: self-service changed by pinning (#59238): True -> False | filed #59238 (open): pinning a version turns Self-service off and setting Latest turns it back on; known, stops matching when #59238 closes as fixed |
| google-chrome/darwin@865 | lifecycle | 2026-12-26T21:15 | leftover: the uninstall left 1 item the install created, still there 33 min later: /Library/LaunchDaemons/com.google.GoogleUpdater.wake.system.plist | by design: keystone/GoogleUpdater launchd items are in the cask's zap only (uninstall is just quit), and Fleet doesn't promise zap; 860's keystone.xpcservice plist also cleared on its own by 2026-11-2 |
| microsoft-defender/darwin@865 | update_path | 2026-12-26T09:54 | S6: upgrade to 101.26102.0009: the app wasn't open, but it's running after the update (#48638 shape) | **new** |

**Already on the baseline on another host (1)**: the baseline showed the same failure for this app on another host with the same CPU; the baseline run on this host stopped earlier or got lucky. Not new in this build; they still go through triage.

| App | Path | Baseline showed it on | Findings now | Triaged as |
|---|---|---|---|---|
| adobe-creative-cloud/windows@861 | lifecycle | 862 | leftover: the uninstall left 1 item the install created, still there 43 min later: dir:C:\Program Files\Adobe | not a bug (empty-dir rule): C:\Program Files\Adobe is left empty (0 files, 0 subfolders) after the uninstall; no Adobe uninstall entries or services. Live 2026-12-25: empty on 862 (exec 92a48af2), gon |

**This host only (2)**: the same app, path and catalog passes on other hosts with the same CPU on this build, so the host is the first suspect. A regression that only shows on some hosts lands here too: triage each before calling it the host.

| App | Path | Passes on | Findings now | Triaged as |
|---|---|---|---|---|
| cheetah3d/darwin@865 | lifecycle | 2588 | install: first install ended as failed_install<br>install: second install ended as failed_install | environment (likely a bad download on our side): 4 installs on 865/860 between 19:20 and 19:40 on 2026-12-25 failed 'hdiutil: attach failed - image not recognized', from two fresh adds of the same no_ |
| elgato-camera-hub/windows@859 | lifecycle | 861, 862 | leftover: the uninstall left 4 items the install created, still there 32 min later: dir:C:\Program Files (x86)\Bonjour, dir:C:\Program Files\Bonjour, key:HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{6E3610B2-430D-4EB0-81E3-2B57E8B9DE8D} and 1 more<br>leftover: the uninstal | **new** |

Fixed on this build (26): 3dxware-10/windows@859 (lifecycle), activitywatch/windows@861 (lifecycle), airtame/windows@862 (lifecycle), box-tools/windows@859 (lifecycle), coder-desktop-arm64/windows@863 (lifecycle), creative-force-triad/windows@862 (lifecycle), crystaldiskmark/windows@861 (lifecycle), cube-browser/windows@859 (lifecycle), cursor-arm64/windows@863 (lifecycle), cursor/windows@859 (lifecycle), cursor/windows@861 (lifecycle), cursor/windows@862 (lifecycle), dell-optimizer/windows@862 (lifecycle), docker/windows@862 (update_path), garmin-basecamp/windows@859 (lifecycle), google-chrome/windows@862 (update_path), gpg4win/windows@859 (lifecycle), hp-prime-virtual-calculator/windows@859 (lifecycle), isobuster/windows@862 (lifecycle), openvpn-connect/windows@862 (lifecycle), plantronics-hub/windows@862 (lifecycle), prisma-browser-arm64/windows@863 (lifecycle), yubico-yubikey-manager/windows@862 (lifecycle), zoom-vdi-universal-plugin-arm64/windows@864 (lifecycle), zoom/darwin@865 (update_path), zoom/windows@863 (update_path)
