# Live security metadata reconciliation

Status: implemented locally; independent exact-head review, hosted checks and
the new source-bound offline review remain pending. This task does not establish
release readiness or close security findings.

## Scope and ownership

The user authorized continued Aegis Workbench engineering and documentation
work, then instructed "Use @Ponytail and proceed". That authorization supplies G1
for this bounded task, coordinated in [#117](https://github.com/edithatogo/aegisworkbench/issues/117#issuecomment-7287618612).
Base: `4d7de6ada6d28e27270e5ee30e0717fbae6a5ea4`.

Only root `security-insights.yml` and this record are owned here. Preserve the
Archive module copy, package identities and histories. README/support, the R12
plan, beta ledger, accessibility track, runtime, workflows and provider policy
remain with their existing owners. No protection, permission, release, Pages,
alert-disposition or provider-promotion change is included.

## Correction

- Use the canonical Workbench identity and live repository/policy/license URLs.
- Distinguish the standard-library core from optional runtime/model/provider
  dependencies and scoped scanner coverage; remove unverified hosting-setting
  and complete-security implications.
- Correct the declared 2.2.0 schema's vulnerability-reporting `policy` key and
  required contact `primary` field. Classify CodeQL as SAST and record its
  existing scheduled/manual integration. Reference the actual rule configs.
- Omit optional scanner versions where only an action revision is pinned.
  Empty `results` objects do not invent in-toto attestations from workflow logs
  or SARIF files.

## Verification

The authoritative [OpenSSF v2.2.0 schema](https://github.com/ossf/security-insights/blob/701ac2a02ef17fc8b316f5df685428773c51372a/spec/schema.cue)
has SHA-256 `4e4b61470b5484fc8969f2a8a77ffbe0712a7c8a870c2079188f246c14cd58b1`.
Validation used the official [CUE v0.18.0 Linux amd64 release](https://github.com/cue-lang/cue/releases/tag/v0.18.0),
whose downloaded archive matched its published size of 10,364,639 bytes and
SHA-256 `6f763cc20c42174344fbead70737714d63a50c3fa7ec71179e67974c4f9c5f81`.
The schema and validator stayed outside the repository; no dependency was added.

```sh
cue vet schema.cue security-insights.yml -d '#SecurityInsights'
git diff --cached --check
```

The original manifest failed CUE validation with the disallowed
`project.vulnerability-reporting.security-policy` field and incomplete
`repository.core-team.0.primary`. The corrected manifest validates with exit 0.
YAML parsing succeeds. The canonical repository and header source responded
successfully; the pinned SECURITY.md and LICENSE targets were independently
retrieved through the GitHub connector. The rule-config paths and action pins
match the accepted source. The preserved Archive metadata remains blob
`fd1767d5392d3e51136715f7674cb50b3cc94ace`.

This is metadata validation, not application or target-platform qualification.
Required baseline/hooks and hosted outcomes must be recorded separately against
the final candidate; no runtime test or new security assessment is claimed here.

## Remaining gates and rollback

The offline provider binds the complete tracked source tree, including these
documentation/metadata bytes. The accepted review for base source digest
`30f95ae301eef30fd671888de56e90b7cae72170f4aeb2582f2d702891bc3a43`
does not qualify this changed tree. Freeze the candidate, obtain the existing
provider owner's independent exact-source receipt and repeat the enforced
receiver gate. Do not change scanner rules, hashes, target coverage or pass
criteria to avoid that dependency.

Require independent exact-head review, no unresolved findings, all required and
applicable checks and accepted receiving-main qualification before advancing.
Actual dashboard alert and image-vulnerability dispositions remain separate.
Rollback is a revert of this two-file task, preserving all earlier histories.
