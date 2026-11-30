# One-repository migration and publication

## Current distribution status (30 November 2026)

The canonical repository is now [edithatogo/aegisworkbench](https://github.com/edithatogo/aegisworkbench) (unchanged repository ID 1357780061). [PR #114](https://github.com/edithatogo/aegisworkbench/pull/114) received the preserved histories at `487b3eda7d9202eec3db552230309f8c4a55daf1`; the original migration is complete. Clone the current repository normally. Do not recreate the migration branch, re-import the histories or replay the first-push instructions below. The remaining gates are tracked in [Conductor](../conductor/plan.md) and the [receiving evidence](../conductor/verification.md). Source preview, native provider qualification and target-device acceptance are separate from a published release. No release or documentation-site publication is implied. Historical Archive package names and receipts remain unchanged.

## Historical migration record (superseded instructions)

The following sections preserve the original authorized migration procedure and candidate evidence; they are not current publication instructions.

The owner superseded the former multi-repository topology: one existing hosted repository (`edithatogo/aegisarchive`), four normal module directories. The migration branch retains the existing Archive history and attaches the four other exact R8 histories without squashing. It removes `.gitmodules` and gitlinks from its current tree. Original module commits remain reachable through the migration merge's parents. The preserved initial tree identities are in `conductor/monorepo-import.json`. A regular clone of the migrated branch is sufficient.

## Publication gate

User instruction: "There should only be one repo with subrepos." After the proposed no-squash migration into the existing repository, the user replied "Proceed". The subsequent owner instruction explicitly requests exact-history publication, owner reconciliation, remaining workflow relocation, receiving-head qualification and eventual non-squash integration. This authorizes publishing the reviewed migration branch and integrating only after the required gates pass; it does not authorize rewriting main, taking over independent PRs, weakening protection or publishing releases. It supersedes the former sibling-repository creation plan.

Use the recovered R11 bundle with SHA-256
`a1668902fb954c9cdd3a871522f6ab8af75789cca46d4b890b207e7efda96eef`.
Its exact head is `e09d437680e8e8c5843b6b10429eb9f8b5415cd3`. The staged
receiving branch integrates that head with the current default branch and
retains all imported ancestors. See the reconciliation record for the frozen
base and the verified launch point.

Before the first push, run `git bundle verify`, compare the bundle hash, use
`git merge-base --is-ancestor` for the R11 head and each original head, and
confirm that `git ls-remote origin refs/heads/main` matches the receiving base.
Check the migration ref is vacant. An explicit empty lease on that ref
ensures the first authenticated Git push only creates the intended branch.

Open the migration as a draft against `main`. Wait for independent review,
the unchanged protected checks and applicable native, browser and target
acceptance before using GitHub's merge-commit method. Keep #91's owner work
separate pending offline qualification. Preserve the workflow from the
merged #105 privacy change.

## CI migration hold

Root workflows activate both Workbench acceptance and the relocated Archive
checks. Archive job working directories, action inputs and artifact uploads
refer to the tracked module path. The shared privacy workflow and all
fourteen required check names retain their existing ruleset and thresholds.
Configuration snapshots under the module preserve the standalone package.

Measured mirroring derives its snapshot from the committed Archive tree,
checks its tracked bytes independently of the Git index and retains
verification of historical standalone receipts. Both hosted platform
measurements and their comparison still have to run on the receiving tree.
The release workflow's manual mode builds source artifacts only. The
separate portable full-native workflow verifies runtime payloads and retains
its receipts. This migration does not publish a release.

Hosted qualification order: ordinary CPU model benchmarks; exact native-provider builds and acceptance; cross-platform module/browser and portable-runtime checks; model quality and regression assessment; source and runtime release attestations; final actual managed-device standard-user acceptance. No self-hosted persistent personal machine is exposed to untrusted PR workflows.

## Hosted provider evidence (separate from receiving acceptance)

[PR #107](https://github.com/edithatogo/aegisarchive/pull/107) retains its owner and its native Mailweft/Rust4PM known-answer evidence. [PR #109](https://github.com/edithatogo/aegisarchive/pull/109) qualifies bounded native Dapane/Kairos fixtures and runs a frozen fictional BGE/Scout benchmark. These are ordinary standalone Archive branches, not the R10 migration. Do not transfer their check statuses to the receiving head. Scout achieved zero exact matches; model promotion is held. See `conductor/verification.md`.
