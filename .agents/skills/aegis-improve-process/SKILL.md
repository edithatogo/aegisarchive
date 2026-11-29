---
name: aegis-improve-process
description: Analyse explicit task observations, create XES or OCEL event models, examine process variants and develop testable improvement hypotheses. Use for time-in-motion, task/process mining, waiting analysis and root-cause investigations.
---

# Improve a process from evidence

1. Read Motion's README and capability manifest. Confirm the selected observation window, actor/object definitions and permitted source. Use synthetic or explicitly authorized artifacts. CES is unresolved terminology; use the documented XES and OCEL formats without claiming a CES standard.
2. Run Motion's `analyse` command into a new run ID. Keep input digest, corrections, output hashes and excluded/unknown intervals. ActivityWatch focus is context, not proof of a semantic task or completion. Do not substitute elapsed time for measured labour or double-count overlapping intervals.
3. Choose a case perspective for XES or interacting-object perspective for OCEL. Preserve event/object/source links and basis. For advanced discovery or conformance, use the pinned qualified Rust4PM adapter when available; report it unavailable otherwise. Do not invent a mining engine to bypass a missing provider.
4. Describe variants, waits, handoffs and repeated anomalies with source references. Form at least one competing explanation for a proposed root cause. Stratify by measured workload/resource/context where justified. Association, process adjacency, timestamps and model explanations are not causal proof.
5. Define one intervention, its measurable success threshold, relevant guardrail and holdout/baseline comparison. Keep observed, assumed and simulated inputs separate. Use Dapane for qualified resource valuation and Kairos for explicit simulation only when those providers are qualified.
6. If execution is authorized, route a concrete reviewed action through Forge and preserve its receipt. Reconcile ambiguous outcomes before another attempt. Feed resulting observations back through the same source/revision contracts, then compare outcomes before updating a workflow or agent heuristic.

Record bounded improvements in Conductor, including negative results. Never change capture scope, approve new tools, relax host policy or modify tests merely to improve a metric. Leave open/censored sessions and native-device gaps explicit.

For a continuing study, use `record --session <id> --expect-revision <previous>` with an explicit cutoff, then `analyse-session <id> --expect-revision <selected>` into a new run ID. An explicit `--reference` supports exact reviewed sequence comparison; hold missing, censored or tied completion evidence. Do not promote descriptive comparisons to model conformance or causality.

For an already authorized, terminal timed Forge operation, select `receipt-motion <plan_id>` and analyse the exported attempt with Motion. Preserve the receipt hash and monotonic duration; treat the attempt as automated and never infer human active time, business completion or causality. Only explicitly reviewed commands belong in `workflow`/`run-workflow`; hold failed, ambiguous or stale steps.

Use R7 `intervention-propose` before any independently authorized Forge execution, then `intervention-evaluate` with a distinct later observed task. A timing criterion is not evidence of quality or causality. Compare held-out labelled retrieval reports only with the same corpus/cases; never promote a model automatically.
