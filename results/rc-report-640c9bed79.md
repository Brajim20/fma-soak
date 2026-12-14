# RC regression report: 5.0.0-rc.2612080136 (640c9bed79)

Baseline: **5.0.0-rc.2612071407 (150066a959)** · app runs on the current build: 1749 · compared on both builds: 262

**2 regression suspects** in the Fleet build (passed on the baseline, or a new failure shape, failing now, same catalog). Bugs the baseline already had aren't listed: customers have those already.

| App | Path | Why | Retry | Findings now | Triaged as |
|---|---|---|---|---|---|
| microsoft-dotnet-sdk-10/windows@862 | lifecycle | new failure shape install | reproduced | install: second install ended as None | upgrade_code title link gap; covered by open #50077; upgrade_code title link gap; covered by open #50077 |
| mongodb-database-tools/windows@861 | lifecycle | passed on the baseline | reproduced | S1: inventory never reported the app after install + refetch | already filed #58861: the host reports 'MongoDB Tools 100' with an empty upgrade_code, so inventory lands on a second same-named 'MongoDB Database Tools' title (live install on 859 2026-12-12); commen |

Next: check each against the baseline's code (is the failing step in Fleet's code or the app's manifest?). Catalog causes aren't release blockers: the catalog ships on its own.

**Catalog changes (5)**: failing now, but the app's manifest or the vendor's installer changed between the two runs, so the build isn't the suspect. Not release blockers (the catalog ships on its own); they still go through triage.

| App | Path | What changed | Findings now | Triaged as |
|---|---|---|---|---|
| brave-browser/windows@859 | lifecycle | 158.1.100.62 -> 159.1.101.63 | leftover: the uninstall left 2 items the install created, still there 37 min later: task:\BraveSoftwareUpdateTaskUserS-1-5-21-1583507874-718133821-835641035-1000Core{D571459A-2A7F-4C12-9BCA-87AF012B8CBA}, task:\BraveSoftwareUpdateTaskUserS-1-5-21-1583507874-718133821-835641035-1000UA{A3A33229-BB18-4 | not a bug: BraveSoftwareUpdateTaskUser*Core/UA (Brave's Omaha updater) self-cleaned, just slower than the 30-min recheck; live scheduled_tasks on 859 2026-12-04 ~13:40Z returned none. Cleared on 861/8 |
| brave-browser/windows@861 | lifecycle | 158.1.100.62 -> 159.1.101.63 | leftover: the uninstall left 2 items the install created, still there 33 min later: task:\BraveSoftwareUpdateTaskUserS-1-5-21-931869457-683489797-4032596054-1000Core{BD27F0AF-9874-4154-839B-6FBBE3021474}, task:\BraveSoftwareUpdateTaskUserS-1-5-21-931869457-683489797-4032596054-1000UA{77720D92-8D21-4 | **new** |
| netlogo/windows@862 | lifecycle | same version, manifest changed (scripts, hash or queries) | S1: inventory shows ['1.0.0.0'] after installing 7.0.4; the patch query passes, so only the version Fleet displays is behind | already filed, two parts (live install on 859 2026-12-14, build 640c9bed79): (1) the real 'NetLogo 7.0.4' programs row (CCL, upgrade code {98295B62-...}) lands on its own title because the manifest ha |
| sql-server-management-studio/windows@859 | lifecycle | 22.12.1 -> 22.13.0 | leftover: the uninstall left 3 items the install created, still there 34 min later: key:HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{24486C0E-319F-4DF7-A234-5F6B153E4846}, key:HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{B3040AC3-4248-4745-83E9-D | **new** |
| visual-studio-code/windows@863 | lifecycle | 1.149.0 -> 1.149.1 | install: first install ended as failed_install<br>install: second install ended as failed_install | arch policy: x64 FMA on a Windows on ARM host (emulation or the installer's own arch check); not filed unless it also fails on an x64 host; arch policy: x64 FMA on a Windows on ARM host (emulation or  |

**Already on the baseline on another host (1)**: the baseline showed the same failure for this app on another host with the same CPU; the baseline run on this host stopped earlier or got lucky. Not new in this build; they still go through triage.

| App | Path | Baseline showed it on | Findings now | Triaged as |
|---|---|---|---|---|
| microsoft-defender/darwin@860 | update_path | 865 | S6: upgrade to 101.26102.0009: the app wasn't open, but it's running after the update (#48638 shape) | **new** |

**This host only (1)**: the same app, path and catalog passes on other hosts with the same CPU on this build, so the host is the first suspect. A regression that only shows on some hosts lands here too: triage each before calling it the host.

| App | Path | Passes on | Findings now | Triaged as |
|---|---|---|---|---|
| blender/windows@859 | lifecycle | 861, 862 | add: add failed 409: Conflict: Couldn't add software. Only one of Blender (ARM64) or Blender can be added to the same fleet. | **new** |

Fixed on this build (23): amazon-workspaces/darwin@865 (lifecycle), another-redis-desktop-manager/windows@859 (lifecycle), another-redis-desktop-manager/windows@861 (lifecycle), antigravity-ide/windows@859 (lifecycle), dottrace/windows@861 (lifecycle), dropbox-arm64/windows@864 (lifecycle), elgato-camera-hub/windows@861 (lifecycle), endnote/windows@861 (lifecycle), glpi-agent/windows@862 (lifecycle), headlamp/windows@859 (lifecycle), libreoffice-arm64/windows@863 (lifecycle), mozilla-vpn/windows@862 (lifecycle), new-relic-infrastructure-agent/windows@859 (lifecycle), new-relic-infrastructure-agent/windows@861 (lifecycle), preform/windows@859 (lifecycle), prisma-browser-arm64/windows@863 (lifecycle), pritunl/darwin@865 (lifecycle), sonicwall-netextender-arm64/windows@864 (lifecycle), sql-server-management-studio/windows@861 (lifecycle), sql-server-management-studio/windows@862 (lifecycle), tailscale-arm64/windows@864 (lifecycle), tailscale/windows@859 (lifecycle), zoom-vdi-universal-plugin-arm64/windows@864 (lifecycle)
