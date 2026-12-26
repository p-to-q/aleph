# Local MLX protocol for compressed-coordinate semantic preservation

**Date:** 2026-12-23

**Status:** proposed, non-result protocol. No Stage-B task, coordinate, split, or mechanism effect has been registered or measured.

## Purpose and scope

The Stage-A Qwen3 run in [`2026-12-23-local-mlx-causal-intervention-design.md`](2026-12-23-local-mlx-causal-intervention-design.md) verifies one activation-capture and replacement path on one synthetic arithmetic pair. It does not test an Aleph coordinate, a compressed-versus-explicit prompt, a family-level effect, or a causal mechanism. Stage B should ask whether an evaluator-validated short text coordinate carries the same task-relevant behavior as a longer explicit coordinate across fresh queries and surface templates, and whether a predeclared internal-state interchange preserves that behavior beyond matched wrong-donor controls.

The first Stage-B execution should use the pinned local Qwen3-1.7B-4bit snapshot and the existing pinned MLX runtime. Other local MLX checkpoints may later receive the frozen protocol as separate model-conditional replications. Scores and raw logits must not be pooled across different tokenizers or checkpoints. This protocol uses synthetic, exact-evaluator tasks only. It does not open the protected Pilot-A scientific cohort or its denominator.

## Relationship to Aleph's fixed-target construct

This task-level study is a **secondary method probe**. It asks whether a short instruction can
preserve a rule's behavior over multiple queries. Aleph's primary construct instead fixes one target
output and searches for prompt coordinates that reproduce that output under a declared interface.
The two objects are related, but they are not interchangeable. Even a positive Stage-B result would
not estimate a fixed-target shortest-coordinate frontier, validate target-conditioned search, or
count toward the main Aleph denominator. It would support only the feasibility of a local
white-box method for comparing behaviorally equivalent instructions.

Keep the main paper's working title and target-first framing. A later local mechanism study that is
intended to inform the primary construct must pair coordinates for the same fixed target output,
include explicit reconstruction and target-blind controls, bind candidate-search and evaluator
budgets, and separate discovery from fresh confirmation. The current Stage-B protocol does not
satisfy those conditions and must be reported as a distinct secondary study.

## Prior art and contribution boundary

Activation-space prompt compression is already direct prior art. Ardoin et al.'s 2026 preprint, “Prompt Compression via Activation Aggregation” ([arXiv:2607.08399](https://arxiv.org/abs/2607.08399)), proposes compressing a fixed instruction prompt into a learned weighted sum of intermediate-layer activations and injecting the vector into an early layer. Its abstract reports under a two-percent accuracy drop relative to full-prompt processing. Aleph must not claim the first prompt-compression, semantic-preservation, or activation-compression method. The different candidate contribution, if independently confirmed, is narrower. It would measure whether a **searched discrete text coordinate** can be shorter than an explicit text prompt while preserving an exact-evaluator-defined task across unseen queries and templates, then test task-specific internal interchange as supporting evidence. This design does not learn or deploy a continuous activation compressor.

That contrast is an experimental scope boundary, not a novelty conclusion. A publication claim still requires a broader review of discrete prompt compression, instruction compression, and prompt-search methods, including methods that do not use internal activations.

Generic activation patching is also insufficient as a contribution. Zhang and Nanda (2024) show that patching localization can depend on the corruption method and metric, motivating valid matched inputs, symmetric swaps, and raw metric reporting ([arXiv:2309.16042](https://arxiv.org/abs/2309.16042)). Vaidyanathan et al. (2026) rederive activation-patching effects through mediation analysis and show that a single-component effect can contain interactions with other mediators, making attribution prompt- and context-dependent ([arXiv:2606.27510](https://arxiv.org/abs/2606.27510), NeurIPS 2026). Therefore a positive Stage-B result would identify an effect of a specified coordinate-to-coordinate intervention under the tested contexts. It would not establish an isolated semantic circuit, a unique internal code, or a general model mechanism. MIB motivates reporting intervention faithfulness separately from behavioral performance ([Mueller et al., 2025](https://proceedings.mlr.press/v267/mueller25a.html)). Causal abstraction work motivates an explicit high-level variable alignment and agreement tests before interpreting a state as a semantic variable ([Geiger et al., 2025](https://www.jmlr.org/papers/v26/23-0058.html)).

## Falsifiable question

For a pinned model and exact-evaluator task family, does an Aleph-searched short coordinate that passes development queries preserve the same task behavior as a longer explicit coordinate on untouched query inputs and surface-template families? At a preselected readout site, do their bidirectional activation swaps preserve the correct task output more reliably than matched wrong-target donors and within-family donor permutations?

This is not the claim that two hidden states are equal. The operational hypothesis is a joint behavioral and intervention result.

- **H1, behavioral preservation.** On confirmation queries, short coordinates are non-inferior to their matched long coordinates under a predeclared exact-match margin and show a prespecified reduction in coordinate token count.
- **H2, task-specific interchange.** On those same confirmation blocks, swapping the paired long-coordinate state into the short-coordinate context and the paired short-coordinate state into the long-coordinate context preserves exact task success and answer preference more than both same-family wrong-donor swaps and the frozen within-family permutation null.
- **H0 and failure outcomes.** Either hypothesis may fail. A shorter candidate that only reproduces development outputs, an effect that disappears on held-out templates, or a true-donor effect indistinguishable from wrong donors is a negative result for this protocol.

H1 and H2 are separate endpoints. A positive H1 with a null H2 supports behavioral compression on the tested tasks, not an internal-state preservation claim. A positive H2 without H1 cannot support the compressed-coordinate claim. The full proposed finding requires both gates.

## Exact-evaluator task contract

Use deterministic rule-following tasks with a frozen independent oracle. Each task family (f) defines a function (F_f(q)) from a query (q) to a finite expected output. A fixed outer prompt renderer appends the same query and answer-format suffix to each coordinate. The prompt must state or encode the rule but must not contain the current query's answer, any confirmation query answer, or a shortcut lookup table for the held-out inputs.

Initial candidate families should be simple transformations for which the longer explicit coordinate can be preflighted on the pinned model, such as bounded integer successor/predecessor, fixed modular shift, or deterministic string reversal. These are examples for development, not a frozen task set. The exact operation inventory, domains, output schema, stopping rule, and per-family acceptance rate must be fixed before discovery. A task is eligible only when its independent evaluator is executable and its long-coordinate baseline meets the predeclared development competence threshold. No family is dropped after confirmation outcomes are seen.

The oracle must be implemented independently from the model adapter and candidate generator. For every query, it returns the exact target string and a versioned predicate. Freeze output decoding and a narrow normalizer before any candidate search. The primary behavior outcome is exact evaluator pass on generated text, not teacher-forced likelihood. Logit or sequence-log-probability margins are secondary mechanism diagnostics. If the primary answer label is multi-token, keep sequence log-probability separate from single-token logit-difference strata.

The Qwen visible-output audit of the earlier local cue probe shows why the endpoint must match the construct. Several completions contained the answer string but failed the exact whole-output predicate because of punctuation or explanation, while two were incomplete under the frozen token cap. This observation does not justify changing that historical predicate. For a new task, retain exact-format validity as primary when the output contract requires a bare canonical string. If answer correctness matters independently of formatting, freeze a separate model-independent parser or blinded human rubric before generation and report it as a distinct endpoint. Do not use substring presence as a semantic-success proxy or relax the primary normalizer after seeing outputs. The finite Qwen audit is documented in [`2026-12-23-local-qwen-visible-output-audit.md`](2026-12-23-local-qwen-visible-output-audit.md).

The same query suffix and output format are used in both prompt conditions. The logical readout is the same token offset within that shared suffix. Record its absolute token index separately, since native coordinate lengths intentionally make that index differ. The position-controlled rendering below must equalize the absolute index for H2. Each rendered prompt, token sequence, tokenizer revision, answer label, evaluator version, and target map is digest-bound.

## Coordinate pair and cross-template matching

For each task family, query block, and split, freeze two coordinate conditions.

1. **Long explicit coordinate.** A fixed natural-language specification of the task rule.
2. **Short coordinate.** The shortest candidate found by the frozen Aleph search procedure that passes the exact development-query predicate, subject to the declared candidate and resource domain.

Both coordinates must induce the same evaluator-defined task on development queries. They may differ in text and token length. The short coordinate must save at least the predeclared minimum number or fraction of tokenizer-pinned coordinate tokens. Report coordinate payload length and total rendered prompt length separately. A token-count reduction alone is not called semantic preservation.

Use independent surface-template families for the short and long renderers. Rotate which renderer family hosts the short and long condition across task blocks. The same underlying rule and query are paired across conditions. Confirmation uses template lineages that were not used to write, select, or tune the development pair. Preserve family provenance so template variants descended from one source are not counted as independent families.

The native behavioral comparison uses the unpadded prompts so its token-saving endpoint reflects the actual short coordinate. Mechanistic interchange has an additional positional-identification requirement. Because coordinate lengths differ, the shared query/readout suffix otherwise occupies different absolute positions. A true-donor swap across those positions can therefore mix coordinate information with position-dependent state. Before confirmation, freeze a position-controlled diagnostic rendering that places the shared suffix at the same absolute token positions in both conditions. One feasible design inserts a fixed-length, task-irrelevant filler after the short coordinate, with the same filler inventory and placement policy across families. Validate in discovery that the filler does not materially change the short condition's baseline answer preference, and rotate at least two frozen fillers if one invariant filler cannot be justified. Report padded-intervention and native unpadded behavior separately. If no position-controlled rendering passes the predeclared validity checks, H2 is inconclusive and no cross-coordinate activation-interchange claim is made. This control does not count filler tokens as compression savings.

The short candidate is selected only by the frozen development objective and exact evaluator. Candidate length, lexicographic tie-break, search budget, and terminal-failure rule are fixed in advance. The candidate string, coordinate digest, evaluator, long reference, and template assignment are sealed before confirmation queries are released. Candidate repair after confirmation begins starts a new study version and cannot rescue the primary result.

## Independent units and split plan

Task family, task lineage, template family, query instance, target output, prompt row, model call, and random seed are distinct fields. Queries and prompts within a task lineage are nested observations, not independent samples. Template family is crossed with task family where possible. A lineage map must be based on the task generator and source/template provenance before outcomes are opened. Reused transformations, shared templates, and shared source material must be clustered together.

The primary target population is the frozen generator-defined set of task lineages crossed with the eligible confirmation-template lineages. Unless a different weighting is preregistered, average task lineages equally and average eligible template lineages equally within task lineage. Use uncertainty estimation or randomization that respects both task-lineage and template-lineage dependence. A one-way cluster analysis is insufficient when the same template lineage is reused across task lineages. Design simulation must vary the independent cluster counts and dependence in both dimensions. If either dimension has too few independent lineages for the frozen method, report cell and family estimates descriptively and label the result inconclusive.

Freeze three stages.

1. **Instrumentation development.** Verify token alignment, exact evaluator behavior, forward equivalence, same-state no-op, capture/replacement shape, failure receipts, and replay. These rows are excluded from inference.
2. **Discovery.** Tune the finite candidate grammar/search budget, choose the short-coordinate selection rule, estimate the baseline competence and intervention metrics, and choose one primary layer/readout site. Run the planned development grid, including all failures.
3. **Fresh confirmation.** Use untouched input seeds and previously unused template families. Freeze the candidate-selection procedure, selection tie-break, layer/site, evaluator, endpoints, thresholds, controls, analysis code, and full resource vector before opening this split. No prompt mutation, layer sweep, or threshold tuning is allowed after opening.

Within each split, seal expected task-lineage × query-block × template-pair × condition × control cells before execution. Confirmation sample size is determined by a family-clustered design simulation using the selected endpoint, plausible within-lineage dependence, expected failure rate, and the minimum meaningful effect. The existing Stage-A single pair and the current 16-row controlled-synthetic feasibility run do not estimate that sample size.

## Intervention and controls

For a held-out query (q), run both long and short prompts with the same pinned model and decoder. At the frozen layer, capture the residual state at the final shared query/readout suffix position. Test the long-to-short and short-to-long state substitutions. The layer and position are selected using development evidence only. Baseline, capture-only, and same-prompt no-op forwards must agree within the frozen numerical tolerance or the affected block fails.

For each direction, compare the paired true donor with all of the following.

- **No-op sham.** Reinsert the recipient's own state.
- **Matched wrong-target donor.** Donor comes from another target/rule instance in the same predeclared task family and is matched on answer type, template role, query shape, and readout position, but its correct output for the query differs.
- **Within-family permutation.** Apply a seeded derangement of donor-to-recipient assignments inside the same task-family/template block. No self-donor assignment is allowed. The permutation seed is frozen before confirmation.
- **Control layer.** Apply the same pairing at one predeclared non-selected layer.

Report per-direction output and margin changes. Preserve activation shape, dtype, content digest, norm, and paired donor-recipient displacement summaries when they can be computed without storing raw tensors. Since component effects can depend on the unpatched context, analyze family and template heterogeneity rather than presenting the strongest layer or prompt as a universal mechanism. Activation distance is descriptive and cannot be used to remove inconvenient rows or define a post-hoc subgroup.

## Estimands and decision gates

### Behavioral gate

For each task-lineage × template-lineage confirmation block, compute the paired difference between short-coordinate and long-coordinate exact-match rates on the same query inputs. The primary estimand is the equally weighted task-lineage mean of within-task equally weighted template-lineage means, with crossed task/template dependence respected in the interval or randomization procedure. Declare the non-inferiority margin and interval method before confirmation. Require the one-sided lower confidence bound to exceed the negative non-inferiority margin and require the predeclared minimum coordinate-length savings. Report every terminal failure and complete expected-versus-observed coverage. Do not substitute development pass rate or teacher-forced likelihood for this endpoint.

### Interchange gate

For each confirmation query, define a frozen task-answer preference metric (M), such as the exact correct-sequence log probability minus the log probability of a matched wrong-target output sequence. Keep the metric in one declared tokenization stratum. For recipient condition (r\in\{short,long\}), define

```text
M_true(r,q)  = M under the paired same-task donor state
M_wrong(r,q) = M under the matched wrong-target donor state
D(r,q)      = M_true(r,q) - M_wrong(r,q)
```

The primary interchange contrast is the crossed task-lineage/template-lineage estimate of the mean or median of (D), with the aggregation rule fixed before the split is opened. Interchange is evaluated only in the position-controlled diagnostic rendering described above. Both swap directions must satisfy the predeclared minimum meaningful effect, and the exact evaluator must remain passed after both paired swaps. No-op effects must remain within the instrumentation tolerance. The within-family permutation distribution is the randomization control; its seed and analysis are fixed before confirmation. A positive result requires true-donor transfer to exceed the wrong-donor and permutation controls in both directions. Numerical tolerance and minimum meaningful effect are separate quantities.

Report paired family-level estimates and intervals. Prompt rows, queries, swap directions, seeds, and repeated calls do not inflate the independent-family count. If the family count or completed coverage is insufficient under the frozen simulation or sign-based method, label the result inconclusive. Do not infer equivalence from a non-significant contrast.

## Budget and artifact contract

Account separately for discovery/search proposal calls, exact-evaluator calls, ordinary forward passes, capture passes, no-op passes, true-donor swaps, wrong-donor controls, permutation controls, generation calls and tokens, wall time, model memory, and any stored activation bytes. Include failures, retries, and blocked rows. The local logits/intervention path is a distinct access tier from black-box generation and must not be called a matched black-box budget unless the query and compute ledger explicitly reconciles it.

Each immutable receipt binds the model snapshot and tensor manifest, tokenizer and chat template, runtime versions, task/evaluator/lineage maps, prompt and query digests, coordinate length, split, donor assignment, layer/site, seed, exact output, stop reason, all costs, status, activation summaries, and analysis version. A self-excluding canonical digest and raw-file SHA-256 are verified without importing MLX. Store raw activation tensors only when a separately declared artifact, privacy decision, and storage budget justify them; otherwise retain sufficient summaries and digest identities to enable a rerun.

## Falsification and known failure modes

The protocol returns a negative or inconclusive result when any of these happens.

- The short coordinate fails the exact development predicate or loses the required held-out behavior.
- The long reference is not competent on its own development family or the task cannot be evaluated exactly.
- Apparent short-coordinate success depends on answer leakage, memorized development inputs, aliases exposed to the prompt, or a template that appears only in the short condition.
- True-donor swaps fail exact evaluation, damage correct-answer preference, or do not exceed matched wrong donors and the seeded within-family permutation.
- No-op or capture-only equivalence fails, the selected site changes after confirmation access, or hidden failures disappear from the denominator.
- Effects depend on one template, one task lineage, one query, or an unusually large activation displacement and do not replicate across the declared held-out families.
- The measured result is only teacher-forced likelihood movement, a heatmap, a strongest-layer plot, or generic activation interchange without an evaluator-validated short-vs-long contrast.
- The family count, split independence, receipt coverage, or uncertainty precision cannot support the frozen decision rule.

Even a complete positive result remains conditional on the pinned quantized checkpoint, runtime, exact task generator, evaluator, search grammar, and access tier. It cannot establish human interpretability, natural-target validity, training-data provenance, a complete circuit, cross-model transfer, or superiority to frontier API models. Those questions require separate experiments and claims.

## Minimum report

Every report must include the following.

- Model snapshot, tokenizer, chat template, runtime, task generator, exact evaluator, and all digest identities.
- Task-family and template-family provenance, independent lineage map, counts by stage, split, and stratum, and the planned-versus-observed cell grid.
- Short and long coordinate text or access-controlled digests, token counts for coordinate and total native prompt, selection budget, tie-break, target-leakage audit, and absolute-position-aligned diagnostic rendering used for interchange.
- Exact evaluator success rates for both conditions by family and held-out template, all failures, and the paired family-clustered behavioral estimate with interval and non-inferiority decision.
- Both swap directions, same-state sham, matched wrong-donor, within-family permutation, control-layer outcome, raw directional metrics, and cluster-level interchange contrasts.
- Per-condition model calls, evaluator calls, forward/generation counts, tokens, wall time, memory/storage, retries, and failures.
- A clear result state of positive under the frozen gates, negative, infeasible, or inconclusive. State the narrow inference and explicitly say that activation patching does not by itself identify a unique semantic circuit.

## Primary methods references

- Ardoin, Thibaud, Semira Einsele, Evis Bregu, and Gerhard Wunder. 2026. “Prompt Compression via Activation Aggregation.” [arXiv:2607.08399](https://arxiv.org/abs/2607.08399). Direct prior art in learned activation-space compression of fixed instruction prompts; distinguish Aleph's candidate as a searched discrete text coordinate under exact evaluation.
- Zhang, Fred, and Neel Nanda. 2024. “Towards Best Practices of Activation Patching in Language Models: Metrics and Methods.” ICLR 2024. [arXiv:2309.16042](https://arxiv.org/abs/2309.16042).
- Vaidyanathan, Sankaran, David Arbour, Aaron Mueller, Scott Niekum, and David Jensen. 2026. “The Curse of Multiple Mediators: Hidden Interaction Effects in Activation Patching.” NeurIPS 2026. [arXiv:2606.27510](https://arxiv.org/abs/2606.27510).
- Mueller, Aaron, et al. 2025. “MIB: A Mechanistic Interpretability Benchmark.” ICML 2025, PMLR 267. [Paper](https://proceedings.mlr.press/v267/mueller25a.html).
- Geiger, Atticus, et al. 2025. “Causal Abstraction: A Theoretical Foundation for Mechanistic Interpretability.” *Journal of Machine Learning Research* 26(83):1–64. [Paper](https://www.jmlr.org/papers/v26/23-0058.html).
