# RC regression report: 5.1.0-rc.2612232310 (b3dfc80fba)

Baseline: **5.1.0-rc.2612182147 (40a33ae204)** · app runs on the current build: 132 · compared on both builds: 63

**1 regression suspect** in the Fleet build (passed on the baseline, or a new failure shape, failing now, same catalog). Bugs the baseline already had aren't listed: customers have those already.

Canaries not yet run on this build: claude/darwin, claude/windows, docker-desktop/darwin, figma/darwin, firefox/darwin, firefox/windows, firefox@developer-edition/windows, firefox@nightly/windows, fleet-desktop/darwin, google-chrome/darwin, google-chrome/windows, microsoft-defender/darwin, onedrive/darwin, postman/darwin, postman/windows, santa/darwin, signal/darwin, signal/windows, teleport-suite/darwin, zoom/darwin, zoom/windows (the verdict isn't complete until they have).

| App | Path | Why | Retry | Findings now | Triaged as |
|---|---|---|---|---|---|
| hp-prime-virtual-calculator/windows@859 | lifecycle | passed on the baseline | — | leftover: the uninstall left 1 item the install created, still there 30 min later: key:HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{56DDDFB8-7F79-4480-89D5-25E1F52AB28F} | not a bug: {56DDDFB8-...} is NOT HP Prime's key, it's Apple Bonjour 3.1.0.1 (DisplayName Bonjour, Apple Inc., upgrade code {46AE3251-...}), the bundled shared Apple runtime; HP Prime itself is removed |

Next: check each against the baseline's code (is the failing step in Fleet's code or the app's manifest?). Catalog causes aren't release blockers: the catalog ships on its own.
