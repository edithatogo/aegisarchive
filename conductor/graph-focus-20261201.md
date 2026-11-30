# Graph keyboard focus regression

Status: **three-platform failure reproduced; focus repair awaiting exact-head qualification**.

## Scope and ownership

G1 is covered by the owner's instruction to use Ponytail and proceed with the
remaining accessibility and product qualification work. Parent and rollback
revision: `4d7de6ada6d28e27270e5ee30e0717fbae6a5ea4`. This bounded successor to
merged [#127](https://github.com/edithatogo/aegisworkbench/pull/127) is coordinated
in its [ownership comment](https://github.com/edithatogo/aegisworkbench/pull/127#issuecomment-7287691705).

This increment owns only `scripts/workbench_browser_acceptance.cjs`,
`ui/app.js`'s graph focus transitions and this record. Other interface,
documentation, accessibility and security owners retain their work. No shared
workflow, dependency, publication or provider change is included.

## Acceptance

Extend the existing real Playwright graph scenario with its fictional Water
report. Activate the graph node with Enter and require focus on its detail
heading. Tab to **Inspect response JSON**, open and close it with Enter, then Tab to
**Back to graph results**. Enter must return focus to the originating node.
Typing `water` into the graph filter must retain focus and the complete input.

Keep all nine existing workflow scenarios and assertions, the requested Chromium
sandbox, strict application CSP, exact-loopback network boundary and blocked
fictional portal navigation. Failure output remains fixed stage names,
allowlisted categories, counts and DOM booleans; no page text, URLs, credentials,
screenshots or traces are emitted.

## Verification and remaining gates

Source inspection found that `renderGraph` removes the activated node and creates
the detail and Back controls without an explicit focus transition. The initial
test-only commit preserved the implementation until actual browser execution
confirmed the failure below.

Local `node --check scripts/workbench_browser_acceptance.cjs` and
`git diff --check` passed on Node `v24.22.3`. The coordinating lane found the local
browser unavailable: its download returned HTTP 403 and the Chromium binary was
missing. Syntax checks do not replace browser evidence.

The existing Browser capture acceptance matrix runs
`node ../../scripts/workbench_browser_acceptance.cjs` from the Archive module on
Linux, macOS and Windows. Repeat the same assertions on the repaired exact head.
Require all applicable checks, independent exact-head review and receiving-main
qualification before integration. Screen-reader assessment, broader WCAG
conformance, native managed-device acceptance and release qualification remain
separate gates.

## Reproduced failure and repair

The test-only head `20c9e861f368204e2863f541d655e8c69ce37b3f` failed at
`graph keyboard detail focus` in the actual
[three-platform browser run](https://github.com/edithatogo/aegisworkbench/actions/runs/46483928852):
[Linux](https://github.com/edithatogo/aegisworkbench/actions/runs/46483928852/job/142078305953),
[Windows](https://github.com/edithatogo/aegisworkbench/actions/runs/46483928852/job/142078306645),
and [macOS](https://github.com/edithatogo/aegisworkbench/actions/runs/46483928852/job/142078306646).
Each decoded log reports the same assertion failure after successful Archive
capture: navigation and script HTTP 200, eight successful API responses, no
failed or blocked request and no page error. The detail table rendered; the
heading was not focused. Later Back/filter assertions had not yet executed.

The repair focuses the newly rendered detail heading with `tabIndex=-1` and
restores focus to the same node ID when Back renders the results. Normal filter
rendering supplies no focus ID and leaves the filter input focused. This reuses
native focus behavior; it adds no component, dependency, action or privilege.
The exact regression assertions and nine existing workflows remain unchanged.
Local syntax and applicable staged hooks pass; actual repaired-head browser
acceptance, independent review and a new complete-source offline receipt remain
required. The earlier receipt cannot qualify changed UI or documentation bytes.
