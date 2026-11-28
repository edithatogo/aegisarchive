# Local verification record

Date: 2026-11-28 (Australia/Brisbane). Runtime: Linux, Python 3.12.14; Archive also Node 24.22.3. No native Windows/macOS, actual mailbox/calendar account, model inference or desktop recording was tested.

| Scope | Command / evidence | Result |
| --- | --- | --- |
| Archive full baseline | Child track `module_composition_20261128/evidence.jsonl` | 393 Python tests with 12 capability skips; 19 station checks; 96 JavaScript tests |
| Archive independent regression | `python -B -m unittest tests.test_module_storage tests.test_module_mcp -v` | 2 actual relocated/isolated subprocess tests passed |
| Knowledge | `python -B -m unittest discover -s tests -v` in child | 7 passed, including actual transactional/replay/withdrawal/scan/delta/read-only-health behavior |
| Forge | `python -B -m unittest -v` in child | 4 passed after independent receipt-order and ZIP reserved-path corrections |
| Motion native-free profile | Child acceptance and external schema validator | 3 passed, including corrected null task/provider response cases; XES and OCEL positive exports accepted and intentionally broken controls rejected |
| Parent integration and integrity boundaries | `python -B -m unittest discover -s tests -v` | 4 passed, including Knowledge → Motion → Forge and unchanged health database bytes |
| JSON Schema documents | `Draft202012Validator.check_schema` | Both schemas valid |
| Repository skills | Skill creator `quick_validate.py` | Three valid; process skill forward-tested with synthetic artifacts in a fresh agent context |
| Doctor | `python -I -B workbench.py --data-root <temporary-root> doctor` | Real gitlinks matched; capability results were reported without installs or native qualification claims |

Parent independent review reproduced four issues before correction: failed integrity still launching diagnostics, abbreviated root flags, directory symlink acceptance and writable health initialization. A focused re-review reran parent 4/4 and Knowledge 7/7 and found all four corrected.

Motion's external XES schema qualification initially failed and the exporter was corrected; its validator was not weakened. The published OCEL schema URL was unavailable, so the author's original specification PDF schema and its extraction provenance are recorded in Motion's `conductor/verification.md`. These are bounded structural checks, not formal standards certification.

Hosted CI, GitHub publication, the selected Python 3.15.2 distribution, actual provider dependencies and target-account policy remain separate gates. The source export includes no native runtimes or models.

Motion independent review additionally corrected explicit null task references and malformed Mailweft response objects. The provider adapter's output-size check is accurately documented as post-completion, with no memory/process resource isolation; native provider admission remains an open gate.

## Relocated distribution acceptance

The committed parent exported 710 regular source files with exact module revisions and SHA-256 inventory. The application directory was renamed to a path containing spaces. With `PATH` empty (so Git and optional tools were unavailable), the exported verifier passed, all four parent integration tests passed, and verification passed again with unchanged inventory. All test data stayed outside the application. The interpreter was the host's existing Python 3.12.14; no interpreter or native runtime was bundled or certified by this test.

Final child pins: Archive `313b52b4da30fc1ccfdc55842c201388cbea47d3`; Knowledge `990630d40c2e095b6f4d9284adefa7cdd8201dbe`; Motion `e0c79cc5ed1b7bc7e26eb087d6db859e9892b3ba`; Forge `1f806d938541e44b4158fdc7f26c541711670f44`. The parent revision is recorded automatically in each exported release manifest.

## Continuation: censored observation snapshots

On Linux, Python 3.13.5 and Git 2.47.3, Motion commit `89f007756be601ace1cbb7aa0297f4f565428063`
passed its four tests (no skips). The parent verified all four gitlinks and
passed its four existing cross-module tests (no skips). No native provider,
mailbox, calendar or target-device access was exercised. Archive remains pinned
at its prepared composition commit; GitHub main was independently rechecked
at `874685617389121d5e37ae2ef496e98577143f21`. The four new remote repositories
and Archive composition branch were not found. Hosted publication remains held.

## Revision 3: accepted Ponytail repairs

Date: 28 November 2026 (Australia/Brisbane). Runtime: Linux, Python 3.12.14,
Git 2.56.1; Archive JavaScript tests used Node 24.22.3.

| Scope | Result |
| --- | --- |
| Archive actual-process regressions | 15 focused composition/packaging tests passed. Unchanged relocated package starts with --verify even without -B; changed/missing files, missing/empty package manifests and empty source checksum templates refuse. |
| Archive final full baseline | 395 Python tests OK with 12 existing capability skips; 19 station tests passed; 96 JavaScript tests passed. Leak, profile, compilation, help and whitespace checks passed. |
| Knowledge | 10 tests passed, zero skips. Three new tests failed first; final checks include real HTML-only EML search, plain preference, malformed-body refusal, whole-page Graph atomic failure and private-root exclusion. |
| Motion | 4 tests passed, zero skips. Extended the existing negative test with three failing-before-repair ActivityWatch type cases; each now produces JSON ValueError/exit 2 with no output directory. Censoring/export behavior is unchanged. |
| Forge | Existing 4 tests passed, zero skips after replacing the hash loop with hashlib.file_digest; execution/receipt guards unchanged. |
| Parent | Four gitlinks verified and all 4 cross-module/integrity tests passed. |
| Independent review | Knowledge repair accepted after additional canonical-path controls. Archive/parent reviewer found startup bytecode writes, which were reproduced and repaired; independent fresh-package recheck then found zero .pyc files and an unchanged manifest. |

The interpreter fallback now points outside application inventory at
../runtime/python/python.exe. Its batch execution on Windows remains unqualified;
the package's relocated native-free acceptance is recorded with delivery artifacts.
The unused future artifact-reference schema was removed; the implemented tranche
schema remains. The five recommended cuts remove 29 source/schema lines before
counting the separate defect guards and regressions.

Current child revisions:

- Archive: 31f3b1a739369992d3aeb5c19574de29847d5267
- Knowledge: 8bf456b9055b853ecf185f8093349b862f0c0778
- Motion: 4e2700a648ff1e1bb3f726f1c1b0fab1b58abe83
- Forge: f0ab5cf00e9baa231c6fcbfdb76d29616b6aa83e

No personal source data, live account, model inference or native automation
provider was exercised. External XES/OCEL validators were not rerun because
exporters are unchanged. New hosted repositories, publication/CI and actual
standard-user device acceptance remain open. Archive records local repair
completion as T3; its hosted acceptance remains T4.

## Revision 4 — Knowledge and shared evidence

Linux / Python 3.13.5. Knowledge 18 tests passed, zero skips. Five new tests initially failed (missing functions/old record bound); the damaged-index negative control also failed before the refusal guard. Verified Graph scope/continuation, Gmail baseline/history/deletion and account checks, Google Calendar terminal sync token, 2,002-record FTS scale, current revision withdrawal, complete-scan missing proposals, and observed calendar union. Optional parser test verified explicit unsupported/failed status, not actual PDF/Office extraction.

Parent: six tests passed in the combined invocation before the tool timeout, and the existing seventh cross-module test passed separately (14.020 s). Tests include selected Motion and Forge evidence, tamper refusal, unselected collection exclusion, live Archive policy withdrawal, explicit derived-index repair with authoritative table rows unchanged, and existing integrity/replay tests. No hosted or independent reviewer acceptance claimed.

Native iCalendar packages were unavailable (PyPI acquisition failed); no custom recurrence parser added. Graph/Gmail/Google Calendar HTTP protocol logic was exercised with synthetic provider responses only. No real credentials, native accounts or actual model/device runs.

## R6 — 2026-11-28 (local Linux, Python 3.13.5)

- Restored the R5 repository bundles at their exact manifest revisions before editing.
- Knowledge: 25 synthetic tests passed, zero skips. First regression group exposed four failures and one missing-method error; second exposed semantic corruption and missing evaluation. Local retrieval/withdrawal/repair and live-provider refusal are tested, not optional native/model providers.
- Forge: five tests passed; the new receipt-health test failed before implementation. Invalid stored receipts refuse replay. Receipt health is internal consistency, not signature or external-effect authentication.
- Parent: first six tests passed before the combined invocation timed out on the seventh. The seventh (selected cross-module evidence, withdrawal and corrupt receipt refusal) and eighth (synthetic knowledge/motion and exactly-once command) passed in separate invocations. No combined-suite completion claimed. The new selected-evidence test failed before parent implementation.
- Archive and Motion are unchanged exact R5 pins; no new native/provider qualification is claimed for them. No hosted CI, real accounts, personal sources, Google API calls or provider installation. The optional native toolchains/models and publication remain gates.

## R7 — 2026-11-28 (Linux / Python 3.13.5)

- Restored exact R6 local histories; no live accounts or personal data.
- Knowledge `b2805a461bc384f68f7d473c7a694c7f11bffeaa`: all 26 tests passed, zero skips. Matched-budget regression failed first. Fixed fictional holdout evaluated at k=1,3,10; see exported benchmark JSON.
- Motion `ed081cc25fc276d1e37afd88bd2d35a68612c886`: all 10 tests passed, zero skips. Receipt binding/substitution regressions failed first; synthetic native provider transports only. Native qualification gate returns explicit unavailable error without binaries; real Rust provider execution held.
- Parent `9da3c889c2eb4c33e366241a01a94152d25002cf`: 8/9 integration cases observed passing; full suite not confirmed complete in this invocation. New actual CLI dispatch regression passed; matching counts generate verified artifact and mismatch withholds run directory. Evidence-only follow-up changes this document, not runtime.
- Archive and Forge unchanged; not independently rerun. No hosted CI, publication, native device acceptance or production claim.

Final parent test invocation completed: all 9 tests passed in 114.691 s, zero skips, on source revision `9da3c889c2eb4c33e366241a01a94152d25002cf`. This follow-up changes verification documentation only.
