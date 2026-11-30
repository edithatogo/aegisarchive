# R11 — reconcile parallel local development histories

**Historical reconciliation record.** The exact-history candidate was received in [PR #114](https://github.com/edithatogo/aegisworkbench/pull/114) at merge `487b3eda7d9202eec3db552230309f8c4a55daf1`. The old candidate publication hold below is superseded by that receipt, not by blanket provider or release acceptance. See [current delivery plan](../conductor/plan.md), [verification](../conductor/verification.md) and the appended receiving disposition in [reconciliation-r11.json](../conductor/reconciliation-r11.json). Preserve the historical evidence and do not repeat the migration.

Scope: the owner requested continuation in the existing repository, with no new sibling repositories, no gitlinks and no alteration of other active PRs. R10 is the receiving baseline; the earlier R7 single-remote candidate contains a parallel offline lifecycle and native-receiver lane that R10 did not import. Merely publishing R10 would lose those fixes.

## Exact inputs and decisions

- R10 receiving candidate: `b0b89890f11da38b8edeed16e140bb4db8a05527`.
- Parallel R7 parent candidate: `62e7260f023394e3ae619108d3af8f35c37c5d96` (original parent `bc73caaa01d4cef9e512ec8e4b17a2cad53ba44d`).
- R7 Knowledge `b2805a461bc384f68f7d473c7a694c7f11bffeaa`: three-way reconcile from the common module ancestor `848686f6fd0ce91143ee5a8e6309e2a425a07f25`. Preserve the later shared encoder, incremental vector transaction and stale-scope refusal from R10; restore the offline lifecycle, read-only CLI, authoritative health and equal-budget evaluator from R7.
- R7 Motion `ed081cc25fc276d1e37afd88bd2d35a68612c886`: restore exact tracked tree because the R10 Motion import is its ancestor. Preserve exact source and runner qualified by PR #107.
- R7 Forge `efd73268a5966fdbd1488977dbb60567afd8d876`: retain the R10 Forge tree because its newer owner-module validation and timed workflow contract subsume the earlier receipt checks. Preserve the earlier commit as ancestry, not a wholesale tree replacement.
- Archive tree unchanged. Preserve R10's relocated workflow definitions; add the R7 native receiving workflow at root, updated for ordinary tracked trees (no submodule checkout). It must run the actual committed Motion receiving test, not succeed via a missing-module fallback.
- Parent retains R10 shared search, graph, evaluation, interface and Forge workflows. Reuse the structured health-result receiver from R7 and import the relevant dispatch regression. Preserve exact R7 parent and module histories as additional merge parents. This is a new reconciliation commit, not a recreation of an original commit or a claim that every historic prototype has been requalified.

## Qualification boundary

Red on the R10 code: eight Knowledge lifecycle/evaluation regressions failed or errored; Motion failed both provider receiving tests (nine failed subtests and one error). Parent suppressed structured authoritative-health evidence before the receiving fix. Green: Knowledge 29 tests, Motion 10 tests, Forge 11 tests; all passed in Linux/Python 3.13.5. The focused parent health regression passed after correction. Actual parent and archive acceptance and source packaging results are recorded separately.

The exact three R7 Motion files were independently checksum-verified and exercised with the pinned native Mailweft/Rust4PM binaries on [PR #107, head d0163d3](https://github.com/edithatogo/aegisarchive/actions/runs/46215466983); five upstream interop tests, 11 Motion events and five objects, altered-source refusal and deterministic replay passed. This is reusable exact-source evidence, not a passing run of the R11 monorepo workflow or device acceptance. [PR #109](https://github.com/edithatogo/aegisarchive/pull/109) separately qualifies bounded Dapane/Kairos fixtures and reports BGE/Scout results. Scout promotion remains held at zero exact matches on six fictional tasks.

Offline policy is restored: no live Graph/Gmail/Google Calendar transport or credential consumption, no new providers. Existing synthetic response helpers and admissible local imports remain. Do not enable cloud integration or implement an OAuth/MCP broker until a separately authorised provider need exists. Source withdrawal removes eligibility but is not physical erasure. The retrieval comparator remains a seven-query fictional holdout, not scientific or general model qualification.

## Publication and owner gates

Keep the candidate unmerged. Read [PUBLISHING.md](PUBLISHING.md) and [issue #108](https://github.com/edithatogo/aegisarchive/issues/108). Authenticated Git pack transfer is still required to preserve the exact histories. Do not replace the original histories with API-created commits or publish a second copy of the Motion qualification snapshot as production code. Coordinate #91/#105, #107/#109 and measured-mirroring ownership before independent receiving review. Do not alter their branches or any ruleset. The native and existing 14 required check identities must pass on the receiving head before non-squash integration. Native process discovery/conformance, neural quality, standard-user target and sandbox gates, and release are still outstanding.
