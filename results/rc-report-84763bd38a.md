# RC regression report: 5.1.0-rc.2612151645 (84763bd38a)

Baseline: **5.0.0-rc.2612080136 (640c9bed79)** · app runs on the current build: 364 · compared on both builds: 122

**No regression suspects** in the Fleet build (passed on the baseline, or a new failure shape, failing now, same catalog). Bugs the baseline already had aren't listed: customers have those already.

**Already on the baseline on another host (1)**: the baseline showed the same failure for this app on another host with the same CPU; the baseline run on this host stopped earlier or got lucky. Not new in this build; they still go through triage.

| App | Path | Baseline showed it on | Findings now | Triaged as |
|---|---|---|---|---|
| microsoft-defender/darwin@865 | update_path | 860 | S6: upgrade to 101.26102.0009: the app wasn't open, but it's running after the update (#48638 shape) | **new** |

Fixed on this build (1): visual-studio-code/windows@863 (update_path)
