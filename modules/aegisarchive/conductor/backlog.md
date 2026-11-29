# Implementation Backlog

Select work using `conductor/implementation_contract.md`. Columns: `priority` (P0 highest), `track_id`, `task` (first implementable checkbox id), `status`, `owner`, `blocked_by`.

`grep -E '^\| *P[0-3] ' conductor/backlog.md` lists candidate rows in file order. Pick the first row with `status` `open` or `in_progress` whose `blocked_by` is `-` or already ticked.

`cli/launch.py` is owned by `portable_station_hardening_20260905` (token auth, Host check, no CORS, `--verify`, `--idle-timeout`). It remains read-only to other tracks; its narrowly reopened T9 completed the DNS-independent loopback startup repair. Never edit another track's directory. Never edit `.github/workflows/ci.yml`.

Task ids are the first implementable checkbox in each `plan.md` (`T1`, `W1`, `S1`, `C1`, or `T0`). Remaining tasks stay in that plan; do not skip ahead.

Archived tracks in `conductor/tracks.md` are `done` here. Hosted G1 work already recorded as satisfied on those packs is not a selectable blocker. Deployment-specific acquisition and acceptance belong outside this repository.

## Approved

| priority | track_id | task | status | owner | blocked_by |
| --- | --- | --- | --- | --- | --- |
| P1 | module_composition_20261128 | T4 | blocked | root | - |
| P0 | repository_health_20261127 | T1 | done | codex | - |
| P0 | workflow_reconciliation_20261127 | T3 | done | codex | - |
| P0 | workflow_reconciliation_20261127 | T4 | blocked | codex | - |
| P0 | workflow_reconciliation_20261127 | T6 | done | codex | - |
| P0 | portable_station_hardening_20260905 | T9 | done | codex | - |
| P0 | progressive_debug_20260911 | T1 | done | - | - |
| P0 | windows_network_route_20260911 | T1 | done | - | - |
| P0 | usb_capture_storage_20260911 | T1 | done | - | - |
| P0 | windows_usb_runtime_20260910 | T1 | done | - | - |
| P0 | capture_diagnostics_20260909 | T1 | done | - | - |
| P0 | browser_capture_acceptance_20260908 | T3 | done | - | - |
| P0 | mirror_capture_20260906 | T7 | done | - | - |
| P0 | offline_navigation_20260906 | T8 | done | - | mirror_capture_20260906/T7 |
| P1 | authenticated_acquisition_20260906 | T1 | done | - | mirror_capture_20260906/T7, crawl_controls_reports_20260906/T7 |
| P1 | mirror_resume_20260906 | T1 | done | - | mirror_capture_20260906/T7, authenticated_acquisition_20260906/T7 |
| P0 | mirroring_platform_acceptance_20260906 | T8 | done | codex | - |
| P1 | crawl_controls_reports_20260906 | T7 | done | - | mirror_capture_20260906/T7 |
| P1 | document_lifecycle_20260906 | T9 | done | - | mirror_capture_20260906/T7, mirror_resume_20260906/T8 |
| P1 | rendered_capture_20260906 | T1 | done | - | authenticated_acquisition_20260906/T7, crawl_controls_reports_20260906/T7, offline_navigation_20260906/T8 |
| P1 | headless_jobs_20260906 | T1 | done | - | mirror_resume_20260906/T8, crawl_controls_reports_20260906/T7 |
| P2 | portable_exports_20260906 | T1 | done | - | offline_navigation_20260906/T8, mirror_resume_20260906/T8 |
| P0 | portable_intelligence_suite | T3 | done | - | - |
| P0 | portable_intelligence_suite | T4 | done | - | portable_intelligence_suite/T3 |
| P0 | engine_correctness_20260905 | T1 | done | - | - |
| P0 | warc_interop_20260905 | W1 | done | - | - |
| P0 | web_console_security_20260905 | S1 | done | - | - |
| P0 | cli_parity_20260905 | C1 | done | - | - |
| P0 | core_engine_politeness | T1 | done | - | - |
| P0 | warc_iso28500_engine | T1 | done | - | - |
| P0 | in_browser_replay_viewer | T1 | done | - | - |
| P0 | cross_platform_hardening | T1 | done | - | - |
| P0 | headless_cli_mcp | T1 | done | - | - |
| P0 | ci_cd_repo_hardening | T1 | done | - | - |
| P0 | portable_station_hardening_20260905 | T1 | done | - | - |
| P1 | repo_standards_alignment_20260905 | T11 | done | - | - |
| P1 | security_gates_and_fuzzing_20260905 | F1 | done | - | - |
| P2 | self_improvement_loop_20260905 | T1 | done | - | - |
| P2 | contributor_experience_20260905 | T1 | done | - | - |
| P2 | release_and_packaging_20260905 | T1 | done | - | - |
| P3 | future_capabilities_20260905 | T0 | done | - | - |
| P1 | agentic_archive_search_20261127 | T3 | done | codex | - |
| P1 | warc_gzip_export_20261127 | T2 | done | codex | - |
| P1 | cdxj_index_export_20261127 | T2 | done | codex | - |
| P1 | wacz_export_20261127 | T2 | done | codex | - |
| P2 | isolated_worker_replay_20261127 | T2 | done | codex | - |
| P2 | aegis_desktop_study_20261127 | T10 | done | codex-study | - |

The archived baseline and static capture are complete. Extension work is tracked individually; do not use the former blanket count of nine pending tracks because several registry/backlog statuses were stale. Deployment-specific work remains outside engine completion gates.

## Scope boundary

AegisArchive is a general-purpose archival engine. Target selection, authentication, organisation-specific source registers, downstream document analysis and deployment acceptance belong in the consuming project. They must not appear as blocked engine tasks or carry client identities, internal hostnames or target lists into this repository.

Issues #13–#16 are retained only as closed scope records. Their former deployment work is outside this repository. Historical generic coordination receipts do not create a current engine dependency.

## Proposed

Rows below are not selectable until moved into **Approved**.

| priority | track_id | task | status | owner | blocked_by |
| --- | --- | --- | --- | --- | --- |

### Proposal notes

Use the existing [web archive](../CONTEXT.md#component-map) as the `archive` module of Aegis and evaluate a separate `study` module on one synthetic desktop workflow with participant-controlled timing, optional selected-window recording, and a reviewed handoff for automating one step.

The HTML declaration compatibility regression identified during platform T2 verification was adopted as a narrowly scoped T2 prerequisite under the user's standing issue-repair instructions, verified in the coordinating chat. Its files and controls are recorded in the existing platform plan; it is no longer an unapproved proposal or a separate document-lifecycle track. Focused cross-version and lifecycle/station checks pass; platform T2 still requires its full baseline and acceptance gates. No test expectation was weakened.

User-authorised capture follow-ups: #40 resume/jobs; #41 failure diagnostics; #42 asset scope; #43 consolidation/catalogue; #44 URL parity; #45 progress/coverage; #46 capture modes; #47 robots provenance; #48 sidecar discovery; #49 safe replay. Existing track dependencies remain authoritative. Replay and sidecar follow-ups require bounded task plans before implementation.
