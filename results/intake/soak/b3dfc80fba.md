## New build: 5.1.0-rc.2612232310 (b3dfc80fba)

Was 5.1.0-rc.2612182147 (40a33ae204) · branch `rc-minor-fleet-v5.1.0` · first seen 2026-12-28T19:16:14+00:00

**Range:** 12 commits, 15 PRs, 60 files — server 26, other 17, migrations 8, frontend 6, ee other 2, ee server 1

**⚠️ Harness contract: unexpected answers** — 24/27 probes pass

- ⚠️ `GET /scripts/results/intake-probe` — auth 403: forbidden
- ⚠️ `GET /software/install/{zero_uuid}/results` — auth 403: forbidden
- ⚠️ `POST /scripts/run` — auth 403: forbidden

**✅ Bundle new** — bundle-c1cd6114fff7f1d57671.js -> bundle-ba5ed158ec3418f0f429.js

RC gate for the soak apps: `results/rc-report-b3dfc80fba.md` after the canaries rerun.
PRs in range: #60049, #62276, #62300, #62570, #62625, #62640, #62649, #62650, #62651, #62653, #62655, #62681, #62720, #62721, #62751
