# First-run product acceptance

Status: **candidate — hosted execution and independent review outstanding**.

Scope authorised by the owner's request to proceed with the remaining homepage,
demonstration and GUI/CLI qualification priorities. This is a bounded test-only
increment based on `e35a6ab4320c38996c7008c83b2f4c8babea39b0`. It does not modify #121's documentation or
#122's security implementation.

## Acceptance

- Run the published fictional calendar import and `serve` commands with a fresh
  temporary data root outside the application source.
- Exercise the actual loopback server and the CLI console dispatcher. Both
  fictional calendar subjects must return source and revision-bearing matches;
  status, search, graph, empty session and queue results must agree.
- Verify token-free API access is refused, the initial console has execution
  disabled, and the server is stopped even on assertion failure. Do not emit
  its token, add live-account access, or modify user data.
- The existing Module acceptance workflow discovers the new test on Linux,
  macOS and Windows. Run the focused test
  `python -B -m unittest discover -s tests -p test_readme_first_run.py -v`
  and the existing full cross-module baseline on Python 3.15.2. Obtain
  independent exact-head review and all protected and applicable checks.
- Do not treat HTTP/CLI acceptance as rendered-browser, keyboard,
  screen-reader, device or WCAG qualification. Actual Playwright UI and
  accessibility checks and synthetic screenshots remain separate.

## Current evidence and limits

Source inspection confirmed the README example, synthetic fixture subjects,
actual parser, token-bound server, selected-search result structure and existing
matrix discovery. The existing integration test covers import/proposals and
another test covers selected manual-event API/CLI parity; neither exercises
this published first-run command sequence and its two subject queries together.

The connector session has Python 3.13.5 and no network-resolvable package source;
the workbench requires Python 3.15.2. No local runtime or hosted test pass is
claimed. Keep this change reviewable and held until qualification on the final
head, including receiving-main checks.

## Test repair and receiving-base reconciliation — 30 November 2026

The Linux [job 141360011706](https://github.com/edithatogo/aegisworkbench/actions/runs/46267293862/job/141360011706) failed on the per-request graph observation timestamp, not on stable evidence. The macOS [job 141360012522](https://github.com/edithatogo/aegisworkbench/actions/runs/46267293862/job/141360012522) failed earlier, at the existing startup deadline; Windows job 141360011970 also failed graph parity. The test now validates both UTC timestamps independently and compares every other field. A focused oracle regression uses the observed timestamp pair and refuses changed evidence, naive, malformed or non-UTC timestamps. A standalone equivalent oracle probe passed on local Python 3.13.5; this is not actual Workbench runtime acceptance.

Keep the real server command, 30-second startup deadline and all original checks. On startup failure, record elapsed time, process state, platform and stderr byte count without printing any raw stderr or private URL. The macOS root cause is not yet established; an earlier numeric-bind/DNS reproducer shows a possible mechanism, not actual macOS evidence. Do not relax the timeout or edit the shared server implementation in this test-only lane. Require actual current-head receipts on all three platforms.

Reconciled on receiving main `b5d00b7d5bd2441adab80e5a50f7814113011e62` while retaining the original test branch as first parent. Only the two first-run acceptance paths are changed relative to that main; preserve #129, #132 and #131 and the shared console owners. No full-suite or macOS pass claimed. Rollback: revert only this bounded repair; do not remove the accepted receiving history.
