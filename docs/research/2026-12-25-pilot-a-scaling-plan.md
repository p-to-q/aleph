# Pilot A scaling plan

**Date:** 2026-12-25
**Status:** planning note only. No new model calls, receipts, scientific result, or
submission-readiness decision follows from this plan.

This plan scales Pilot A in three evidence-gated stages. Every stage keeps the target
population, prompt grammar, model interface, decoder policy, evaluator, and resource ledger
explicit. A shorter prompt coordinate is a reported coordinate-length outcome. It is not a
claim of lower end-to-end inference cost unless proposal, evaluator, confirmation, generation,
and runtime costs are all accounted for against a declared reuse baseline.

## Shared contract for every stage

- Freeze target-family lineage before discovery. Record generator or source family, template
  and construction rule, target payload digest, legal/rights status, and development,
  confirmation, and optional test membership. Confirmation families and evaluator questions
  stay unavailable to discovery and candidate-proposal components until the candidate set is
  frozen.
- Separate discovery from confirmation. Discovery may propose, mutate, and score candidates
  within its declared budget. After candidate freeze, confirmation uses fresh seeds or targets,
  no post-failure replacement, and an independent receipt. Report discovery and confirmation
  estimands separately, including the discovery-to-confirmation gap.
- Match proposal and evaluator budgets across methods. Pin proposal count, branching or
  mutation schedule, evaluator calls, retries, decoding settings, and stopping rules. Keep
  confirmation calls outside the discovery envelope and report their cost separately.
- Retain failures in paired analysis. Pair methods by target, family block, model/checkpoint,
  and declared budget. Include generation, evaluator, timeout, invalid-payload, and
  confirmation failures in denominators and show paired deltas with uncertainty rather than
  silently dropping failed rows.
- Freeze candidates before fresh confirmation. Archive every terminal candidate and the
  selection rule, then confirm the frozen selection without adaptive replacement. A finite
  exhaustive optimum is exact only over the declared finite grammar and deterministic pinned
  interface, or is an empirical optimum on a frozen finite seed set. Stochastic fresh samples
  remain estimates with confidence intervals.
- Bind model, checkpoint or service identity, tokenizer or chat template, decoder/runtime
  versions, resource budget, evaluator version, source code, and all artifact digests in
  receipts. A hosted alias without an independently recorded service identity is not a
  checkpoint receipt.

The current paired estimator preserves explicit terminal states and refuses to emit an effect
when any family has incomplete paired coverage. It does not yet implement the protected-cohort
protocol's proposed binary endpoint, where an explicit terminal method failure scores zero for
confirmed success. That endpoint needs its own versioned analysis rule and estimator. Missing
expected rows or unbound receipts remain integrity defects and cannot be converted into observed
zeros.

## Candidate empirical questions

The primary paper claim should come from a predeclared contrast that survives fresh,
failure-inclusive confirmation at the target-family level. Three candidate questions are ready
for later operationalization.

1. Do exact, semantic, or behavioral criteria change the measured prompt-coordinate frontier or
   method ordering beyond a predeclared practical margin?
2. Does discovery selection optimism change candidate reliability or method ordering on fresh
   confirmation families?
3. On common support, do readable and raw coordinates differ in transfer performance after source
   fidelity, visibility, length, and method budgets are matched?

These are questions, not current findings. Each needs its own estimand, independent family unit,
resource envelope, uncertainty method, and practical margin. If an interval is wide, the result is
inconclusive. A calibrated negative result is available only when the interval excludes the
predeclared practically important effect. A reusable benchmark instrument is scientifically
motivated only when it makes at least one such contrast identifiable and changes an interpretation
or ranking. Its schema, leaderboard, and replay machinery are engineering prerequisites.

## Stage 1 — local MLX mechanism and plumbing pilot

Use the existing local MLX adapters to validate coordinate handling, target-visible and
target-blind controls, evaluator binding, activation-interchange plumbing where applicable,
and complete failure retention. Keep this stage on a small, predeclared synthetic cohort with
independent target-family lineage for any held-out confirmation split.

**Can support:** a reproducible engineering protocol, receipt integrity, bounded fixed-grid
descriptions, and hypotheses about prompt sensitivity or a specified internal-variable probe.
It can support a finite-oracle result only when the grammar, decoder, and criterion are fully
enumerated under the pinned deterministic interface.

**Cannot support:** a model ranking, a population reliability claim, transfer, a causal or
general mechanism claim, a benchmark score, natural-target accessibility, or a net cost-saving
claim. One toy family, one checkpoint, or a target-blind descriptive grid is not confirmatory
evidence.

## Stage 2 — multi-model open-checkpoint replication

Expand to multiple legally usable open checkpoints and architectures, with architecture-
specific adapters where needed. Freeze the same target-family blocks and matched method budgets
before running each checkpoint. Replicate the discovery/freeze/fresh-confirmation sequence per
checkpoint, preserve failed rows, and bind complete snapshot, tokenizer, runtime, and producer
source identities. Report checkpoint-level frontiers and a hierarchical or family-blocked
summary rather than treating quantizations as independent architecture replications.

**Can support:** bounded cross-checkpoint reproducibility, criterion-specific differences under
matched budgets, and a controlled synthetic-population measurement if independent families,
powered fresh confirmation, and denominator-complete receipts pass their gates.

**Cannot support:** universal model behavior, natural-text or memorization claims, broad
frontier-model conclusions, or causal mechanism transfer from one architecture. A larger grid
alone does not turn calibration observations into a benchmark result.

## Stage 3 — hosted frontier-model confirmation

Run only after the target payloads and service terms are legally cleared and the access regime
is declared. Use the same frozen target-family lineage, matched proposal/evaluator budgets,
candidate freeze, and fresh confirmation design as Stage 2, while separately recording service
model identifiers, API/runtime versions, request limits, pricing or quota, retries, and outage
states. Keep black-box observations separate from local white-box logits or activations, and
do not infer hidden mechanism from hosted outputs.

**Can support:** an access-regime-specific confirmation of the declared estimands and bounded
cross-model replication, with uncertainty and a complete end-to-end cost ledger if that ledger
was preregistered and observed.

**Cannot support:** claims about inaccessible internals, unqualified transfer to all frontier
models, or net monetary/inference savings from coordinate length alone. A hosted run without
fresh confirmation, rights-compliant payloads, or a stable service receipt remains calibration
or an operational observation.

## Publication decision rule

Call the artifact a **benchmark-as-protocol** only when a reusable release includes a frozen,
rights-compliant cohort, explicit target-family lineage, matched baselines, denominator-complete
failure-inclusive receipts, held-out confirmation, replay tooling, and documented maintenance
and contamination policies. Before those gates pass, use “protocol,” “benchmark instrument,” or
“measurement plan” and keep the title conditional.

Call the paper a **measurement/mechanism paper** when the evidence instead supports a clearly
scoped estimand and interpretation. A measurement paper needs independent families, powered
fresh confirmation, cross-model replication, uncertainty, and construct-validity evidence. A
mechanism paper additionally needs architecture-appropriate controls, intervention or causal
tests, untouched confirmation families, and a predeclared mechanism contrast. Neither label
permits an unqualified “first prompt-compression benchmark” claim or a readiness claim from
Stage 1 or Stage 2 calibration alone.

## Blockers for ICML, NeurIPS, or ICLR-level evidence

1. Independent target families and a legally reviewed, rights-compliant payload store.
2. Preregistered estimands, method budgets, failure handling, multiplicity or uncertainty plan,
   and a frozen analysis archive.
3. Powered fresh confirmation after candidate freeze, with no post-failure replacement and
   confirmation identities hidden from discovery.
4. Blinded human validity assessment whenever readability, semantic target-link, or human
   usefulness is a headline construct.
5. Cross-model and, where relevant, cross-architecture replication with complete checkpoint or
   service/runtime receipts and access-matched baselines.
6. End-to-end cost accounting if resource savings are claimed, including search, evaluation,
   confirmation, input/output generation, and runtime costs plus an explicit reuse break-even.
7. A public replay package with source, configuration, per-row artifacts, digest verification,
   and a policy for benchmark reuse and adaptive holdout protection.

Until these blockers are cleared, the defensible output is a bounded engineering protocol and
research plan. Current local receipts do not establish scientific readiness.

## Related protocol notes

- The [local model inventory](2026-12-23-local-model-inventory.md) records the bounded store
  coverage, current snapshot identities, and the six existing target-blind receipts.
- The [local MLX mechanism plan](2026-12-23-local-mlx-causal-intervention-design.md) separates
  exploratory logits and activation screens from a future family-blocked causal confirmation.
- The [frontier API replication plan](2026-12-22-frontier-api-replication-plan.md) defines hosted
  model roles, matched budget fields, physical-attempt receipts, and the offline-to-protected gates.
- The [protected cohort protocol](2026-12-22-stage2-cohort-and-provenance-protocol.md) and
  [power audit](2026-12-22-pilot-a-power-cohort-audit.md) describe family lineage, rights and
  contamination evidence, and the limits of current cohort-size information.
