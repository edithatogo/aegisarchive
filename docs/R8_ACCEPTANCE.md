# R8: measured evaluation and bounded interactive workbench

R8 retains four pinned owner modules. No new mandatory runtime dependencies. The optional classical evaluator requires an existing scikit-learn environment.

## Evaluation and regression

`python -I -B scripts/evaluate_models.py --dataset fixtures/model-evaluation.json`

The committed fictional author-created fixture separates 12 training and 8 held-out queries. Eight indexed descriptions cover the four workbench capabilities. The train-only queries and indexed corpus fit the vectorizer, LSA and reranker; held-out queries do not fit a model. Actual local scikit-learn 1.8.0 results: TF–IDF, six-dimensional truncated-SVD LSA and logistic pair reranker achieved MRR@3 and recall@3 of 1.0; multinomial naïve Bayes classified 7/8, logistic regression 6/8. These are measured classical models, not pretrained semantic models. This deliberately tiny fixture is not independent scientific evidence. Retain existing retrieval defaults; no demonstrated quality benefit from more elaborate ranking.

`python -I -B scripts/evaluate_models.py --bundle /approved/bundle --expect-manifest SHA256 --tier scout --allow-non-sensitive-prompts`

This optional command uses Archive's existing native generation adapter for six exact-answer classification, reasoning and coding-review questions. Retains response hashes; never executes generated code. It is an unexecuted native smoke runner here, not qualification of coding agents or reasoning models. Use the existing `model-embed` and `benchmark` for actual GGUF retrieval with independently reviewed bundles. Larger independently labelled cohorts, actual model assets, cross-encoders, coding agent execution and resource benchmarks remain required.

`regression-guard BASELINE.json CANDIDATE.json` compares the same frozen dataset, split, task and case IDs, recomputes per-case scores and median latency, and holds case regressions (including recall) or latency budget breaches. `evaluation-history REPORT1.json REPORT2.json ...` checks the frozen baseline and predecessor in explicit supplied order. Save individual objects from the evaluator's `reports` array. Eligibility means human review only, never autonomous promotion or modification. Resolve ambiguous effects through Forge; restore a qualified pin only through reviewed maintenance.

## Scoped graph context

`python -I -B workbench.py --data-root /private/aegis-data grounded 'water' --collection selected`

Reuse current FTS5 results or explicitly pass `--bundle` and `--expect-manifest` to reuse the shared hybrid model. Native model path not executed here. `--links` and `--expect-links` select reviewed links. Expand one hop and extract verbatim passages with source URI/revision; reject changed graph/source state. Identical URIs and literal URI mentions yield candidates only. No automatic identity merge or inferred factual relationship promotion. The method is extractive, not generated synthesis; selected collection records are read into memory and scores across collections are not calibrated. Learned entity resolution, relationship extraction, cross-encoder reranking and grounded generation remain open.

## Local console

`python -I -B workbench.py --data-root /private/aegis-data serve --collection selected --session manual-review --review /private/plan.json`

Optional repeated `--collection`, `--archive-catalogue`, `--review`; reviewed links as above. Open the printed private loopback URL. The per-server token is in its fragment, not an HTTP query; reopen the printed URL after reload. Do not share it. Bind only 127.0.0.1, check exact Host and Origin and bearer token, no request logs or CORS, fixed assets with CSP. Scope selection occurs at startup. Stop with Ctrl-C. This is a single-user local interface, not a sandbox against hostile local processes.

### Search a live intranet portal

Add `--portal-search-url` to `serve` with the approved portal's search page URL. Open the console in the browser you intend to use. Under **Search & evidence**, choose **Open portal search** to open that page in a new tab in the same browser. Sign in and use the portal's search and filters there.

If the portal accepts a search term in its URL, set `--portal-query-param` to the portal's parameter name. This adds a separate **Intranet query** field and **Search intranet** button. Use a stable search URL and keep credentials and signed links out of the startup options. The following destination and parameter are fictional.

```sh
python -I -B workbench.py --data-root /private/aegis-data serve --collection selected \
  --portal-search-url 'https://portal.example.test/search?type=guide' --portal-query-param q
```

The button sends the typed intranet query directly from the browser to the displayed portal host, preserving the other configured query parameters. Select and download an original on the portal, then use [Knowledge download intake](../modules/aegis-knowledge/README.md#import-one-attended-portal-download). Reviewed browser automation continues through the [Forge terminal workflow](../modules/aegis-forge/README.md#repeatable-browser-workflow).

### Run console actions from the terminal

Use the same scope flags on `console` and `serve`. Each CLI invocation takes
one JSON object and prints the action result as JSON. A refused request exits
with status 2 and an error on stderr.

```sh
.venv/bin/python -I -B workbench.py --data-root /path/to/data console \
  --collection demo --session case-ledger --request '{"action":"status"}'
.venv/bin/python -I -B workbench.py --data-root /path/to/data console \
  --session case-ledger --request '{"action":"session"}'
.venv/bin/python -I -B workbench.py --data-root /path/to/data console \
  --session case-ledger --request '{"action":"record","expected":"none","kind":"task_start","actor":"operator","case":"case1","task":"review","label":"Open work"}'
```

| Action | Request and result |
| --- | --- |
| `status` | Returns the selected collections, archive count, session, queue count and execution status. |
| `actions` | Lists exact accepted action names and fields, owner module, effect and scope selection. The same catalogue is visible under Actions & scope. Selection is not qualification or a guarantee that an action will succeed. |
| `search`, `grounded` | Send `query` for matches or cited evidence in the selected scopes. |
| `archive-search`, `knowledge-search` | Send `query`; only launch-selected catalogues or collections respectively are searched. |
| `proposals` | Send an explicitly launch-selected `collection` to read its organisation proposals. |
| `calendar-window` | Send `collection`, timezone-aware ISO `start` and `end`, and integer `buffer_minutes` (0–120). The report is observed coverage, not confirmed availability. |
| `motion-summary` | Analyse the exact current revision of the selected session using Motion's descriptive analysis; an empty session returns a null report. |
| `graph` | Returns nodes and links for the selected collections. Use the node ID and the links' `source`, `target` and `evidence` fields to inspect one item. |
| `session` | Returns the selected session and its current `revision`. A new session has revision `none`. |
| `record` | Send the loaded revision as `expected` and supply `kind`, `actor`, `case`, `task` and `label`. Reads and writes use the same Motion ledger as the web console. A stale revision is refused. |
| `queue` | Repeat `--review PATH` to select prepared Forge plans and read their status. This action does not execute them. |

Recording kinds are `task_start`, `task_pause`, `task_resume`, `task_complete`
and `step`. Send `none` only for the first observation in a new session and
use the returned revision for the next observation.

The overview shows the selected workspace; Archive and Knowledge have separate search views, Knowledge has proposal and observed calendar reports, Motion has revision-bound task summaries, and Forge has structured review status. Controls are disabled until the action catalogue confirms a selection; that is not a qualification guarantee. The browser serialises requests and requires a reload of the session after a refused or ambiguous recording. Search uses explicitly selected Knowledge collections and Archive catalogues. Graph explorer and grounded context operate on selected Knowledge collections. Manual Motion form records explicit lifecycle/step events to a selected revision-bound session; stale writes refuse. No automated recording. Review queue validates selected Forge plan/workflow IDs, bindings and receipts. No command execution or approval endpoint; inspect complete plans and execute through existing reviewed terminal workflow.

The unified console has a synthetic browser acceptance harness in `scripts/workbench_browser_acceptance.cjs`, executed by the existing Browser capture acceptance workflow using Archive's lockfile and the qualified interpreter. It covers the four module views, calendar, graph, scope catalogue, keyboard navigation and narrow viewport without weakening the sandbox. A fictional portal fixture checks the configured destination and encoded query, with the attempted navigation blocked and checked for credential/referrer isolation. It is not a WCAG or assistive-technology conformance assessment.

## Native process smoke acceptance

`python -I -B scripts/qualify_providers.py` reports presence without starting a provider. Optional invocation: `python -I -B scripts/qualify_providers.py --provider rust4pm --executable /approved/r4pm --expect-executable SHA256 --input /private/fixture.ocel.json --expect-input SHA256 --synthetic-fixture-reviewed`.

Bind exact executable and fixture hashes; run only approved synthetic fixtures under standard-user offline policy. Not an OS sandbox or source-build attestation. Rust4PM uses reviewed CLI output-file interface to compare native OCEL event count. Mailweft reuses Motion's `convert-evidence` adapter with `--aux` envelope, `--expect-aux` hash, and independently annotated `--expect-events`, checking count and object references. Dapane uses the upstream `fixtures/newborn-screening.json` (`evaluate`, expected total 150.00 AUD). Kairos uses reviewed `factory_bottleneck_v1.scenario.toml` and seed manifest (`--aux` and `--expect-aux`), checking [1,2,4,3], summary hash `1d53b73b244a84de`, and replay match. See source pins in `STANDARDS_AND_PROVIDERS.md`. None of the four binaries or Cargo is available here. These are bounded smoke oracles, not qualified native integrations, advanced mining/conformance, full MIME conservation, costing or simulation. Output capture is checked after execution, not a resource sandbox.

## Windows, browser and publication

`python -I -B scripts/standard_user_preflight.py` reports actual platform and tools; Windows-only admin group/elevation checks do not equate an unelevated admin token with a true standard-user account. Never declare sandbox, native execution, model bundle or UI qualification from preflight. Complete the R7 acceptance procedure on a permitted connected non-admin Windows device. `scripts/browser_acceptance.py` is an optional actual Chromium/Playwright synthetic loopback test requiring `chromium_sandbox=True`.

Exact histories are included in Git bundles, with deterministic source packaging. The existing hosted workflows remain prepared, not activated; the GitHub connector has no repository creation/raw Git pack push and local network access is unavailable. Do not substitute reconstructed commits or claim required checks enabled. Follow `PUBLISHING.md` after authenticated exact-history transport; R9 supersedes the separate repository creation plan. Source-only exports omit native runtime/model binaries. Full runtime distribution and target acceptance remain open.
