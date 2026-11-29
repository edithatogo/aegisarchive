# Lessons Ledger

## 2026-10-16 — crawl_controls_reports_20260906

Apply response-dependent policy at the transport boundary before buffering bytes;
duplicate/absent headers must not become permissive metadata. Bind reports to
source receipt bytes rather than reserialising fractional timestamps. Test cold
dependency loading and execution failures as well as crawler functions. Preserve
historical integrity exceptions explicitly instead of rewriting evidence history.

## 2026-10-16 — document_lifecycle_20260906

Reserve the SQLite writer before policy reads as well as derivative writes; test
both insertion and retry with a second connection. Preserve historical evidence
exceptions explicitly: quarantine unresolvable status-only references rather than
rewriting hashes or counting them as functional proof.


## 2026-09-11 — usb_capture_storage_20260911

- **Surprise**: A USB-resident launcher does not imply USB-resident browser capture output; OPFS and default downloads can use the host profile.
- **Change for the next planner**: Verify physical output files, receipt hashes and storage failures through the user-visible path. Run Windows browser tests with the bundled executable and Windows command separators. Keep corporate authentication acceptance distinct from fixture success.

- 2026-09-08: Keep pull-request acceptance on local synthetic fixtures and fast probes; reserve multi-gigabyte native qualification for an explicit manual workflow so feedback remains bounded and reproducible.
- 2026-09-08: `browser_capture_acceptance_20260908` is accepted only against reserved local fixtures; private-site access remains an external gate.

## 2026-09-08 — browser_capture_acceptance_20260908
- **Surprise**: A private site can return an access denial before any capture behavior is exercised.
- **Change for the next planner**: Keep browser acceptance on local synthetic fixtures and record private access as an external gate.

## 2026-09-08 — fast_acceptance_fixtures_20260908
- **Surprise**: Large optional runtime downloads dominated pull-request feedback time.
- **Change for the next planner**: Require fast probes on pull requests and run full native qualification only through an explicit manual workflow.

Append-only. One entry per completed track (required by `conductor/implementation_contract.md` step 5), plus any entry a planner or reviewer considers worth keeping. Never edit or delete earlier entries; if a lesson turns out to be wrong, add a new entry that supersedes it and says so.

Entry format (four fields, in this order):

```markdown
## <YYYY-MM-DD> — <track_id or "repo">
- **Surprise**: what happened that the plan did not anticipate.
- **Change for the next planner**: a concrete rule, check, or task shape that would have prevented it.
```

Keep entries generic: no organisation names, hostnames, credentials, or personal blame. Reference commits by short SHA when useful. The weekly self-improvement report (`audits/latest/self-improvement.md`) lists tracks completed without a lesson, so an entry here is part of "done".

Maintenance rules:

1. Append only; entries are never edited or removed. Corrections are new entries beginning "Supersedes <date> — <track_id>:​".
2. The heading must be exactly `## <YYYY-MM-DD> — <track_id>` so `scripts/track_health.py` can match completed tracks to lessons; use `repo` as the id only for repository-wide observations not tied to a track.
3. One entry per completed track is mandatory (implementation contract step 5). `scripts/track_health.py` reports completed tracks without an entry as a finding.
4. Planners read this file before writing a new `spec.md` and cite the entry they are acting on in the spec's "Authoritative inputs".
5. Entries are short: two bullets, under 120 words. Link evidence by path or short SHA instead of pasting logs.

---

## 2026-09-05 — repo
- **Surprise**: Documentation described capabilities before the code existed. The README's architecture diagram and text advertised OPFS streaming, IndexedDB state persistence, and full request/response capture, yet at the time of writing `web/` contains no `new OpfsStreamer`, no `indexedDB` usage, and no `WARC-Type: request` record. The gap survived several commits because nothing mapped prose claims to code symbols.
- **Change for the next planner**: every capability claim in user-facing docs must have a row in `scripts/claims_audit.py` (claim -> mechanical check). A track that adds a feature adds the row in the same commit; a track that adds prose without code is a documentation defect, not progress.

## 2026-09-05 — portable_station_hardening_20260905
- **Surprise**: The same data was defined twice and drifted. Profile presets exist as JSON under `profiles/` and again as an inline `BUILTIN_PROFILES` object in `web/index.html`; the two copies were edited independently and no longer agree. Similarly, three launchers (macOS, Windows, Linux) duplicated logic that then needed manual syncing during the hardening track (commit `23da749`).
- **Change for the next planner**: when a plan introduces a second copy of any definition, the plan must include either a generation step (single source, generated artifact committed) or a conformance test that diffs the copies. "Keep them in sync" as a prose instruction is not a task.

## 2026-09-05 — repo
- **Surprise**: The CDX header declares 11 fields (` CDX N b a m s k r M S V g`) while both writers emit 10 values per line (the `S` length field is missing) in `web/lib/warc_writer.js` and `cli/aegis_cli.py`. The verifier never compared header arity to row arity, so the mismatch was invisible to CI for the whole project history.
- **Change for the next planner**: any format the project claims to conform to (WARC/1.1, CDX-11, MCP protocol version) needs a conformance test that exercises the writer and checks structural invariants, not just `--help` and `py_compile`. Acceptance criteria should name the invariant ("every CDX data row has exactly as many fields as the header").

## 2026-09-05 — engine_correctness_20260905
- **Surprise**: Failure classifications (404 tripping the circuit breaker) and single-flight assumptions were conflated with concurrency settings in profiles (`concurrency: 4` in `rapid_research.json` while the engine operated strictly single-flight). Furthermore, tracking parameter scrubbing was overly aggressive (stripping standard navigational queries like `ref` and `source`).
- **Change for the next planner**: profile schema properties must reflect actual runtime mechanics (mark unused/misleading options deprecated or bound them with strict constraints), and web crawler tests must assert preservation of critical routing queries and requisite tags rather than relying on happy-path smoke runs.

## 2026-09-05 — warc_interop_20260905
- **Surprise**: Multiple interoperability subtleties were undetected: revisit records lacked `WARC-Refers-To`, the reader lacked revisit record resolution against payload digests, hop-by-hop/encoding headers were copied verbatim into WARC HTTP headers alongside decoded payloads, and CDX offset validation was completely absent in the verifier.
- **Change for the next planner**: Archival formats require bidirectional roundtrip verification (writer -> reader resolution, writer -> verifier CDX span/offset audit, multi-member gzip decompression) in automated test suites rather than isolated unit mocks.

## 2026-09-05 — web_console_security_20260905
- **Surprise**: Web console security assumptions relied on an iframe with `allow-scripts` and `allow-same-origin` on `srcdoc`, which completely bypasses the browser sandbox. Additionally, live origin `<base href>` tags leaked egress traffic during local replays, crawled string interpolations risked XSS, and client-side persistence (OPFS streaming, frontier checkpointing) was claimed in documentation but was unwired in `core_crawler.js`.
- **Change for the next planner**: Web UI replay containers must enforce strict isolation from day one (flagless `sandbox=""`, default-src 'none' CSP, requisite rewriting to blobs/data URIs, and robust HTML entity escaping). All UI state persistence claims must be backed by concrete automated round-trip tests and static assertion test cases.

## 2026-09-05 — cli_parity_20260905
- **Surprise**: The headless CLI diverged sharply from the browser engine in subtle but critical ways: Python `http.client` preserves response header casing so checking `Content-Type` directly missed headers sent as `Content-type` (suppressing link discovery and emitting `application/octet-stream` in CDX), URL canonicalisation stripped query strings completely, queue membership tests were `O(N)` linear searches over full URL lists, and politeness was merely a naive uniform random sleep with no back-off or circuit breaker.
- **Change for the next planner**: Multi-surface engines (CLI vs Web) must share algorithmic parity specs and integration test fixtures from inception (e.g. tracking param regex parity tests, ephemeral loopback servers asserting identical crawl frontiers and 11-field CDX records).
## 2026-09-05 — repo_standards_alignment_20260905
- **Surprise**: `pyproject.toml` packaging required mapping top-level `cli` and `mcp` folders to non-shadowing distribution package names (`aegisarchive_cli`, `aegisarchive_mcp`) so as not to conflict with PyPI packages like the official `mcp` SDK, and editable installs (`pip install -e .`) generated untracked `.egg-info` artifacts that require explicit `.gitignore` rules.
- **Change for the next planner**: When introducing standard Python packaging to existing folder hierarchies without renaming on-disk directories, specify `package-dir` mappings explicitly in `pyproject.toml`, test entry point executables in an isolated virtual environment, and ensure build artifacts (`.coverage`, `coverage.xml`, `*.egg-info/`) are ignored before running package tests.

## 2026-09-05 — security_gates_and_fuzzing_20260905
- **Surprise**: Static scanners (Bandit, Semgrep, CodeQL) flag standard-library network calls (such as `urllib.request.urlopen`) even on hardcoded loopback URLs or allow-listed HTTP schemes unless audited with explicit inline scanner pragmas (`# nosec B310`). Furthermore, native coverage-guided fuzzers like Atheris require specific CPython architectures and Linux wheels, which fail in diverse developer environments without a deterministic fallback.
- **Change for the next planner**: Security analysis rules must be backed by a tightly scoped baseline file (`.bandit-baseline.json`) for parallel-owned code and inline pragmas on verified paths; and all fuzz harnesses must provide a deterministic stdlib smoke mode (`--smoke`) alongside Node property tests (`node --test`) so all gates pass locally with zero third-party dependencies.

## 2026-09-05 — core_engine_politeness
- **Surprise**: original completion prose did not include a review receipt.
- **Change for the next planner**: retain source-to-test coverage and a separate archive decision; see this track review.md.

## 2026-09-05 — warc_iso28500_engine
- **Surprise**: original completion prose did not include a review receipt.
- **Change for the next planner**: retain source-to-test coverage and a separate archive decision; see this track review.md.

## 2026-09-05 — in_browser_replay_viewer
- **Surprise**: original completion prose did not include a review receipt.
- **Change for the next planner**: retain source-to-test coverage and a separate archive decision; see this track review.md.

## 2026-09-05 — cross_platform_hardening
- **Surprise**: original completion prose did not include a review receipt.
- **Change for the next planner**: retain source-to-test coverage and a separate archive decision; see this track review.md.

## 2026-09-05 — headless_cli_mcp
- **Surprise**: original completion prose did not include a review receipt.
- **Change for the next planner**: retain source-to-test coverage and a separate archive decision; see this track review.md.

## 2026-09-05 — ci_cd_repo_hardening
- **Surprise**: original completion prose did not include a review receipt.
- **Change for the next planner**: retain source-to-test coverage and a separate archive decision; see this track review.md.

## 2026-09-05 — self_improvement_loop_20260905
- **Surprise**: The governance protocol was partly seeded before its scheduled workflow and issue form, so the track could appear active while its audit loop was absent.
- **Change for the next planner**: Treat scheduled automation, issue intake, governance text, and track-health evidence as one acceptance slice.

## 2026-09-05 — release_and_packaging_20260905
- **Surprise**: Release provenance needs its subject digest computed from the exact uploaded archive.
- **Change for the next planner**: Generate checksums and provenance from the same release asset in one workflow before upload.

## 2026-09-05 — future_capabilities_20260905
- **Surprise**: Research-first ADR plans contain intentional checklist boxes that track health counts unless closeout marks the completed research outputs explicitly.
- **Change for the next planner**: Tick the plan acceptance boxes only after validating every ADR and record a retrospective review receipt alongside the archive.

## 2026-09-05 — contributor_experience_20260905
- **Surprise**: planned sibling tasks were archived before issue seeding, requiring archive links in the entry-level issue bodies.
- **Change for the next planner**: resolve cross-track task locations immediately before creating external issue links.

## 2026-09-06 — portable_intelligence_suite
- **Surprise**: Passing adapter tests and asset hashes did not establish offline platform acceptance; a script import failure could also be hidden by a continue-on-error step.
- **Change for the next planner**: Require retained native receipts for every target OS, inspect prerequisite steps, test redirected downloads against the politeness contract, and preserve receipt line endings before hashing committed evidence.

## 2026-09-06 — repo
- **Surprise**: A later native run repeated the macOS embeddings permission failure after passing matrices. The Portable Intelligence completion was reopened before merge.
- **Change for the next planner**: Preserve failed receipts and require the final-head result; keep diagnostics sufficient to identify the failed operation.

## 2026-09-07 — mirror_capture_20260906
- **Surprise**: Real browser Fetch makes manual redirects opaque even when the same redirect is readable in a mocked response or the CLI. Counting attempted requests can therefore hide missing archive bytes.
- **Change for the next planner**: freeze URL/hash fixtures and retain a real-browser negative case alongside deterministic tests. Scope completeness to captured resource outcomes and explicitly record opaque, excluded and pending entries.

## 2026-09-07 — offline_navigation_20260906
- **Surprise**: A browser test package can be installed while its bundled browser is absent or mismatched with the local runtime.
- **Change for the next planner**: pin the test package, explicitly select a verified browser executable in the test configuration, and exercise disconnected requests before treating browser acceptance as complete.

- 2026-09-08 — Browser capture acceptance: launch the actual server and drive the real UI against a separate-origin non-CORS fixture. Help/unit checks miss transport boundaries, hidden-control styling and Windows redirected-output encoding. Verify downloaded bytes and offline navigation; keep private deployment access distinct from synthetic platform acceptance.
## 2026-09-08 — authenticated_acquisition_20260906

Explicit session material can support scoped cookie, basic-auth, header and client-certificate routes while keeping browser handoff credential-free. Synthetic fixtures are sufficient to prove scope, expiry, redirect isolation and redaction; real login and SSO remain operator-controlled external gates.

## 2026-09-09 — mirror_resume_20260906

Checkpoint metadata must bind profile and segment identities and validate bytes before resuming, so interruption recovery cannot silently discard or duplicate archive evidence.

## 2026-09-09 — crawl_controls_reports_20260906

Bounded rule evaluation and receipt-driven reporting keep exclusions, failures and link graphs reviewable without unbounded discovery or unsafe report markup.

## 2026-09-09 — portable_exports_20260906

Export formats need explicit size and provenance limits so interoperability remains verifiable without silently copying credentials or uncontrolled source content.

## 2026-09-09 — document_lifecycle_20260906

Stdlib catalogue and derivative processing can provide deterministic offline search while optional PDF, Office and OCR engines remain explicit unsupported states. Keep original bytes authoritative and carry handling labels into derivatives.

## 2026-09-09 — mirroring_platform_acceptance_20260906

Synthetic disconnected fixtures establish static mirroring behaviour across runners without implying support for dynamic server logic or unattended authentication. Bind fixture hashes and traffic observations to every platform receipt.

## 2026-09-09 — rendered_capture_20260906

Rendered capture must remain bounded and optional, with browser runtime availability recorded separately from static capture acceptance. Preserve source scope, asset outcomes and offline replay evidence when reporting capability.

## 2026-09-09 — mirror_resume_20260906

Atomic checkpointing and content verification make interrupted captures resumable while preserving completed payloads and exposing corruption or storage failures explicitly.

- capture_diagnostics_20260909: Request attempts are not archived resources. Keep native failure stages through transport wrappers; validate diagnostic intake against the actual exported schema. USB filesystem stalls can time out launcher tests independently of application behavior.
- headless_jobs_20260906: Keep job lifecycle state, leases, and recovery contracts explicit so scheduling remains resumable and testable across platforms.

## 2026-09-10 — capture_diagnostics_20260909
- **Surprise**: Request attempts and saved archive resources can diverge during retries and transport failures.
- **Change for the next planner**: Preserve structured failure stages and test diagnostic intake against the exported schema.

## 2026-09-10 — headless_jobs_20260906
- **Surprise**: Scheduling state needs explicit leases and recovery semantics to remain portable.
- **Change for the next planner**: Keep lifecycle, lease, and recovery contracts covered by synthetic tests.
## 2026-09-10 — windows_usb_runtime_20260910

Portable-runtime detection is not portable-runtime delivery. A fresh source checkout has no ignored binaries. Prepare a checksum-pinned runtime on the setup computer and test the same embedded executable with system Python removed from PATH. Fixed capability receipts are not capture evidence. macOS AppleDouble sidecars are not runtime manifest entries. Target-workstation policy and authentication acceptance remain separate from hosted CI.

## 2026-09-11 — windows_network_route_20260911

A pre-response timeout cannot identify the failing network stage. Default urllib proxy discovery does not evaluate Windows PAC settings. Evaluate automatic routes per destination, preserve explicit configuration, and log stage and numeric error evidence without proxy endpoints or credentials. Native Windows PAC fixtures establish routing capability, not the cause of a target failure or browser-authentication parity.

## 2026-09-11 — progressive_debug_20260911

End-of-run reports miss interrupted sessions. Save structured browser and native events progressively with acknowledged sequence numbers, and expose pending counts and permanent write failures. Serialize activation to prevent client/sequence races, retain usable pause/resume controls, and persist gap counts when bounded queues overflow. Validate real files before capture completion and after reload; do not promise to retain unacknowledged events on browser termination.

## 2026-10-17 — portable_station_hardening_20260905 / T9

Numerical loopback startup must not depend on reverse DNS for display metadata.
Retain bounded owned-process diagnostics before cleanup; a shell banner alone
does not locate a Python startup stall. Fix the owning server bind path, preserve
Host/token controls, and prove both DNS-independent serving and unchanged real
platform acceptance instead of extending readiness deadlines.

## 2026-10-17 — mirroring_platform_acceptance_20260906

Generated receipt schemas and manually changed pass flags do not establish
platform acceptance. Bind observations, archive bytes, clean source and runtime
identity; exercise real relocated launchers, same-archive reload and disconnected
navigation. Freeze successful proof by revision before later metadata changes.
For documentation-only closure, verify unchanged runtime bytes and existing
proof rather than looping identical browser runs. Disclose unrecoverable
historical references separately; chain integrity does not verify missing bytes.

## 2026-11-27 — repository_health_20261127

Historical test fixtures can be reviewed at immutable Git locations. Fingerprints for URI findings bind the detector, commit, file, line and both scanner value fields. Keep scanner diagnostics separate from any raw credential output.

## 2026-11-27 — agentic_archive_search_20261127

Resolve archive offsets with an input ID even when filenames match. Verify block
and payload digests at their respective boundaries. An actual offline model
comparison can confirm the default search choice even when its fallback adds
latency and recovers zero additional results.

## 2026-11-27 — warc_gzip_export_20261127

Use the compressor's actual offsets and verify each gzip range with an
independent decoder before publishing the archive.

## 2026-11-27 — cdxj_index_export_20261127

Keep the transformed lookup key and the original capture URL distinct.
Check each range against gzip framing and prove that revisit metadata resolves
to a verified payload before publishing its index.

## 2026-11-27 — wacz_export_20261127

Validate both the saved package and the application-level index. A reference
validator's output and an independent byte-range read cover distinct failure
modes.

## 2026-11-27 — isolated_worker_replay_20261127

Keep replay startup independent of DNS, give each session its own origin and
clear displayed archive data as soon as the worker receives Stop. Report
server shutdown after it responds.

## 2026-11-29 — aegis_desktop_study_20261127

A recording-start callback can precede the first usable window frame. Wait for a frame before attaching the writer and read duration from the finalized media. Verify the saved case through both the CLI and the native review action, since successful MP4 decoding does not exercise the native player handoff.

- 2026-11-29 — `aegis_desktop_study_20261127`. Inventory saved-report and station-status controls alongside capture. Check actual media duration at finalization so a case's time bounds cannot misrepresent the file.

## 2026-11-29 — module_composition_20261128

The Archive CLI fixtures timed out on macOS while the production station's
numeric-loopback check passed. Reuse the production server in station fixtures
and deny reverse DNS in the targeted regression.
