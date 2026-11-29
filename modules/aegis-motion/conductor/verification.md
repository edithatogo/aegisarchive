# Motion 0.1 verification — 28 November 2026

## Runtime checks

Environment: Linux; Python 3.12.14; Git 2.56.1. The runtime has no non-stdlib
dependencies. These checks do not qualify a managed Windows device.

```sh
python3 -m unittest discover -s tests -v
```

Result: 3 tests passed, no skips, exit 0. The real CLI wrote reports and both
formats under a disposable data root. The independently specified timing fixture
expects a 1,200-second task: 840 active, 120 waiting, 240 unknown. Overlapping
sensor records are unioned; a manual endpoint correction and actor handoff are
retained. A second task adds 60 seconds. A pause/resume variant gives 40 paused
and 20 active seconds. Missing observations produce zero measured-active time.
Negative inputs reject missing starts, non-UTC canonical time, unknown task links,
unpermitted content fields and invalid resume. Existing run overwrite and wrong
provider hash fail. ActivityWatch input drops sensitive content and creates no
semantic task. The provider transport fixture is deliberately fake and proves
only invocation/receipt transport and binary-hash gating.

## External schema checks

The separate qualification command requires optional `jsonschema` and `lxml`;
neither becomes a runtime dependency. It performs no downloads:

```sh
python3 tests/validate_external_schemas.py \
  --ocel-schema /path/to/ocel20-original-schema.json \
  --xes-schema /path/to/xes-ieee-1849-2016.xsd
```

Result: positive fixture passed both schemas; a missing OCEL `events` collection
and missing XES `xes.version` were rejected. Exit 0. Validators: jsonschema 4.26.0,
lxml 6.1.1. This is one fixture's structural validation, not full standards
certification, semantic conformance or downstream application acceptance.

Source evidence:

- XES schema: <https://www.xes-standard.org/downloads/xes-ieee-1849-2016.xsd>.
  SHA256 `e1fa5101dccab735256e211770df5b419732df6685a39e272406822a6b3e4b09`.
  This is the published IEEE 2016-format XSD; no IEEE 2023 certification claim is
  made. Both this XSD and the older `xes.xsd` have no target namespace. The first
  namespaced output failed, as did the initial missing classifier scope. The
  exporter was corrected to emit the actual schema's namespace-free shape and
  explicit event classifier scope; the validator was not weakened.
- The published OCEL schema URL
  <https://www.ocel-standard.org/2.0/ocel20-schema-json.json> returned HTTP 404.
  The author's original specification copy at
  <https://vdaalst.com/publications/p1503.pdf> contains its schema in section 8.2,
  printed pages 42–44. PDF SHA256:
  `853ecff0cbe38b4b518b1dbd2d46e52c7ab19c18c91a7b348be466731a9d8fe0`.
  PyMuPDF extracted that appendix; line numbers/page numbers were removed, the
  remaining JSON parsed and reindented. Extracted schema SHA256:
  `506945c9ef22567f45817fb722f4ddc8cbafcdb722dc6832a6dbc17822bd5978`.
  Its original string-attribute profile is compatible with this export. Broader
  typed values, OCEL 2.1 and later revisions are not qualified by this check.

Downloaded schemas and publications remain external qualification inputs and are
not redistributed in this module. The current online
[OCEL JSON description](https://www.ocel-standard.org/specification/formats/json/)
was also read. Independent referential-integrity and declared-attribute checks
are in the synthetic test because schema validation alone does not establish them.

## Native and integration limits

`command -v cargo && cargo --version` exited 1 with no Cargo on PATH. No Rust4PM
build, mining result or native Mailweft receipt was produced. The inspected exact
source candidates and licences are in capabilities.json. Executable hashes must
come from the operator's selected actual binary; source pins are not substitutes.

No real desktop/browser recording, task classification accuracy, mailbox/calendar
read, email send, source rule change, app automation, device install or policy
change occurred. Open tasks, capture interruptions and causal reasoning remain
explicit acceptance work rather than inferred completion.

## Independent-review corrections

Explicit `task: null` is rejected by identifier validation; an unbound observation
omits the field. The regression prevents a null XML attribute during export.
Mailweft conversion, log and receipt must each be JSON objects before use. Five
synthetic malformed-provider results (null/wrong-shape containers) are rejected
as `ValueError`, with no native-provider qualification implied.

The provider output limit is post-completion acceptance only. Captured stdout and
stderr are not stream-bounded and the trusted executable is not resource-isolated.
README and capabilities.json retain this limitation explicitly.

## Continuation: explicit right-censored snapshots

Linux, Python 3.13.5, Git 2.47.3. A new CLI regression initially failed (exit 2,
`unsupported document contract`) before the change. After implementation, all
four Motion tests passed, no skips. The test independently checks a 120-second
open task (60 active, 60 unknown), a 60-second paused task (30 unknown, 30
paused), exclusion of partial variants, completed-task status, unchanged observed
event count, one real completion in each export, cutoff-preserving replay,
rejection of missing/null/too-early cutoffs, and unaffected closed-case variants.
The previous structural schema checks were not rerun; this change does not
modify the standards exporters. Continuous capture, correction evolution, native
Rust4PM/Mailweft execution and target-device acceptance remain unqualified.

## Ponytail review repairs — 28 November 2026

Linux, Python 3.12.14, Git 2.56.1. Added three malformed ActivityWatch exports to
the existing negative CLI test: null AFK data, a non-string timestamp and a
non-object event. Before the repair, the focused test failed three subtests:
the first two emitted tracebacks and exited 1; the third returned a TypeError
instead of an input-validation ValueError. The importer now validates those
types before calling string or mapping methods. No broad AttributeError catch
was added. Every case now returns a JSON ValueError with exit 2, empty stdout
and no output data directory.

The UTC parser's offset recheck was removed because its preceding full-match
validation already requires a terminal UTC Z and the parse substitutes +00:00.
The timestamp grammar and censoring/accounting code are unchanged.

```sh
python3 -I -B -m unittest discover -s tests -p test_motion.py -k test_negative_lifecycle_unknown_and_activitywatch -v
python3 -I -B -m unittest discover -s tests -v
git diff --check
```

The first command was the failing pre-repair check. After the repair, the full
suite passed all four tests with no skips; the diff check passed. No native
provider, managed-device, live recording or additional schema qualification
was performed. Existing capability limits remain in force.

## R5 revisioned recording and descriptive conformance

Linux / Python 3.13.5: `python -B -m unittest discover -s tests -v`: eight
tests passed, zero skips. New tests initially failed before implementation.
Current-head retry and variant-summary regressions also failed before repair.
Verified historical analysis, stale revision refusal, correction retention,
corruption detection, typed object links, procedure/lifecycle separation, missing
and right-censored case holds, selected-window GET/minimisation on synthetic
loopback server. No native ActivityWatch, Mailweft or Rust4PM process ran.
Cargo and native providers were unavailable. Existing external schema checks
were not rerun for new links: structural tests only. No real desktop capture,
causal inference or live account access.

## R7 provider receiving increment

Linux/Python 3.13.5. Exact pinned Mailweft `a45d4a8cdbd9a52073cb3acac0ff015dcf420176`
source receipt/schema and Rust4PM `85179f2aa80ba0be2bc0855c6c21d771c58264c9`
CLI/binding source inspected via GitHub. Initial receiving tests reproduced six
false acceptances and the absent stats adapter; additional source-ID, rights
and scope substitution cases failed before the identity guard. Final complete
`python -B -m unittest discover -s tests -v`: 10 tests, zero skips, 41.179 s.
Synthetic executable tests only. Known-answer native gate refuses unavailable
binaries (exit 2); Cargo/rustc absent, Rust distribution DNS resolution failed.
No native success, build attestation, model/device qualification or full typed
OCEL roundtrip asserted. The fixture independently specifies 11 Motion events,
five objects; local export counts match. Stdout cap is post-completion and
provider subprocesses are not sandboxed; temporary output files have bounded
reads, not a disk-write cap. Metadata/producer digest verification is limited
to shape; other source-selection and identity checks are explicit. No native
mining engine added, no live mailbox or external provider connection.
