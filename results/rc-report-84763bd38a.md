# RC regression report: 5.1.0-rc.2612151645 (84763bd38a)

Baseline: **5.0.0-rc.2612080136 (640c9bed79)** · app runs on the current build: 1018 · compared on both builds: 180

**1 regression suspect** in the Fleet build (passed on the baseline, or a new failure shape, failing now, same catalog). Bugs the baseline already had aren't listed: customers have those already.

| App | Path | Why | Retry | Findings now | Triaged as |
|---|---|---|---|---|---|
| docker/windows@862 | update_path | passed on the baseline | reproduced | S1: patched query passes with 4.101.0 installed: the patch policy can't see this host is outdated<br>install: install of 4.101.0 ended as failed_install; upgrade not tested | **new** |

Next: check each against the baseline's code (is the failing step in Fleet's code or the app's manifest?). Catalog causes aren't release blockers: the catalog ships on its own.

**Catalog changes (2)**: failing now, but the app's manifest or the vendor's installer changed between the two runs, so the build isn't the suspect. Not release blockers (the catalog ships on its own); they still go through triage.

| App | Path | What changed | Findings now | Triaged as |
|---|---|---|---|---|
| google-chrome/windows@861 | update_path | same version, manifest changed (scripts, hash or queries) | S4: pinned 157.0.8103.79, but the host has ['159.0.8154.59'] after installing it (#56873 shape)<br>S1: patched query passes with 157.0.8103.79 installed: the patch policy can't see this host is outdated | **new** |
| ocenaudio/windows@859 | lifecycle | the vendor's installer no longer matches the manifest's hash | add: add failed 500: mismatch in maintained app SHA256 hash | **new** |

**Already on the baseline on another host (1)**: the baseline showed the same failure for this app on another host with the same CPU; the baseline run on this host stopped earlier or got lucky. Not new in this build; they still go through triage.

| App | Path | Baseline showed it on | Findings now | Triaged as |
|---|---|---|---|---|
| microsoft-defender/darwin@865 | update_path | 860 | S6: upgrade to 101.26102.0009: the app wasn't open, but it's running after the update (#48638 shape) | **new** |

**This host only (1)**: the same app, path and catalog passes on other hosts with the same CPU on this build, so the host is the first suspect. A regression that only shows on some hosts lands here too: triage each before calling it the host.

| App | Path | Passes on | Findings now | Triaged as |
|---|---|---|---|---|
| 1password/darwin@865 | lifecycle | 860 | leftover: the uninstall left 1 item the install created, still there 54 min later: /Library/LaunchAgents/com.google.keystone.agent.plist | **new** |

Fixed on this build (3): airparrot/windows@859 (lifecycle), kicad/windows@859 (lifecycle), visual-studio-code/windows@863 (update_path)
