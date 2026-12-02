# Shared merge-conflict observer adoption

## Scope and source

Repository: `edithatogo/aegisworkbench`. Receiving base: `5284e42ab03af3b942de91e4ccfab120cd0c5174`;
Git tree: `de6feef95ee7f730bf95f4add99debe04fd199cd`; default branch: `main`.
The current open-PR paths were inventoried before this additive change.
The caller and this record are new; no existing owner branch is changed.

The caller uses the qualified shared workflow at immutable revision
`815472862ddc38564816363f1d7d98a9a83306dd`.
[Shared source](https://github.com/edithatogo/repository-standards/blob/815472862ddc38564816363f1d7d98a9a83306dd/.github/workflows/reusable-merge-conflict-reconcile.yml).
Shared Git blob: `8f05c4e0f48445c1c45da0027a9f3541a2dd49f2`.
Shared SHA-256: `6d88a693cd681cbe03b426679deb68c1b780948c87e8467931eca636a46c90a4`.
Caller SHA-256: `dd7a3c925314a5f9ad4f33601e1b7963678e1dd56d84819a61847c69418ae530`.

PR lifecycle events, default-branch pushes, other workflow activity and a daily
backstop refresh the current provider state. The source-only job is bounded to
12 minutes and two preparations. It can fetch bounded repository Git objects
and build disposable proposals; it does not execute this repository's code.
It checks out only the central implementation, with persisted credentials off,
contents/PR read permissions, no inherited secrets, no triggering-run artifact
consumption, serialised concurrency and a self-event guard.

Branch writing, PR merging, model execution and source/data promotion are not
enabled by this caller. Candidate preparation and an `agent_required` request
are distinct from an applied resolution. No local user-machine installation is
performed. Rollback is the normal revert of this additive adoption change.

## Repository boundary

This parent-only change reuses the central implementation. It adds no Workbench scheduler, model runtime, module dependency or Forge execution route. Module trees and the accepted migration ancestry are preserved. Existing PR139 owns SUPPORT.md and is unchanged. Local synthetic maintenance and cross-module acceptance are recorded below; actual native, rendered browser, managed-device and release acceptance remain separate. No release or Pages publication is requested.

## Validation

Focused workflow/source checks and any applicable existing acceptance results
are recorded below. Final hosted required checks and an actual receiving
observer run remain separate gates; presence of the file alone is not deployment
evidence.

Actionlint 1.7.12 passed. Pedantic offline Zizmor 1.31.1 reported zero
unignored findings with the two reviewed source-only trigger annotations.
The unchanged integrity check correctly refused the initial uncommitted
checkout (`checkout_changes`); qualification must run on a clean committed
candidate. The original refusal is retained as evidence, not bypassed.
