# Aegis command-line guide

## Study

The native Study executable provides a JSON CLI with the same case files as the app. Start, label, pause and resume cases, review or correct intervals, export workflow CSV, and record an explicitly selected window where the CLI already has macOS permission. [Study commands and fields](../optional/study/README.md#command-line-interface)

## Archive

Archive provides two command paths. `cli/aegis_cli.py --profile PROFILE --output-dir DIR` runs a standalone static capture and produces WARC, CDX and coverage. The optional console adapter exposes the web console's capture, recovery and offline record operations using the same crawler, storage and WARC reader.

Use a repository-local Python 3.15 interpreter and a Node runtime with Fetch and Web Crypto. The console adapter uses Node's built-in modules and opens no browser window. When using an assembled station, run the adapter from the matching full source release. For capture, start your own local station in a separate terminal:

```sh
.venv/bin/python cli/launch.py --no-browser --port 8000
```

Pass the numeric loopback origin printed by the station. Only run one capture owner per station. The adapter uses the station's fixed bootstrap and token checks.

```sh
node optional/browser_capture/archive_console.js --help
node optional/browser_capture/archive_console.js --request '{"command":"profiles"}'
node optional/browser_capture/archive_console.js --station http://127.0.0.1:8000 --stdio
```

Use `--python /absolute/path/to/python` when the verified Python 3.15 interpreter is outside the default repo-local `.venv`. Offline search and record extraction do not require a station.

### Command protocol

`--request` takes one UTF-8 JSON object and waits for its result. `--stdio` reads one JSON object per line and continues to handle the current capture. Each reply has `ok` and echoes an optional string `id`. Success has `result`. Failure has `error.code` and `error.message`. A one-shot invocation exits 1 on a rejected command or failed capture and 64 on invalid CLI arguments. Inspect `result.state` for the exact capture outcome, including `incomplete`. EOF finalizes a running capture.

| Console operation | CLI command and fields |
| --- | --- |
| Choose a profile | `profiles` lists presets. `profile` returns the profile for `preset` or `profile_path`. |
| Configure or import a profile | `profile-create` takes a preset, inline `profile`, or `profile_path`, plus optional `target`, `name`, `robots_policy`, `max_pages`, and absolute `output`. `profile-validate` applies the repository schema. |
| Start capture | `start` launches asynchronously in `--stdio`. `capture` waits for the final state and file receipt. Both accept the profile fields and `route` (`native` or `browser`). |
| Monitor coverage and asset discovery | `status` shows progress and storage receipt. `assets` gives discovered document rows. `coverage` gives states and link edges after completion. `wait` waits for terminal state. |
| Pause, resume and stop | `pause` completes the active request before sleeping. `resume` continues the live run. `stop` finalizes the captured prefix. |
| Find and resume a saved capture | `discover` returns archive ID, generation, profile fingerprint and frontier counts. `start` or `capture` accepts `archive_id` and `generation` with the same profile and route. `suspend` safely exits after the latest durable checkpoint. |
| Stop an abandoned capture on the station | `recover` uses the station's existing recovery command. Use it only for a station you own. |
| Open audit and diagnostics | `audit` returns `csv` or writes a new file at absolute `output`. `report` returns final JSON and the saved diagnostic path when available. `debug-start` opens the station journal and `debug-status` reads its progress. |
| Inspect station health | `station-status` returns the JSON shown by the station status page. Pass the local station origin. |
| Reconcile a saved coverage receipt | `coverage-report` takes a local `receipt` path and optional `sha256` and absolute `output`. It validates the source bytes and returns totals, storage, redirects, duplicates and missing resources. |
| Export a receipt's link graph | `link-graph` takes `receipt`, optional `sha256`, `filter` (`all`, `internal`, `external`), `format` (`json` or `svg`) and an optional absolute `output`. The two scope filters require recorded scope hosts. |
| Preview crawl rules locally | `preview-rules` takes a `rules` object, a `resources` array and an `allowed_hosts` array. It returns a decision for each supplied resource, including any metadata needed for a decision. |
| Browse and download saved records | `index` takes `archive` and optional case-insensitive URL `query`. `record` takes `archive`, exact `url` and optional absolute `output`. It returns response metadata and can save the exact resolved body. |
| Close a CLI run | `quit` finalizes a live capture and ends `--stdio`. |

The default `native` route uses the station's scoped acquisition and supports explicit authentication profiles. The `browser` route is anonymous and checks cross-origin sharing against the station origin. It gates the preflight and the GET through the crawler's politeness engine. Browser-managed sessions require their own authorized profile or browser context. [Fetch Standard](https://fetch.spec.whatwg.org/#http-cors-protocol)

### Capture and read back without a UI

Supply a profile for an authorized target. These examples use disposable loopback data:

```json
{"id":"1","command":"start","preset":"default_polite","target":"http://127.0.0.1:8090/"}
{"id":"2","command":"status"}
{"id":"3","command":"pause"}
{"id":"4","command":"resume"}
{"id":"5","command":"wait"}
{"id":"6","command":"coverage"}
```

Read the receipt's `warc_path` for offline work:

```sh
node optional/browser_capture/archive_console.js --request \
  '{"command":"index","archive":"/path/to/archive.warc","query":"/about"}'
node optional/browser_capture/archive_console.js --request \
  '{"command":"record","archive":"/path/to/archive.warc","url":"http://127.0.0.1:8090/about","output":"/path/to/about.html"}'
```

The reader accepts WARC and record-compressed WARC, resolves revisit bodies and writes captured content as bytes. Use the verifier for integrity checks. An isolated replay server is also available for human review, and CLI clients can use `record` and `index` against the same input.

### Report from saved evidence

Coverage and graph commands accept the saved coverage JSON from a capture, up to 16 MiB. Both use the same validation and receipt fingerprint as the web report. The optional `sha256` checks the exact receipt bytes. Exports describe what the receipt records. Use the archive verifier to check the underlying archive. File exports require a fresh path.

```sh
node optional/browser_capture/archive_console.js --request \
  '{"command":"coverage-report","receipt":"/path/to/coverage.json"}'
node optional/browser_capture/archive_console.js --request \
  '{"command":"link-graph","receipt":"/path/to/coverage.json","filter":"internal","format":"svg","output":"/path/to/links.svg"}'
node optional/browser_capture/archive_console.js --request \
  '{"command":"preview-rules","rules":{"version":1,"rules":[]},"resources":[{"url":"https://example.test/","kind":"page","depth":0}],"allowed_hosts":["example.test"]}'
```

### Other Archive commands

| Task | Command |
| --- | --- |
| Verify archive integrity and index spans | `.venv/bin/python cli/warc_verify.py ARCHIVE --cdx INDEX` |
| Produce or verify record-compressed WARC, CDXJ and WACZ outputs | `.venv/bin/python -m cli.export_mirror --help` and the [portable export guide](PORTABLE_EXPORTS.md) |
| Index the text of saved WARC files | `.venv/bin/python -m portable.archive_search_intake --help` |
| Search indexed documents | `.venv/bin/python -m portable.document_search --help` |
| Read or update capture job metadata | The [headless job and MCP contract](HEADLESS_JOBS.md) |
| Start and stop isolated replay | Run `.venv/bin/python -m cli.replay_serve ARCHIVE` and read the printed local URL. Send SIGINT to that process to stop it. Use `index` and `record` to navigate and extract without a browser. |

Theme, native file dialogs, browser navigation history and OS permission prompts belong to the host presentation surface. Agents can use paths, exact URLs and existing OS permissions through the commands above.
