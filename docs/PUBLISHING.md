# Prepared publication

The local implementation is reviewable before publication. Intended repository layout:

| Repository | Initial publication |
| --- | --- |
| `edithatogo/aegis-workbench` | New parent repository; private default until visibility is explicitly selected |
| `edithatogo/aegis-knowledge` | New child repository |
| `edithatogo/aegis-motion` | New child repository |
| `edithatogo/aegis-forge` | New child repository |
| `edithatogo/aegisarchive` | Existing repository; composition branch and draft PR, preserving unrelated open work |

All four parent module paths are actual Git gitlinks. The sibling-relative `.gitmodules` URLs become ordinary GitHub sibling repository URLs when the parent origin is set. Publish child commits before the parent references them. Do not merge the Archive branch merely to make a submodule pin available; a published reviewed branch is enough.

The available GitHub connector can work with existing repositories but does not expose repository creation. The browser route to `/new` currently requires sign-in. No new repository or draft PR has been published in this handoff.

AegisArchive's `conductor/implementation_contract.md` separately requires a `gate_authorized` G1 record based on an explicit user push instruction. The current track records the user's incorporation instruction without fabricating a literal push/merge authorization. Obtain the publication instruction, append its exact scope as G1, then publish the branch and draft PR. Keep merge/release approval separate. Do not rewrite the existing ledger to hide this gate.

Suggested draft PR title: **Keep composed Archive runtime state outside immutable application files**.

The draft description should explain the concrete problem: packaged captures previously wrote inside `app/`, invalidating immutable verification, while isolated MCP startup and lifecycle tool discovery were inconsistent. The branch adds an explicit writable root, package routing, compatible isolated imports and six discoverable existing tools. Cite the real relocated station/MCP regressions and final runtime limitations. Preserve protocol revision, native asset pins and unrelated open PRs.

For private child repositories, the default Actions token may not read sibling repositories. The parent workflows accept an optional `AEGIS_SUBMODULE_READ_TOKEN` secret for an approved read-only token or equivalent GitHub App credential covering those repositories. Do not embed credentials in `.gitmodules`, workflow text, source bundles or URLs. Without access, report checkout failure rather than treating hosted acceptance as complete.

After publication: verify each exact child head and parent gitlink, run hosted acceptance on the published head, and update Conductor with actual URLs and outcomes. Do not claim target-device acceptance from hosted Linux tests.

R7: the user explicitly requested publishing exact histories and activating hosted checks. Publication is still blocked by repository creation/authenticated Git transport. Before a real Archive push record this instruction in the existing track as G1, then verify the live receiving head and exact published branch; do not infer a merge authorization. The reproducible source archive comparison is added to the existing parent workflow; no hosted run has been observed.
