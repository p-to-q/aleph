# Next five experiments for Typed Inverse Access

Last reviewed 2026-12-22. This is an execution plan, not a result. The checked-in Stage-1 bundle remains calibration-only and is excluded from every scientific denominator.

## Shared rules

Every arm freezes a private target store, target-set digest, evaluator protocol digest, model/tokenizer/runtime identities, vector budget, seed schedule, and candidate-selection rule before execution. Rows remain in the archive when a method fails, is unavailable, or is ineligible. A scientific numerator is computed only over the declared denominator for that experiment. Discovery candidates are frozen before confirmation. Length, evaluator reliability, readability, transfer, and provenance are separate fields and are never collapsed into one headline score.

## Experiment matrix

| Experiment | Primary estimand and denominator | Required baselines | Failure interpretation | Evidence needed for the paper |
|---|---|---|---|---|
| 1. Finite-domain exactness | For each finite grammar and target, the difference between the best feasible coordinate found by Aleph and the exhaustive optimum under the same criterion. Denominator is every declared target × grammar cell, including cells with no feasible candidate. | Exhaustive oracle, random enumeration, explicit reconstruction. | No feasible candidate is a valid zero-feasibility cell. Search timeout or parser failure stays failure, never imputed as an optimum. | A bounded exactness theorem plus replayable exhaustive receipts. This supports finite-domain certification only, not natural-language global minimality. |
| 2. Matched-budget coordinate comparison | Paired difference in evaluator reliability and coordinate length between readable search, raw-coordinate/MiniPrompt, explicit reconstruction, and random control at each vector-budget rung. Denominator is every target × seed × method unit declared in the archive coverage spec. | Closest white-box raw baseline, readable arm, explicit reconstruction, random control. | Missing or blocked method makes the paired block inconclusive. Report complete coverage and all failed rows. | A fresh confirmation effect with an exact paired interval that survives failure-inclusive analysis. This is the minimum evidence for a benchmark-as-instrument claim. |
| 3. Criterion sensitivity | Within-target change in the selected frontier when the evaluator criterion changes among exact, structured, behavioral, and refusal families. Denominator is every target represented in all criterion arms, stratified by family. | Same search policy and budgets across criteria, plus criterion-blind random control. | A criterion-specific parser failure invalidates that cell, not the whole target. Pooling criteria is prohibited. | Shows whether the typed coordinate measures a stable object or merely exploits one evaluator. Supports criterion-sensitive frontier claims. |
| 4. Selection and confirmation stability | Probability that a discovery-selected candidate remains eligible and reliable on fresh confirmation, paired by target and method. Denominator is every frozen discovery candidate × fresh confirmation repeat, with ineligible and failed repeats retained. | One-shot selection, fixed candidate baseline, raw/readable matched arms. | Candidate drift, target leakage, or confirmation failure is a negative result. Do not replace failed candidates after freeze. | A statistically identified discovery-to-confirmation gap, or a calibrated null result. This is the key test of selection-aware measurement. |
| 5. Cross-model and human validity | Transfer delta across a second model and blind human readability preference conditional on evaluator eligibility. Denominators are separate: all eligible target × model pairs for transfer, and all randomized human panel judgments for readability. | Pinned Qwen3-1.7B plus a second local model, raw/readable pair randomization, decoy panel, human majority and inter-rater reliability. | Model unavailable, tokenizer mismatch, or human disagreement is reported as blocked/uncertain. Human preference cannot be used to rescue a failed evaluator result. | Only a replicated transfer or readability effect, with independent model and blind panel, supports claims beyond protocol infrastructure. |

## Publication gates

- Experiments 1 and 2 are required for a main paper centered on measurement. Experiment 1 supplies a bounded correctness anchor. Experiment 2 supplies the matched comparison and denominator discipline.
- Experiment 3 is required if the title or abstract uses “typed,” “criterion-sensitive,” or “multi-axis frontier.”
- Experiment 4 is required before claiming that the protocol measures a robust coordinate rather than a selection artifact.
- Experiment 5 is required before claiming cross-model transfer, human readability, or deployment relevance. Without it, those axes remain planned analyses.
- A null result is publishable only when the declared denominator is complete and the closest baselines ran under the same vector budget. A positive result is insufficient if any arm has hidden blocked rows or post-selection replacements.

## Current readiness

The repository has protocol infrastructure and a deterministic Stage-1 calibration archive. It does not yet have a scientific denominator, fresh private confirmation, a second model, or a blind human panel. The next executable gate is to construct and independently review the private target store, then run Experiments 1 and 2 without changing the frozen identities after discovery begins.
