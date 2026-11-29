# One-repository migration and publication

The owner superseded the former multi-repository topology: one existing hosted repository (`edithatogo/aegisarchive`), four normal module directories. The migration branch retains the existing Archive history and attaches the four other exact R8 histories without squashing. It removes `.gitmodules` and gitlinks from its current tree. Original module commits remain reachable through the migration merge's parents. The preserved initial tree identities are in `conductor/monorepo-import.json`. A regular clone of the migrated branch is sufficient.

## Publication gate

User instruction: "There should only be one repo with subrepos." After the proposed no-squash migration into the existing repository, the user replied "Proceed". The subsequent owner instruction explicitly requests exact-history publication, owner reconciliation, remaining workflow relocation, receiving-head qualification and eventual non-squash integration. This authorizes publishing the reviewed migration branch and integrating only after the required gates pass; it does not authorize rewriting main, taking over independent PRs, weakening protection or publishing releases. It supersedes the former sibling-repository creation plan.

Use the existing repository's main as the receiving baseline, verify it has not moved, and verify that the planned branch name is unused before pushing. Reconcile active Archive PRs #91 and #105 with their owners; this migration does not take them over. Do not use a squash/rebase merge of the migration because its additional parent ancestry is required. Preserve the history through a reviewed merge commit or fast-forward only.

```sh
# In an authenticated local Git environment, after reviewing the included bundle:
git clone -b codex/monorepo-r8-20261129 aegisarchive-monorepo-r10.bundle aegis-monorepo
cd aegis-monorepo
git remote set-url origin https://github.com/edithatogo/aegisarchive.git
git fetch origin main
# Stop if origin/main differs from the recorded receiving baseline.
test "$(git rev-parse origin/main)" = 874685617389121d5e37ae2ef496e98577143f21
git merge-base --is-ancestor origin/main HEAD
# Confirm the target migration branch does not already exist.
git ls-remote --heads origin refs/heads/codex/monorepo-r8-20261129
# Only proceed if the above query succeeds and returns no ref.
git push origin HEAD:refs/heads/codex/monorepo-r8-20261129
```

Open a draft PR. Do not merge until independent review and the protected receiving checks pass. An authenticated Git push, not API-created replacement commits, is required to preserve exact identities. The receiving baseline is `874685617389121d5e37ae2ef496e98577143f21`; verify equality, not just ancestry, before pushing. No remote rewrite is authorized.

## CI migration hold

The old Archive workflow definitions and security configuration are preserved byte-for-byte in the imported Archive tree, under `modules/aegisarchive/`. Moving a `.github/workflows` directory into a module does **not** activate it in GitHub Actions. The existing Workbench acceptance and reporting workflows now use one checkout without submodule tokens. Root matrix acceptance includes Archive's existing test and leak gates. The five root workflow definitions covering all fourteen live required check contexts have been prepared with relocated paths, repository-wide history, CodeQL, privacy and workflow scanning, and the existing severity thresholds. Their actual hosted execution is still unverified. R10 ports the remaining ten legacy workflow definitions to root, retains all 15 original workflow filenames, and preserves their trigger types, job identities, action pins and permission scopes. Paths for reusable-workflow commands, dependency caches, actions, artifacts, native/scheduled tests and release source archives are reconciled; all hosted checks on the migration head remain outstanding. Before integrating, reconcile the security and privacy PRs with their owners, preserve all required check identities and thresholds and review the receiving ruleset. Do not remove a required check to make a migration green. In particular, #91 and #105 remain independent; reconcile security workflow changes before relocating their files. Do not publish a release from the draft migration.

Archive-specific scripts that insist on a standalone Git root (including measured mirroring acceptance) still require explicit adaptation and qualification by the existing owner. The relocated measured-mirroring workflow now explicitly fails closed if its Archive snapshot is not clean and revision-bound. Do not synthesize a nested Git root or bypass that guard. Do not claim that these workflows passed merely because the code was moved. Standalone Archive and the Workbench retain their existing runtime dependency boundaries.

Hosted qualification order: ordinary CPU model benchmarks; exact native-provider builds and acceptance; cross-platform module/browser and portable-runtime checks; model quality and regression assessment; source and runtime release attestations; final actual managed-device standard-user acceptance. No self-hosted persistent personal machine is exposed to untrusted PR workflows.

## Hosted provider evidence (separate from receiving acceptance)

[PR #107](https://github.com/edithatogo/aegisarchive/pull/107) retains its owner and its native Mailweft/Rust4PM known-answer evidence. [PR #109](https://github.com/edithatogo/aegisarchive/pull/109) qualifies bounded native Dapane/Kairos fixtures and runs a frozen fictional BGE/Scout benchmark. These are ordinary standalone Archive branches, not the R10 migration. Do not transfer their check statuses to the receiving head. Scout achieved zero exact matches; model promotion is held. See `conductor/verification.md`.
