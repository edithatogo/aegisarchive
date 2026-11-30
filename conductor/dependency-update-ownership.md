# Dependency update ownership

## Candidate disposition — 1 December 2026

PR #119 is reconciled from original head `fad8f218bfe704e7b8355c6750dc1c352d55dafa` onto receiving main `d3f42fcc4bed264e72b340294e0cb6bbd3986726`, preserving both histories. This implements the existing request to use estate Renovate for version updates while retaining Dependabot security handling.

- Renovate remains configured through `local>edithatogo/renovate-config`; the observed preset is commit `19c8297137dd58de7dbc83ba9de187bf7dc67e5f`, `default.json` blob `9a74537f50dd9c064fdd9be35476422efd50a8bc`. This reference remains estate-managed rather than freezing a copied preset.
- Repository `automerge=false` establishes the default, and the last catch-all package rule overrides the inherited digest/pin/patch automerge rule. Existing grouping, major-update dashboard approval, schedule and vulnerability handling remain inherited. Every dependency PR needs the project review and acceptance process.
- Dependabot's existing root Actions entry retains its schedule and cooldown. `open-pull-requests-limit: 0` disables its version-update PRs; GitHub documents security-update PRs as having a separate limit. No alert, dependency graph, security-update setting, permission or ruleset is disabled or changed.
- The local non-mergeable `ignorePaths` replaces the broad recommended preset exclusions with installed dependency and vendor trees only. Root and nested module workflows and manifests remain eligible, including the real security-tool, fuzz and WACZ requirement files under `modules/aegisarchive/tests/`. Removing the test exclusion is necessary because these are CI dependencies, not disposable test fixtures.

## Verification and remaining gates

Parsed the proposed JSON and YAML; inspected the exact shared preset and matched the committed root/nested workflow and manifest inventory against the proposed exclusions. The current inventory contains three actual test requirement files that the inherited recommended exclusion otherwise misses. No runtime dependencies, scan targets, workflow permissions or security thresholds change.

Local Renovate CLI and full preset-resolution service are unavailable. These source/configuration checks do not claim a managed Renovate dry run or successful provider execution. Before merge, confirm the managed onboarding/configuration result, actual nested extraction, exact-head independent review and all applicable hosted checks; shared offline/Qodana repairs are separate owned work. After merge verify the receiving configuration and monitor actual update creation. Rollback: revert the bounded repository overrides and Dependabot limit while retaining both parent histories.

## Primary references

- [GitHub: security-only Dependabot configuration](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/configure-security-updates): zero version-PR limit preserves security updates.
- [Renovate: package rule ordering](https://docs.renovatebot.com/configuration-options/#packagerules): later matching rules override earlier settings.
- [Renovate: match-everything pattern](https://docs.renovatebot.com/string-pattern-matching/#special-case-match-everything): the single `*` pattern covers all package names.
- [Renovate: ignorePaths](https://docs.renovatebot.com/configuration-options/#ignorepaths): this list replaces inherited exclusions.
- [Renovate: GitHub Actions file matching](https://docs.renovatebot.com/modules/manager/github-actions/#file-matching): matching includes nested workflow paths.
