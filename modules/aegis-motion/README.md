# Aegis Motion

Local observation and time-in-motion exchange for Aegis Workbench. This independent
module turns explicitly supplied observations and manual task events into a
reviewable report, case-centric XES and object-centric OCEL 2.0 JSON.

## Run

The runtime uses Python's standard library. Python 3.13.5 was exercised for R5; the original checks used 3.12.14.
Target interpreters must run the same checks before promotion.

```sh
python motion.py analyse fixtures/synthetic.json --data-root /path/to/user-data --run-id example
python -m unittest discover -s tests -v
```

`--data-root` is the suite-wide writable root, followed by `AEGIS_DATA_ROOT`, then
`~/.aegis-workbench`. Motion writes reports under `<root>/motion/<run-id>` and explicit recording histories under
`<root>/motion-sessions/<session>.sqlite3`. Existing run
directories are never overwritten. Keep the data root outside source/app trees.
The parent dispatcher passes the root explicitly. No installation, service,
desktop hook, browser extension or mailbox connection is performed. Only the
explicit `collect-activitywatch` command makes bounded loopback GET requests.

Each completed run contains `events.json`, `report.json`, `events.ocel.json` and
`events.xes`; stdout returns their SHA256 digests and output location. An interrupted
write can leave a partial run directory; only a successful completion receipt
establishes a completed run. Reconcile that directory before retrying with a new ID.

## Input contract and timing

See the invented [synthetic fixture](fixtures/synthetic.json). Version
`aegis-motion/1` accepts at most 8 MiB and 10,000 events. Event IDs are unique;
timestamps must be explicit UTC `Z`, with nondecreasing start times. Unknown
fields, contradictory lifecycles, invalid task/case references and unfinished
tasks fail by default. To analyse an unfinished session, provide a top-level
`snapshot_at` with an explicit UTC `Z` timestamp. Every effective event start
and observation endpoint must be at or before that cutoff. Open tasks retain
`status: right_censored` and their active/paused state at cutoff; elapsed time
is observed only through that horizon. Cases containing open tasks are excluded
from the completed-activity variant counts. This does not establish case-level
completion for other cases. The original event view and report retain the cutoff;
XES/OCEL contain only observed events, without invented completion events. Use
the report alongside these exports for censoring-aware analysis. Without a cutoff,
unfinished tasks still fail; no heartbeat or system clock is treated as completion.
Revisioned sessions preserve successive corrected views. Native continuous recording remains separate work.

Manual events are `task_start`, `task_pause`, `task_resume`, `task_complete` and
`handoff`. An observation has explicit `at` and `until` endpoints and a state:
`active`, `waiting`, `idle`, `unknown` or `focus`. Observations can explicitly bind
to a task; unbound observations describe the actor's interval and may overlap
manually assigned tasks. Source labels are provenance declarations, not trusted
certification that an observation was collected by a particular sensor.

Durations use interval unions. Overlapping sensors do not multiply time. Explicit
unknown intervals take precedence over idle, then waiting, then active; uncovered
time stays unknown. Focus alone supplies no active-time evidence. Paused time is
reported separately. Per-task times can overlap when an actor declares concurrent
tasks; the global total unions active intervals per actor instead of summing those
tasks. Global time across different actors is person-time, not wall-clock time.
This is observation accounting, not a measure of productivity or effort validity.

Corrections name an event, reviewer, reason and complete replacement (or `null` to
exclude it). The original and replacement are retained in the report. Effective
events are revalidated; a correction cannot silently reorder events. Exported
event logs are the corrected view. They should travel with the report and hashes.

Reports include completed-activity variants by the declared case, explicit
handoffs and waiting. A waiting flag produces an **observational hypothesis** for
review; it never proves a cause. These are simple aggregations, not a new process
mining or causal-inference engine.

## Record, review and compare

Record a cumulative JSON document containing explicit `snapshot_at` and original
ordered events. Use a new session and `--expect-revision none` for its first
snapshot; use the returned SHA-256 as the expected predecessor thereafter.

```sh
python motion.py record /private/initial.json --session study --expect-revision none --data-root /private/aegis-data
python motion.py record /private/next.json --session study --expect-revision PREVIOUS_SHA256 --data-root /private/aegis-data
python motion.py health-session study --data-root /private/aegis-data
python motion.py analyse-session study --expect-revision SELECTED_SHA256 --reference /private/reviewed-reference.json --data-root /private/aegis-data
```

SQLite preserves each canonical snapshot and predecessor in a transaction. Exact
retries are idempotent; conflicting revisions refuse. The original event prefix is
append-only; change earlier observations through reviewed corrections. Start a
separate session for historical backfill. Existing corrections cannot disappear
silently; an explicit reviewed replacement can restore original evidence. Cutoffs
cannot regress. Full snapshots are bounded at 8 MiB and 10,000 events, with 100
revisions per session. The health check reads hashes and predecessor links without
repairing authoritative history. This detects internal inconsistency, not a malicious
rewrite of the entire database or deletion of its last row; retain verified backups.
No background capture or scheduler starts.

A reviewed `step` event describes a procedure step during an active task; it is
not a completion or elapsed-time measurement. Additional typed object relationships
are explicit declarations, preserved as qualified links in OCEL and metadata in
XES. See `tests/test_recording.py` for the synthetic example. No executable selectors
or typed text are recorded.

A reviewed reference is a separate JSON document:

```json
{"schema_version":"aegis-motion-reference/1","cases":["request-1"],"activities":["Review request","File result"]}
```

`--reference` with `analyse` or `analyse-session` reports matches, first sequence
differences, missing/open-task/tied cases as not assessable, directly-follows counts,
waiting evidence and descriptive variant-level task sums. Overlapping task sums are
not wall-clock duration or person-time. Competing explanations are candidates for
investigation, not causal evidence. The report hashes the reference. This is exact
sequence comparison, not Petri-net conformance or causal identification.

## Existing providers

### ActivityWatch file import

```sh
python motion.py import-activitywatch exported-bucket.json --actor local-user \
  --provider-version 0.14.3 --data-root /path/to/user-data
```

The version is an operator declaration, not auto-detected acceptance. The importer
supports one `currentwindow`/`afkstatus` bucket or a `buckets` mapping, with positive
intervals no longer than one day. It converts timezone offsets to UTC and drops
window titles, URLs, application names, file paths, hostnames and project names.
It creates observations only: no semantic task, case linkage or work completion
is inferred. File import starts no ActivityWatch process and makes no HTTP requests.
Its collector remains optional and requires actual managed-device qualification.

### Selected ActivityWatch loopback window

Use an already-running approved server and an explicit selection:

```json
{"buckets":["selected-afk-bucket"],"start":"2026-11-28T09:00:00Z","end":"2026-11-28T10:00:00Z"}
```

```sh
python motion.py collect-activitywatch /private/window.json --actor local-user --provider-version OPERATOR_VERSION --data-root /private/aegis-data
```

Uses GET on numeric loopback only (default port 5600; no proxy or redirects).
An explicitly configured approved server can use the local environment variable
`AEGIS_ACTIVITYWATCH_TOKEN`; do not store it in a fixture. Select at most eight
buckets and one day. Bounded responses, clipping and content minimisation retain
only positive observations, not raw titles, applications, URLs or host names.
Returned intervals do not establish complete watcher coverage. The loopback
protocol was exercised against a synthetic server, not native ActivityWatch.

### Mailweft evidence conversion

```sh
python motion.py mailweft selected.eml --envelope source-envelope.json \
  --executable /absolute/path/to/mailweft --sha256 OPERATOR_VERIFIED_BINARY_SHA256 \
  --data-root /path/to/user-data
```

This calls only `convert-evidence` and preserves the complete conversion and
receipt. A 30-second timeout, nonzero exit and output-size checks fail explicitly.
The 8 MiB stdout limit is an acceptance check **after completion**. Stdout and
stderr are captured without a streaming cap, so a selected provider can consume
more memory before that check. This is trusted-provider transport, not resource
confinement or a streaming output bound. Conversion, log and receipt containers
must be JSON objects; this shape check does not independently validate receipts.
The executable's SHA256 is required; a source commit is not a substitute for the
binary hash. The caller must trust the executable: a subprocess with user rights
is not an OS sandbox, and its descendants/network capabilities are not confined.
Transport was tested with an explicitly fake synthetic provider. Native Mailweft
execution, source-version attestation and Windows acceptance remain unqualified.

### Rust4PM

Reuse [the pinned public Rust4PM candidate](https://github.com/edithatogo/rust4pm/tree/85179f2aa80ba0be2bc0855c6c21d771c58264c9)
for further DFG, variant discovery and conformance. Useful actual APIs include
`SlimLinkedOCEL::import_from_path`, `get_dfg_of_object_type`,
`get_variants_of_object_type`, `import_xes_path` and `discover_dfg`.
Its existing `r4pm` CLI mixes explanatory output with results, so Motion does not
pretend it is a pure JSON subprocess. Cargo was absent from PATH in this session;
no native Rust4PM adapter was built or certified. The next increment is one small
native JSON adapter against those APIs, with independent import/result fixtures.

[Dapane](https://github.com/edithatogo/dapane/tree/b6aa4fae15a2b87654f9eab779fda19d24772fb9)
owns observed-use/censoring and valuation contracts. [Kairos](https://github.com/edithatogo/kairos/tree/5562bbfc2da9a0149c94de60ace847809ebc103a)
owns simulation. Neither is required to run this module. No numerical costing,
simulation scheduler or MIME parser is duplicated here.

## Formats and qualification

The formats are distinct: [XES](https://www.xes-standard.org/start) projects one
declared case per event; [OCEL 2.0](https://www.ocel-standard.org/specification/formats/json/)
preserves typed case/task/actor objects and qualified event links. The user's term
`CES` remains unresolved; it is not treated as a newly invented standard.
Observation state and endpoint survive both formats as attributes. Export shape,
declarations, IDs and links are checked by the synthetic test. External schema
validation and its exact limits are recorded in [verification](conductor/verification.md).
No formal standards certification is claimed.

Capability and provider status is machine-readable in [capabilities.json](capabilities.json).
Implementation and remaining native-device gates are tracked in [Conductor](conductor/index.md).

## Licence

Project-owned code is Apache-2.0; retain LICENSE and NOTICE. Optional providers
retain their own licences. No provider binaries, raw operational records or model
weights are bundled.
