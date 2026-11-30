# Implementation plan

Owner is chat 01a1a4fa-a107-7502-8670-7abc4e934613 on codex/aegis-maintenance-20261127 at /Users/doughnut/Documents/Codex/2026-11-04/if-y/work/aegis-maintenance. GitHub scope is the listed PRs and workflow runs in AegisArchive. That assignment covered exact-head validation and merge.

The same chat records closeout on `codex/aegis-maintenance-evidence-20261127` in `/Users/doughnut/Documents/Codex/2026-11-04/if-y/work/aegis-t7-closeout`. Scope is the track plan, metadata, evidence and backlog status. The next operation is publication of verified run receipts.

Chat `01a21b17-8509-7a02-9771-497afe5860b7` prepared the T5 consumer pin on `codex/aegis-python315-qualification-20261127` in `/Users/doughnut/.codex/worktrees/aegis-python315-qualification/aegisarchive`. That assignment covered the initial draft and hosted privacy and secret checks.

- [x] T1 Reconcile dependency, security and workflow changes. (AC1, AC2) — [PR #97](https://github.com/edithatogo/aegisarchive/pull/97).
  - **Files**: README.md, .github/workflows/ci.yml, browser-capture.yml, mirroring-acceptance.yml, portable-full-native.yml, portable-native.yml, scorecard.yml, security.yml, self-improvement.yml, standards-ci.yml, windows-portable-noadmin.yml and release.yml in the same directory, package.json, package-lock.json, pyproject.toml, portable/windows-python.json, scripts/gate.py, scripts/install_opengrep.py, scripts/mirroring_acceptance.py, web/lib/mirror_resources.js, docs/opengrep-migration.md, tests/requirements-dev.txt, tests/requirements-fuzz.txt, tests/test_opengrep_migration.py, tests/test_mirroring_acceptance.py, tests/browser/mirroring_acceptance.spec.js and tests/js/mirror_resources_opengrep.test.js.
  - **Change**: Verify action pins and retain required check identities. Derive browser versions from the source lockfile. Route audit and release-preview output to Actions artifacts.
  - **Verify**: .venv/bin/python -m unittest tests.test_mirroring_acceptance tests.test_opengrep_migration tests.test_security_review tests.test_windows_runtime; node --test tests/js/mirror_resources_opengrep.test.js; exact-head Actions including measured mirroring.
  - **Done when**: All required checks pass and the compatible original PRs have a verified disposition.
  - **Do not**: Bypass review, change branch protection, drop coverage-guided fuzzing or publish a release from manual qualification.
  - PR #97 passed 26 checks with two skips. Windows and macOS mirroring and the platform comparison passed. OpenGrep ran 473 rules on 58 files with zero findings. Coverage-guided fuzzing ran all three harnesses, and CodeQL runner egress auditing ran successfully. PRs #84, #85, #92 and #93 were closed as superseded. [Security](https://github.com/edithatogo/aegisarchive/actions/runs/45842386546) · [Mirroring](https://github.com/edithatogo/aegisarchive/actions/runs/45842386158)

- [x] T2 Verify the audit, release preview and optional native qualification. (AC2, AC3)
  - **Files**: This plan and evidence.jsonl.
  - **Change**: Dispatch the self-improvement and release preview jobs. Qualify the existing optional full-native profile and retain each platform result.
  - **Verify**: gh run view for the exact manual runs, followed by release checksum verification and the hosted native receipt gates.
  - **Done when**: Audit and release preview are readable and each full-native runner has a terminal result with any failure evidence retained.
  - **Do not**: Create a tag or a release in preview verification.
  - The audit passed on candidate 3d4c71f and the checksum-verified release preview passed on 568ad7e. The workflow files match main. The Linux and Windows native gates passed on 3d4c71f at the same portable source bytes as main. The retired macOS 14 job was cancelled before execution. The Mac-only replacement passed on macOS 15 at final head 71063ae, whose tree matches the merge. The bundle at that checkpoint used Python 3.12. [Audit](https://github.com/edithatogo/aegisarchive/actions/runs/45841330323) · [Release preview](https://github.com/edithatogo/aegisarchive/actions/runs/45841828553) · [Linux and Windows](https://github.com/edithatogo/aegisarchive/actions/runs/45841330138) · [macOS](https://github.com/edithatogo/aegisarchive/actions/runs/45842374745)

- [x] T3 Qualify the Atheris gate on Python 3.15. (AC3) — [PR #112](https://github.com/edithatogo/aegisarchive/pull/112).
  - **Files**: .github/workflows/security.yml, tests/requirements-fuzz.txt.
  - **Change**: Pin a supported CPython 3.15 Atheris build and align the existing runner only after it imports and executes. Atheris 3.1.0 has no published CPython 3.15 wheel. [Publisher files](https://pypi.org/project/atheris/3.1.0/#files)
  - **Verify**: Hosted Fuzz smoke executes all three libFuzzer harnesses and the current JavaScript property tests. Confirm actual Python version, Atheris import and libFuzzer startup in retained logs.
  - **Done when**: The existing required Fuzz smoke check passes with actual coverage-guided execution on Python 3.15.
  - **Do not**: Substitute deterministic smoke tests for the coverage-guided engine.
  - The checksum-pinned source candidate from [Atheris PR #115](https://github.com/google/atheris/pull/115) passed the upstream instrumentation checks on macOS and Ubuntu 26.04 x86-64 with Python 3.15.2. Ubuntu ran the committed workflow commands with the published Actions runtime. All three harnesses completed 500,000 runs each with positive coverage, and all 96 JavaScript property tests passed. The earlier 19 failures reproduced when generic unittest skipped Atheris's mock libFuzzer setup. The workflow calls the upstream module entrypoints. The [hosted Fuzz smoke job](https://github.com/edithatogo/aegisarchive/actions/runs/46256934352/job/141327551492) ran on Python 3.15.2 at `ef361b86`. Each of the three harnesses completed 500,000 runs with positive coverage, and all 101 JavaScript tests passed. PR #112 merged at `b156ff35`.

- [ ] T4 Qualify the offline AI caller. (AC3)
  - **Files**: the root `.github/workflows/offline-ai-security.yml`, Archive's `security/agent_security_adapter.py` and `tests/test_security_agent_adapter.py`, and this plan and evidence.
  - **Change**: Revisit PR #91 after repository-standards PR #126 qualifies. Pin the verified upstream commit and execute the isolated scanner and agent behavioral checks.
  - **Verify**: Upstream exact-head policy, image and behavioral checks succeed, followed by successful controls in the AegisArchive caller run at that pin.
  - **Done when**: The qualified caller succeeds with the current required security coverage retained.
  - **Do not**: Adopt an unqualified upstream image or infer scanner success from a wrapper status.
  - On the R11 tree, the adapter ran the saved-archive search using the pinned Scout model on network-disabled Linux x64. It returned the public control, exercised a local model rewrite and kept the restricted markers out of the results. Shared image and GitHub caller qualification are tracked separately.

- [x] T5 Qualify the shared privacy scanner on Python 3.15. (AC3) — `ac8c9c7` in [draft PR #105](https://github.com/edithatogo/aegisarchive/pull/105).
  - **Files**: .github/workflows/privacy-secrets.yml.
  - **Change**: Update to the signed shared privacy action pin after verifying its Python 3.15 lock and controls. Repository-standards PR #148 qualifies the source-verified Presidio build on Python 3.15.2. [Upstream qualification](https://github.com/edithatogo/repository-standards/pull/148)
  - **Verify**: Exact-head hosted privacy and secret controls detect the existing synthetic identifier and secret fixtures and record the selected evaluator runtime.
  - **Done when**: The audited shared action preserves both gates with a qualified Python 3.15 lock.
  - **Do not**: Drop identifier coverage or change the shared action's ownership from this repository.
  - The [upstream controls](https://github.com/edithatogo/repository-standards/actions/runs/43691755650) passed 38 privacy and 35 secret tests plus the scanner canary. The signed pin matches the tested scanner action and installer. The [AegisArchive job](https://github.com/edithatogo/aegisarchive/actions/runs/45937562632/job/140304175624) installed Presidio on Python 3.15.2, ran checksum-verified Gitleaks 8.30.1 and reported complete privacy coverage.
  - All 14 required checks passed. The initial Linux portability probe failed on an unreachable Bash source download. The [targeted retry](https://github.com/edithatogo/aegisarchive/actions/runs/45937562651/attempts/2) passed the locked acquisition on Linux and Windows.

- [x] T6 Qualify the optional native bundle on Python 3.15. (AC3) — [PR #113](https://github.com/edithatogo/aegisarchive/pull/113).
  - **Files**: portable/native_platform_probe.py, portable/provision_native.py, portable/provision_speech.py, portable/requirements-embeddings.txt, portable/speech-onnx-lock.json, portable/native_qualification.py, portable/check_native_receipt.py, portable/test_provision_speech.py, portable/test_native_assets.py, .github/workflows/portable-full-native.yml.
  - **Change**: Qualify the optional embedded runtime and compatible speech and embeddings wheels as a locked bundle. The existing ONNX Runtime pin and the checked current public release have no CPython 3.15 wheels. [Publisher files](https://pypi.org/project/onnxruntime/1.32.0/#files)
  - **Verify**: Dispatch the full native workflow for Linux x64, Windows x64 and macOS arm64 on the candidate. Verify each relocated offline receipt, executable version and inference result.
  - **Done when**: All three independently identify Python 3.15 and preserve the full qualification checks.
  - **Do not**: Promote an unsupported binary or change the existing verified bundle while the replacement is incomplete.
  - **29 November 2026** The pinned Python 3.15.2 standalone probe passed on macOS arm64 and in an isolated Linux x64 container under Rosetta. The pinned BGE model passed offline embedding and retrieval on macOS. The Windows x64 interpreter archive matched its publisher checksum. Wheel-only provisioning could not resolve Piper's ONNX Runtime dependency on PyPI for these targets.
  - The conda-forge 1.32.0 CPU packages matched their published hashes on all three targets. With the pinned Piper wheel and voice, the embedded Python 3.15.2 produced repeatable seeded PCM16 speech offline on macOS arm64 and on Linux x64 under Rosetta. A relative eSpeak data path fixed initialization from a long macOS path. [conda-forge package files](https://anaconda.org/conda-forge/onnxruntime/files)
  - The optional provisioner now stages the locked Python 3.15 bindings and their native libraries and licences. The relocated macOS package synthesized repeatable PCM16 speech and transcribed the qualification sentence with the network disabled. The [full hosted run](https://github.com/edithatogo/aegisarchive/actions/runs/46257335009) passed all 14 checks on Linux x64, Windows x64 and macOS arm64 at `2a99f5f2`. Each relocated bundle used Python 3.15.2 and completed model generation, seeded speech, transcription, retrieval, the station launch and integrity checks under external network denial. The corrected receipt summary also recognizes the recorded model results.
