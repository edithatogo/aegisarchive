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
