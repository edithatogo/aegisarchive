# Security provider provenance repair

Scope: owner-authorized repair of code-scanning alerts [#98](https://github.com/edithatogo/aegisworkbench/security/code-scanning/98) and [#99](https://github.com/edithatogo/aegisworkbench/security/code-scanning/99), coordinated under [#117](https://github.com/edithatogo/aegisworkbench/issues/117). Observed Workbench main `d3f42fcc4bed264e72b340294e0cb6bbd3986726`; repository-standards main `37c733632899ee7d7269fbec432632c55b97800d`. No scanner rules, exclusions, enforcement inputs, permissions, runner settings or action thresholds are changed.

## Exact immutable references

| Caller | Old reference (diverged from provider main) | Proposed reference (verified ancestor of provider main) |
| --- | --- | --- |
| Offline AI security | `6e6a32f9ed6c86203bf8f314c61cc8e5daa98ab8` | `d022229e1da110be5ff44d41133bc84911ddad82` |
| Qodana OpenGrep supplement | `4057d1a05f862b62abba308c4eced9e0018ac180` | `b224309002b8d6ff2e7c5818ac9ec93f9f3aaec4` |

The old offline workflow reference has diverged (113 commits ahead, 128 behind when comparing provider main to that base); the old Qodana reference has diverged (47 ahead, 2 behind). The replacement references both have zero commits behind provider main in the equivalent comparison. The offline workflow points internally to the accepted ancestor `1f59cdf290bf8ebeba40941dd4a573db278da858`. This snapshot includes changes from the provider's accepted dependency/policy reconciliation; it is not asserted to be byte-identical to the old policy. Its exact provider [image qualification](https://github.com/edithatogo/repository-standards/actions/jobs/141863700568) passed all eight image controls; [provider PR #244](https://github.com/edithatogo/repository-standards/pull/244) is merged. This is candidate evidence, not Workbench receiver qualification or scanner vulnerability disposition.

For Qodana, the original reference and the replacement have identical entries for the entire opengrep directory (rule tree `f4fd08ffb7198fcfed0f322cf4a54a48d260b874`, qualification tree `6a1aabaa980cec97b091c02d0828ec11c54b7483`, scan_qodana.py blob `ef1b18d269d9e764b4aab1c733ca6c04baf1146d`, scan_qodana_profiles.py blob `829178c55083be160fdaf90fc767f581547c6818`) and composite action blob `786f759b750b74736aa7c19e35b8b4c6109dde2c`. The exact [provider policy gate](https://github.com/edithatogo/repository-standards/actions/runs/46404647745) succeeded. Preserve this byte-equivalent provider identity rather than introducing an unrelated upgrade.

## Remaining failures and acceptance

The receiving [offline run](https://github.com/edithatogo/aegisworkbench/actions/runs/46432341647) failed before creating jobs. The receiving [Qodana job](https://github.com/edithatogo/aegisworkbench/actions/jobs/141895107335) failed JavaScript/TypeScript profile receipt qualification (exit 2). The latter failure is independent of the provenance defect. No source exclusion, parser bypass, or conversion of strict scanner errors into success is authorized. Existing Qodana and offline security owners retain those qualification tasks.

Require exact-head workflow lint (including online commit provenance), actual offline caller execution with image/SBOM/vulnerability and application receipts, strict Qodana profile completion and applicable protected checks, independent review and current-base receiving qualification. Retain the candidate as a draft until those requirements are satisfied. Verify actual main alert records after receiving; no dismissal or assertion of closure. This repair does not authorize a release, provider promotion, runner change or new deployment. Rollback is a reviewed revert of the bounded candidate, not a relaxation of security policy.

Other observed open alerts remain separate: #95/#96 (builder digest), #10/#11 (hash-locked tooling), #44 (SAST), #1/#13/#14/#15 (governance/project maturity). Record evidence and coordinate existing owners; no metric gaming.

## Parser repair admitted on 1 December 2026 (Brisbane)

The initial byte-equivalent Qodana pin above repaired provenance but retained
the independent parser failure. Provider [PR #248](https://github.com/edithatogo/repository-standards/pull/248)
now admits the maintained OpenGrep 2.1.0 correction for the valid JavaScript
decimal conditional in the unchanged MiniSearch asset. Its history-preserving
receiving commit is `7189eee3c8197dfada5f13c9e3975806ec3f4b16`, with the same
qualified tree `a6e1e7c9f2c61206d0c89f5465f1b6398c8c2eca` as the reviewed
candidate. The provider's receiving privacy, workflow lint, Scorecard and
main code-scanning runs succeeded.

This candidate updates the Qodana caller to that accepted provider and the
upstream Linux x86 binary: 161,695,104 bytes, SHA-256
`d6a68a84c01a3d8ee933f60847decf1b4d0fd7791a26833b32b95922baf28974`.
Download size, digest and version checks remain mandatory. The complete
393-rule bundle, strict target/rule accounting, original source, licences,
permissions and diagnostic rejection remain unchanged.

Independent review of [native job 141924859711](https://github.com/edithatogo/repository-standards/actions/jobs/141924859711)
confirmed that the old engine produces two PartialParsing errors while 2.1.0
passes the decimal conditional and optional-chain controls; all 18 Python
selector and four C# predicate controls also pass. Both entrypoints and all
eight language profiles pass. The unchanged Workbench source `cfd77db8`
produced a complete 214-file/187-rule scan with zero analysis errors and
107 advisory matches (94 Python, 13 JavaScript). Those matches remain subject
to individual triage; parser completion is not a no-findings receipt.
The provider's [policy suite](https://github.com/edithatogo/repository-standards/actions/jobs/141924859653)
passed 1,002 tests with 39 declared capability skips.

## Final receiving scope and unresolved evidence

The existing offline 2.0.0 diagnostic on `cfd77db8` reported 104 targets,
ten findings, no errors and exit 1. The trusted review intentionally rejects
a changed complete-source or target digest. Freeze all integrated source,
workflow and documentation changes before collecting a new native diagnostic,
review each exact finding, and admit a separate provider policy receipt. Only
a subsequent offline-caller provider-SHA substitution is normalized by that
receipt. Do not reuse the old source hash for this changed Qodana caller.

The actual [offline qualification artifact](https://github.com/edithatogo/aegisworkbench/actions/runs/46434843356/artifacts/15385494717)
has verified ZIP SHA-256
`e23cfd018115c41272e1a455e0005481ff5fc4dfd302ed65b43dc2265519c5a1`.
Its eight standalone image controls passed. Its vulnerability snapshot has
zero Critical and 86 High package matches across 24 Debian advisories;
release qualification remains false and vulnerability review pending.
Do not describe that image as vulnerability-free or use a source repair to
claim release acceptance. Preserve the actual findings and bounded upstream
dispositions.

Builder and scanner acquisition fixes are in [#135](https://github.com/edithatogo/aegisworkbench/pull/135)
and [#134](https://github.com/edithatogo/aegisworkbench/pull/134).
Dashboard governance alerts #1/#13/#14/#15 require evidence consistent with
the repository's solo-maintainer model, genuine review history, elapsed
project age and an actual OpenSSF badge assessment. No artificial reviews,
history changes or blanket dismissals qualify them. Verify every actionable
alert against the receiving-main scan before claiming closure.
