# Standards and provider decisions

## Standards

| Need | Contract | Actual status |
| --- | --- | --- |
| Repository composition | [Git submodules/gitlinks](https://git-scm.com/docs/gitsubmodules) | Actual mode-160000 pins in parent; independent child histories |
| Capture | WARC 1.1 / CDX-11 | Existing Archive implementation |
| Case-centric log | [XES IEEE 1849](https://www.xes-standard.org/) | Motion exporter structurally checked against published XSD with negative control |
| Object-centric log | [OCEL 2.0 JSON](https://www.ocel-standard.org/specification/formats/json/) | Motion exporter structurally checked; exact qualification provenance retained in child |
| Event envelope | [CloudEvents 1.0.2](https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md) | Parent maintenance and selected Forge receipts can emit structured JSON envelopes; no custom event broker |
| Typed module exchange | [JSON Schema 2020-12](https://json-schema.org/draft/2020-12) | Source tranche schema; domain fields remain Aegis contracts. Native artifacts retain their existing provenance; a shared reference schema is deferred until an adapter consumes it. |
| Agent tools | JSON-RPC 2.0 / MCP | Existing Archive stdio interface; its declared protocol revision is preserved |
| Email | RFC 5322 / MIME | Python email parser; optional Mailweft evidence semantics |
| Calendar | [RFC 5545](https://www.rfc-editor.org/rfc/rfc5545) | Provider contract, not a custom recurrence parser; ICS runtime support remains open |
| Incremental Outlook | [Microsoft Graph delta](https://learn.microsoft.com/en-us/graph/delta-query-overview) and [ImmutableId](https://learn.microsoft.com/en-us/graph/outlook-immutable-id) | Explicit exported-page importer; sparse merge, receipts and tombstones; repeated same-page versions require reconciliation |
| Integrity and licensing | SHA-256, exact Git commits, SPDX identifiers | Inventory and provider manifests; no claim of publisher-signature verification |

CES remains an unresolved term from the request. The suite does not present a custom CES schema as an established standard or silently treat it as XES.

## Reuse inventory

| Candidate | Inspected revision/version | Decision |
| --- | --- | --- |
| [Mailweft](https://github.com/edithatogo/mailweft) | `a45d4a8cdbd9a52073cb3acac0ff015dcf420176`, Apache-2.0 | Optional exact-hash executable adapter for EML evidence to OCEL; no duplicate MIME/process model |
| [Rust4PM](https://github.com/edithatogo/rust4pm) | `85179f2aa80ba0be2bc0855c6c21d771c58264c9`, MIT OR Apache-2.0 | Selected optional process discovery/conformance engine; native JSON adapter not built yet |
| [Dapane](https://github.com/edithatogo/dapane) | `b6aa4fae15a2b87654f9eab779fda19d24772fb9`, Apache-2.0 | Optional observed-interval valuation downstream of qualified measurements |
| [Kairos](https://github.com/edithatogo/kairos) | `5562bbfc2da9a0149c94de60ace847809ebc103a`, Apache-2.0 distribution | Optional simulation/counterfactual consumer, not a calendar service |
| [LightRAG](https://github.com/HKUDS/LightRAG) | Candidate only; no admitted runtime pin | Evaluate for larger entity/community GraphRAG after local dependencies, ACL/deletion/citation and model-cost acceptance; current defaults are memory-bound |
| [ActivityWatch](https://docs.activitywatch.net/en/latest/buckets-and-events.html) | Exported provider version supplied explicitly | Motion JSON importer and selected-window loopback GET adapter; synthetic server verified; no recorder silently installed or started |
| [Playwright](https://playwright.dev/python/) | See exact release/source pins in Forge `providers.json` | Optional browser engine used through reviewed plans |
| [Robot Framework](https://robotframework.org/) / RPA.Windows / pywinauto | See Forge manifest | Optional Windows UI engines; actual accessibility and integrity-level access require native checks |
| [Codex](https://github.com/openai/codex) / [uv](https://docs.astral.sh/uv/reference/installer/) | See Forge manifest, official Windows ZIP hashes | Native no-admin preparation candidates; installed/provider/sandbox qualification is reported separately |
| [repository-standards](https://github.com/edithatogo/repository-standards) | Inspected for advisory receipts/maintenance patterns | Optional maintenance adviser; POSIX-specific snapshot assumptions require Windows qualification |
| Dioryx | Inspected filesystem contracts | No runtime dependency: it does not yet provide the needed general filesystem inventory or stable redistribution basis |
| Searchright | Inspected scholarly-search CLI/MCP | Possible future external research connector; not local file/GraphRAG search |
| Voiage / Innovate | Inspected analytical libraries | Optional later evaluation/adoption analysis; no core runtime dependency |

Private archived CareOps Process is not redistributed or made a public dependency. Existing domain systems can exchange minimized facts/OCEL through an explicitly owned boundary.

Source pins show what was inspected, not what has been executed or certified. Optional packages retain their own licenses and transitive dependencies. Only prepared, verified and target-tested providers should be marked available for an actual user workflow.

R6 local execution observations: Git 2.47.3, uv 0.10.0, Python Playwright 1.57.0 and Chromium 144.0.7559.96. The Python browser provider is a separate observed configuration, not acceptance of the pinned npm provider. Browser synthetic task ran under a non-root Linux account with `chromium_sandbox=True`; no actual Windows/UI or Codex acceptance.
