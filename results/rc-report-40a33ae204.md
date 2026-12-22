# RC regression report: 5.1.0-rc.2612182147 (40a33ae204)

Baseline: **5.1.0-rc.2612151645 (84763bd38a)** · app runs on the current build: 151 · compared on both builds: 86

**1 regression suspect** in the Fleet build (passed on the baseline, or a new failure shape, failing now, same catalog). Bugs the baseline already had aren't listed: customers have those already.

| App | Path | Why | Retry | Findings now | Triaged as |
|---|---|---|---|---|---|
| zoom/darwin@865 | update_path | new failure shape install | reproduced | install: install of 7.2.2.88465 ended as not_run (no new install result; status was installed); upgrade not tested | filed #59238 (open): pinning a version turns Self-service off and setting Latest turns it back on; known, stops matching when #59238 closes as fixed |

Next: check each against the baseline's code (is the failing step in Fleet's code or the app's manifest?). Catalog causes aren't release blockers: the catalog ships on its own.

Fixed on this build (7): crystaldiskmark/windows@861 (lifecycle), cursor/windows@861 (lifecycle), docker/windows@862 (update_path), google-chrome/windows@862 (update_path), hp-prime-virtual-calculator/windows@859 (lifecycle), openvpn-connect/windows@862 (lifecycle), zoom/windows@863 (update_path)
