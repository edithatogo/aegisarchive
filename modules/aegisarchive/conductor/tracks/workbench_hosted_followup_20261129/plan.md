# Plan

- [ ] T1 Run isolated hosted qualification (AC1, AC2).
  - **Files**: `.github/workflows/workbench-remaining-qualification.yml`, `tests/fixtures/workbench-qualification/neural_smoke.py`, `tests/fixtures/workbench-qualification/cohort.json`.
  - **Change**: pinned native provider builds and exact synthetic oracles; reuse the existing model lock and adapters.
  - **Verify**: inspect actual exact-head job logs and artifact receipts.
  - **Done when**: all jobs terminal with actual execution and report coverage assessed; retain failures and hold unqualified claims.
  - **Do not**: merge the draft or change existing PRs, main, protection, credentials or runtime requirements. No production qualification claim.
