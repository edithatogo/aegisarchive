# Graph keyboard focus regression

Status: **test-only candidate; hosted RED evidence required before the UI fix**.

## Scope and ownership

G1 is covered by the owner's instruction to use Ponytail and proceed with the
remaining accessibility and product qualification work. Parent and rollback
revision: `4d7de6ada6d28e27270e5ee30e0717fbae6a5ea4`. This bounded successor to
merged [#127](https://github.com/edithatogo/aegisworkbench/pull/127) is coordinated
in its [ownership comment](https://github.com/edithatogo/aegisworkbench/pull/127#issuecomment-7287691705).

This increment owns only `scripts/workbench_browser_acceptance.cjs` and this
record. Other interface, documentation, accessibility and security owners retain
their work. No UI implementation, shared workflow, dependency, publication or
provider change is included.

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
the detail and Back controls without an explicit focus transition. This is a
source-supported risk; the regression must demonstrate the behavior in an actual
browser before the UI is changed. No rendered failure or pass is claimed here.

Local `node --check scripts/workbench_browser_acceptance.cjs` and
`git diff --check` passed on Node `v24.22.3`. The coordinating lane found the local
browser unavailable: its download returned HTTP 403 and the Chromium binary was
missing. Syntax checks do not replace browser evidence.

The existing Browser capture acceptance matrix runs
`node ../../scripts/workbench_browser_acceptance.cjs` from the Archive module on
Linux, macOS and Windows. Obtain the exact test-only head's failing job log,
then implement the smallest owned focus repair and repeat the same assertions.
Require all applicable checks, independent exact-head review and receiving-main
qualification before integration. Screen-reader assessment, broader WCAG
conformance, native managed-device acceptance and release qualification remain
separate gates.
