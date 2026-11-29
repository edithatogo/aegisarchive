# Implementation plan

## Status: IN PROGRESS

- [x] T1 Record current consolidation evidence and the GUI to CLI action map. *(AC1, AC2, AC3)*
  - **Files**: `docs/CONSOLIDATION_CLI_PARITY.md` (new), this track's `index.md`, `spec.md`, `plan.md`, `metadata.json`, `evidence.jsonl` (new), `conductor/index.md` and `conductor/tracks.md` (additive links).
  - **Change**: Publish the current source-based action map and R11 receiving
    decision in the listed new documentation. Append one link to the Conductor
    index and one open registry entry. Preserve existing entries and owners.
  - **Verify**:
    ```bash
    .venv/bin/python scripts/gate.py test
    .venv/bin/python scripts/gate.py leak
    .venv/bin/python cli/test_station_hardening.py
    .venv/bin/python cli/launch.py --help
    .venv/bin/python cli/aegis_cli.py --help
    .venv/bin/python cli/warc_verify.py --help
    git diff --cached --check
    .venv/bin/pre-commit run
    ```
    Expected: all return zero; unchanged fixture skips remain recorded, not
    represented as native/device coverage.
  - **Done when**: AC1/AC2 source links are inspected, only listed docs change,
    and AC3 guards pass with recorded counts and tooling.
  - **Do not**: Edit runtime/workflows, import histories, modify another track,
    change existing backlog statuses, claim full parity or promote providers.

- [ ] T2 Record receiving-owner acceptance of the missing action contracts. *(AC4)*
  - **Files**: This track's map, plan and evidence only, after explicit owner coordination.
  - **Change**: Link actual commands/action tests and exact receiving results
    supplied by the existing migration and product owners. Gaps remain open.
  - **Verify**: Existing owners' actual receiving-head checks and action-level
    test receipts; no substitute synthetic/native claim is acceptable.
  - **Done when**: Every matrix action is matched to a qualified terminal
    operation and the migration owner has completed G3.
  - **Do not**: Take over #108 or active security/privacy/native provider lanes.

T2 is blocked on existing-owner implementation/qualification. The explicit user
assignment owns T1's documentation slice; active backlog closeout remains with
its current owner and is not edited here.
