# RC regression report: 5.0.0-rc.2612080136 (640c9bed79)

Baseline: **5.0.0-rc.2612071407 (150066a959)** · app runs on the current build: 1190 · compared on both builds: 150

**1 regression suspect** in the Fleet build (passed on the baseline, or a new failure shape, failing now, same catalog). Bugs the baseline already had aren't listed: customers have those already.

| App | Path | Why | Retry | Findings now | Triaged as |
|---|---|---|---|---|---|
| mongodb-database-tools/windows@861 | lifecycle | passed on the baseline | reproduced | S1: inventory never reported the app after install + refetch | **new** |

Next: check each against the baseline's code (is the failing step in Fleet's code or the app's manifest?). Catalog causes aren't release blockers: the catalog ships on its own.

**Catalog changes (4)**: failing now, but the app's manifest or the vendor's installer changed between the two runs, so the build isn't the suspect. Not release blockers (the catalog ships on its own); they still go through triage.

| App | Path | What changed | Findings now | Triaged as |
|---|---|---|---|---|
| netlogo/windows@862 | lifecycle | same version, manifest changed (scripts, hash or queries) | S1: inventory shows ['1.0.0.0'] after installing 7.0.4; the patch query passes, so only the version Fleet displays is behind | **new** |
| sql-server-management-studio/windows@859 | lifecycle | 22.12.1 -> 22.13.0 | leftover: the uninstall left 3 items the install created, still there 34 min later: key:HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{24486C0E-319F-4DF7-A234-5F6B153E4846}, key:HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{B3040AC3-4248-4745-83E9-D | **new** |
| visual-studio-code/windows@863 | lifecycle | 1.149.0 -> 1.149.1 | install: first install ended as failed_install<br>install: second install ended as failed_install | arch policy: x64 FMA on a Windows on ARM host (emulation or the installer's own arch check); not filed unless it also fails on an x64 host; arch policy: x64 FMA on a Windows on ARM host (emulation or  |
| wechat/darwin@860 | lifecycle | same version, manifest changed (scripts, hash or queries) | add: add failed 504: error code: 504
 | **new** |

**Already on the baseline on another host (1)**: the baseline showed the same failure for this app on another host with the same CPU; the baseline run on this host stopped earlier or got lucky. Not new in this build; they still go through triage.

| App | Path | Baseline showed it on | Findings now | Triaged as |
|---|---|---|---|---|
| microsoft-defender/darwin@860 | update_path | 865 | S6: upgrade to 101.26102.0009: the app wasn't open, but it's running after the update (#48638 shape) | **new** |

Fixed on this build (15): amazon-workspaces/darwin@865 (lifecycle), another-redis-desktop-manager/windows@859 (lifecycle), antigravity-ide/windows@859 (lifecycle), dottrace/windows@861 (lifecycle), elgato-camera-hub/windows@861 (lifecycle), endnote/windows@861 (lifecycle), glpi-agent/windows@862 (lifecycle), libreoffice-arm64/windows@863 (lifecycle), mozilla-vpn/windows@862 (lifecycle), new-relic-infrastructure-agent/windows@861 (lifecycle), preform/windows@859 (lifecycle), pritunl/darwin@865 (lifecycle), sql-server-management-studio/windows@861 (lifecycle), sql-server-management-studio/windows@862 (lifecycle), tailscale/windows@859 (lifecycle)
