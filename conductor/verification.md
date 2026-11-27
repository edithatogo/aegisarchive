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
