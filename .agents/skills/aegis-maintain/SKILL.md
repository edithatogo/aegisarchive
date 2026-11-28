---
name: aegis-maintain
description: Inspect Aegis Workbench integrity and collection health, diagnose failures, and propose bounded maintenance or repairs. Use for suite drift, broken providers, stale derivatives, failed workflows, or requests for self-maintenance and self-healing.
---

# Maintain the suite

1. Locate the superproject and read `AGENTS.md`, `suite.json` and `conductor/plan.md`. Read the affected child instructions before editing it. Preserve the current child commit and parent gitlink as rollback references.
2. Run `python -I -B workbench.py --data-root <explicit-root> maintain --cloud-event`. Treat unknown or unavailable native capabilities as unresolved. If integrity fails, do not invoke the rejected child implementation. Inspect its diff and restore a reviewed pin or prepare an isolated fix.
3. Classify the failure as authoritative source state, disposable derived state, provider capability, or an ambiguous external effect. Reconstruct only disposable derivatives from verified active sources. For a healthy authoritative database with an inconsistent FTS5 index, an explicitly authorized `maintain --repair-derived` reconstructs the index; verify authoritative rows and source revisions are preserved. Never delete a source database, reset a provider cursor, erase a Forge reservation, weaken a hash check, or elevate privileges as a repair.
4. Reproduce one concrete failure in the owner module with synthetic or explicitly authorized evidence. Prefer existing provider and standard-library behavior. Make the smallest repair that preserves the contract; add a meaningful regression for nontrivial state or execution behavior.
5. Run the affected module tests and the parent cross-module acceptance test. Report exact runtimes and skipped native gates. Commit the child, then update the parent pin. Keep hosted CI and actual target-account qualification distinct from local success.
6. Record cause, correction, evidence, remaining uncertainty and rollback in Conductor. If the repair fails twice, stop automatic retries and create an evidence-linked proposal. Do not turn failing assertions into passing ones by reducing the requirement.

Keep reports free of raw mail, user file content, checkpoint URLs, credentials and transcripts. Scheduled maintenance may produce diagnostics; it grants no new authority to publish, merge or mutate personal sources.

Motion recording history is authoritative: inspect `health-session` and reconcile a hash or predecessor failure against an independently verified backup. Never rewrite or reset the ledger as derived repair.

Forge ledger health is structural and read-only. A failed or interrupted operation requires outcome reconciliation; an invalid ledger requires verified recovery. Never recreate an existing empty ledger or remove a reservation. Distinguish a healthy ledger containing a review hold from structural corruption.

R7: `models` audits the selected manifest without starting inference; `benchmark-compare` is an explicit regression check, not authorization to install a candidate. Rebuild only verified derived state. Keep model/runtime/host qualification and publisher signatures separate from deterministic source exports. See `docs/R7_SHARED.md`.

R8: use `regression-guard` or `evaluation-history` on comparable frozen per-case reports; a hold proposes review of regressions, not automatic installation, rollback or source mutation. Native/target acceptance remains separate. See `docs/R8_ACCEPTANCE.md`.
