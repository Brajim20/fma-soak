# L1 regressions vs the release — 2026-12-31

Baseline: **4.96.1 (a4b1328885)** (25/33 pass)
- **rc** 5.1.0-rc.2612232310 (b3dfc80fba): no regressions
- **main** main (37d93dbe43): **test_generate_gitops_roundtrip**

Each one passed on the release: a release blocker until shown otherwise (check the test isn't flaky by re-running the target, then find the commit with git bisect between the two revisions).
