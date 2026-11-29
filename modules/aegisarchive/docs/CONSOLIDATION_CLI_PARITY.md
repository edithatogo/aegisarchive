# Consolidation and GUI to CLI acceptance

This is an evidence map and receiving contract, not a claim that migration or
GUI parity is complete. Baseline: public main
`46b642cd0b9c0d459f3f09292e02994c356d67e2` on 29 November 2026.
The update since the initial inspection merged privacy qualification PR #105;
the migration/module layout remains unchanged.

## Reconcile the migration before expanding it

[Issue #108](https://github.com/edithatogo/aegisarchive/issues/108) records the
selected one-repository, four-module direction. Its
[R11 receipt](https://github.com/edithatogo/aegisarchive/issues/108#issuecomment-7250129198)
explicitly describes a **local-only** multi-parent reconciliation commit,
`e09d437680e8e8c5843b6b10429eb9f8b5415cd3`. It reports 396 reachable commits,
zero gitlinks and preserved module trees, but no remote monorepo branch. Current
main still has the standalone layout. The recorded local checks do not become
receiving-head hosted acceptance. R10 is stale relative to that reconciliation.

| Option | Smallest workable disposition |
| --- | --- |
| Full merge | Retain the existing owner's exact-history R11 migration as the candidate. Do not reconstruct it as a source snapshot or start another migration. |
| Shared dependency | Keep external native/model providers independently pinned and qualified; their separate consumers and licences remain relevant. |
| Keep separate | Preserve module APIs, standalone launch/package contracts and distinct provider ownership until receiving qualification proves compatibility. |
| Retire a duplicate | Remove a duplicate implementation only after exact consumer parity and a reversible replacement are verified. Repository retirement is not authorized by this track. |

The benefit is shared maintenance/release orchestration where the owner has
already prepared a compatible module boundary. Costs remain exact-history
transfer, caller/package adaptation, CI/release ownership and platform proof.
Rollback must retain original heads and standalone source exports; use a
reversible integration point and verify the restored consumer launch/package
contracts before deleting any compatibility route.

Current distribution declares Apache-2.0 and no runtime dependencies, with
installed entrypoints `aegisarchive`, `aegisarchive-verify`, and
`aegisarchive-mcp`. Preserve the prefixed installed import names
`aegisarchive_cli` and `aegisarchive_mcp`, source layout and root launchers.
This licence does not establish rights for new external source, models, data or
private deployment material. Preserve individual provenance/notices and keep
private acquisition/acceptance outside the public repository.

## Action-level GUI to CLI map

Every GUI action must have an operable terminal route with equivalent
validation, authorization, state change and result. A Python library, HTTP/MCP
method or GUI test harness alone is insufficient. Each row needs the exact
command, flags, exit/output contract and action test before parity acceptance.
The statuses below describe inspected source, not executed GUI/CLI acceptance.

| GUI action | Existing terminal evidence | Remaining gap |
| --- | --- | --- |
| Select/load/customize a profile; edit seeds, domains, timing and blacklist | `python cli/aegis_cli.py --profile FILE` consumes JSON. | Profile list/create/edit/validate controls have no demonstrated product CLI. MCP validation alone does not close this row. |
| Start or cancel a capture | `python cli/aegis_cli.py --profile FILE --output-dir DIR --max-pages N --depth N --log-file FILE` | The GUI asks for confirmation/cancel. Require equivalent terminal confirmation/cancel or documented explicit batch consent, and test the same requested capture. Browser-route equivalence remains unproved. |
| Choose native/browser route and authorized robots override | GUI route/policy selectors exist in `web/index.html`. | The inspected capture parser has no equivalent flags. Retain authorization/policy and route-specific failure behavior. |
| Pause, resume, stop and finalize | GUI start/pause/stop controls exist. | Library job helpers do not provide terminal lifecycle actions. |
| Recover/stop a previous local session | GUI recovery control exists. | A terminal recovery/status action is not demonstrated. |
| Select/resume a saved capture; hide its recovery prompt | GUI saved-archive selection and recovery controls exist. | Command-level selection, resume and prompt-state behavior remain unproved. |
| Debug, diagnostic summary, coverage, audit CSV and diagnostic JSON export | Capture CLI provides `--log-file`. | That log does not cover each GUI action or report/export contract. |
| Locate a saved archive or export its raw WARC/CDX fallback | Capture CLI accepts `--output-dir`. The GUI export action either reports stored receipt paths or downloads raw WARC/CDX bytes. | Need saved-session selection and terminal location/raw-byte export parity for both GUI branches; capture output-directory selection alone is insufficient. |
| WARC.gz, CDXJ and WACZ export/verification | `python -m cli.export_mirror` has `warc-gzip`, `cdxj`, `verify-cdxj`, `wacz`, `verify-wacz`. | These existing commands do not replace audit/diagnostic exports. |
| Open/select/filter viewer records, navigate history and download selected record | `python -m cli.replay_serve ARCHIVE` starts replay. | Serving replay does not expose all terminal record selection, navigation and download actions. |
| Index saved archives | `python -m portable.archive_search_intake CATALOGUE ARCHIVES... --handling VALUE` | Preserve handling and citation provenance; test any future GUI using the same operation. |
| Search a saved catalogue | `python -m portable.document_search CATALOGUE QUERY`, with optional source/revision/kind/limit filters and explicit agentic mode | Existing terminal surface; receiving GUI controls must preserve eligibility and result semantics. |
| Help, theme, modal/preferences interaction | GUI controls exist. | Provide terminal help and preference/state interaction. Decide shared state semantics where current preferences live in browser storage. |
| Lifecycle handling, quarantine, retention, removal and safe export | Library operations are documented. | Do not claim CLI coverage from Python APIs. Any GUI for these actions requires actual commands with the same handling/approval semantics. |

Source anchors: [capture GUI](../web/index.html), [viewer](../web/viewer.html),
[capture parser](../cli/aegis_cli.py), [export parser](../cli/export_mirror.py),
[search](../portable/document_search.py), [intake](../portable/archive_search_intake.py),
[replay service](../cli/replay_serve.py), [packaging](../pyproject.toml).
Presentation-only actions may use terminal output/state operations, but they are
not silently excluded from the user's requirement. Unsupported platform actions
must produce an explicit outcome; a different backend is not parity evidence.

## Receiving gates and current owners

1. Existing migration owner transfers the exact reconciled history, checks
   ancestry/tree inventories and confirms R11 rather than stale R10.
2. Preserve the qualified privacy caller from merged
   [#105](https://github.com/edithatogo/aegisarchive/pull/105). Reconcile
   [#91](https://github.com/edithatogo/aegisarchive/pull/91),
   [#107](https://github.com/edithatogo/aegisarchive/pull/107) and
   [#109](https://github.com/edithatogo/aegisarchive/pull/109) with their owners.
   Provider-only green checks remain scoped to their actual tested heads.
3. Preserve required contexts, runtime/package/API contracts, licence notices
   and source provenance. Qualify release/source exports and rollback against
   the actual receiving head, including the measured-mirroring owner boundary.
4. Record actual CLI commands and action-level tests for every GUI control above.
   Keep parity open until all actions pass on their supported environments.
5. Run receiving protected checks plus applicable native/browser/sandbox/portable
   runtime/device acceptance, then independent review before owner integration.

First reversible step: the existing owner adopts this map as receiving
acceptance and assigns missing CLI actions within the current tracks. This
change imports no histories, alters no runtime/API/workflow and takes over no
migration or provider lane.
