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
