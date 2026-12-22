# Local MLX causal-intervention design for Aleph

**Date:** 2026-12-23
**Status:** two synthetic engineering screens have been executed. No benchmark, mechanism discovery, or scientific result has been established.

## Purpose

The six-model local probe and the corrected Qwen3 paired receipt expose prompt-conditioned behavior, token likelihoods, and ranks. Those measurements can generate hypotheses about how a fixed model responds to candidate prompts. They do not identify an internal cause.

This note defines a staged route from the synthetic prompt-sensitivity work to a falsifiable local intervention. Two Qwen3 screens now validate parts of the MLX intervention path on one addition family. A later Aleph-specific stage can ask whether short and long candidate prompts that pass the same target preserve the same answer-relevant causal variable. The structured task is a method and pipeline control. It does not substitute for a protected Pilot-A cohort or enter its denominator. A peak in a layer screen can nominate an intervention site. Localization alone will not be treated as mechanism proof.

## Stage A feasibility execution history

### Initial one-pair check

On December 23, 2026 local time, the final retained receipt records one bounded execution of the pinned Qwen3-1.7B-4bit checkpoint on the tokenizer-filtered pair `Add 1 to 2` → `3` and `Add 1 to 4` → `5`. Earlier development executions were superseded after receipt and tokenizer-validation hardening and are not included in the result. The initial two-digit examples in this proposal tokenize to multi-token answer labels under the pinned tokenizer, so they were not used. The selected answer labels each append as one context-verified token, neither answer occurs in either rendered prompt, and both chat-template inputs contain 25 tokens. Their token sequences differ at exactly one position, index 8, corresponding to the operand. The fixed intervention was zero-based transformer block 3 at final prompt position 24. The checkpoint has 28 blocks.

Ordinary and capture-only forward logits were identical for both prompts. Replacing each prompt's selected activation with its own activation also produced identical logits, with a maximum absolute difference of 0. The two directional cross-prompt swaps each moved the declared answer-versus-foil logit margin by `+0.375` toward the donor prompt's answer. Each baseline margin was negative under that donor-oriented definition, which means the unpatched prompt favored its own answer token over the paired foil. These values describe one synthetic pair at one fixed site. There was no generation, no independent evaluator call, no wrong-donor or donor-permutation control, no layer sweep, and no held-out family. The intervention-path checks passed. This is not evidence for an Aleph mechanism, model superiority, or a general representation.

The run used eight model forwards, split into two ordinary, two capture-only, two same-prompt no-op, and two bidirectional interchange calls. A deterministic addition-oracle receipt binds the two target calculations, with two checks and digest `sha256:32c5d104bc439b2a245ff6a0d84cb3155a7239f0a5753b3d39116df66fdda81c`. No generated output was scored. Runtime identity was Python 3.13.2, MLX 0.31.2, mlx-lm 0.31.3, and Qwen3-1.7B-4bit revision `3b1b1768f8f8cf8351c712464f906e86c2b8269e`. The corrected failure-inclusive receipt is `search/pilot_a/calibration/local-mlx-intervention-feasibility-20261223/receipt.json`, with canonical receipt digest `sha256:d183eb7a8f6f66f7d22e26101a39cd61e5d557c79c0e44609cf72575cbd67fe0` and raw-file SHA-256 `sha256:bbdefc95c9897afe0acc2782c6793dffd937145bab7553421bc821cb6d4c5957`. Its canonical and raw-file digests replay through the MLX-free verifier. The receipt retains prompt/tokenizer bindings, runtime and model identities, the corrected intervention code digest `sha256:8b8426cdb325e7030117ff91fa30b70fabe5c9184aeb1c61ca81cc4502a8f4f3`, continuation-context answer token IDs, answer-token margins, per-phase forward counts, and donor activation digests with shape `[1, 1, 2048]` and dtype `mlx.core.bfloat16`. Raw activation tensors were not retained. Superseded receipts had canonical digests `sha256:5e207e3bffec9b092f4c77f984663ba522f53a3f050b71e2c7b766457b70f117` and `sha256:5705245f95215b2641bfed455e19e159c2b4b68d280bd59b0a7f03127d48761f`, with raw-file digests `sha256:5a248d84504ad58a3283d1d68f1bebb5d2e2959720be812f143c05aaa6318cb9` and `sha256:a5581a64713f9113f9385d7b8560a4eb3cfff46221f0f7b19484f709fecd229b`. Those interim files were replaced in-place and are not available for replay, so only the final receipt supports the reported run details.

### Broader one-family screen

A subsequent frozen 24-cell screen used six recipient prompts of the form `Compute a plus 1`, primary block 3 and control block 13, and two donor conditions. For each recipient, the same-answer donor was the commuted prompt `Compute 1 plus a`; the different-answer donor was `Compute a plus 2`. Each donor activation was patched into its recipient in one direction. This is a one-family engineering screen, not a cross-pair matched-donor or permutation design. It passed capture-only and same-prompt no-op controls in all cells, with 168 total forwards and zero failed rows. The exact receipt is `search/pilot_a/calibration/synthetic-qwen3-interchange-20261223/receipt.json`; its canonical digest is `sha256:510a7de78aed6645f2871b4aa935b62d09cee434b677f53a2062e1ec051f3229` and raw-file SHA-256 is `sha256:97e927e483d032871abb60980053f27ab8bc708a341e94e7dad97c9e10fe0316`. Replay and source digests verify.

The finite answer-minus-foil changes were mixed and at most `0.25` in absolute value. At block 3, same-answer donor changes were positive for 2/6 operand values, zero for 3/6, and negative for 1/6. Wrong-answer donors were positive for 1/6, zero for 2/6, and negative for 3/6. At block 13, the corresponding same-answer counts were 1/6 positive, 1/6 zero, and 4/6 negative. Wrong-answer counts were 2/6 positive and 4/6 negative. The six values share one task family and are not independent units. The broader screen does not produce a stable direction or identify an intervention site.

The next experiment should first establish reliable baseline answer preference across a frozen development set with independent task and template families, then add cross-pair wrong-donor and permutation controls, freeze one candidate location, and reserve untouched confirmation blocks. The current single-family screens are sufficient for instrument feasibility only. They do not supply an activation effect for the paper's scientific evidence.

## Research question

For one frozen local checkpoint, does exchanging a pre-specified internal state between matched target-blind prompts move the model's answer preference toward the answer implied by the source prompt? Does this effect persist on held-out task and template families, and does it exceed sham and mismatched-donor controls?

The initial scope is the pinned Qwen3-1.7B-4bit snapshot, MLX 0.31.2, and mlx-lm 0.31.3. This makes any follow-up result conditional on that quantized snapshot and runtime. The five other complete local MLX checkpoints are later replication candidates. Their absolute logits are not pooled or ranked across tokenizers. The installed pinned `mlx_lm.models.qwen3.Model` forward path was inspected, and the probe mirrors its embedding, causal-mask, transformer-block, normalization, and tied-output sequence. One live capture-only replay, same-prompt no-op replay, and both directional substitutions completed with exact baseline-logit agreement at the frozen tolerance. That verifies this single adapter path and receipt, not hook safety in general, correctness at other sites or checkpoints, or a scientific mechanism.

## Proposed Stage A family-blocked follow-up

### Stimuli

Use a deterministic structured task with a separately implemented answer oracle. A compact first task can use two-digit addition prompts such as `Add 3 to 26.` and `Add 3 to 27.`. Their target answers are `29` and `30`. These are examples only, not a frozen stimulus set. The pre-run generator must retain only pairs where both answer strings each tokenize as one answer token under the pinned tokenizer. Each clean/counterfactual pair uses the same frozen surface template and replaces one operand with a same-length value sampled from the same predeclared operand distribution. Both members remain valid task prompts. The pair is run in both directions, so each member serves once as source and once as destination. This adapts symmetric token replacement to the task. It aims to avoid obviously out-of-distribution corruption but does not establish that the model's training distribution is matched.

For interpretation across families, define the sampling frame before building pairs. A family ID must identify an independently specified task-generating rule and its source/template lineage, not an operand pair or paraphrase. Multiple pairs drawn from one addition generator are repeated observations within that family. Do not count packages as independent if they reuse a task generator or template lineage. If either dimension is reused across packages, model the resulting crossed dependence or limit inference to the observed finite packages. Either freeze a finite, explicitly weighted set of task families and limit the estimand to that set, or sample family definitions from a predeclared generator distribution and justify inference to that distribution. If the study keeps addition as its only task family, report the finite task results without a population-level family interval.

The task generator must select pairs before any model execution. The frozen design must predeclare an adequate set of task families and prompt-template families, then use a recorded tokenizer-only filter to make the primary answer labels single-token. It must verify all of the following for each pair.

- The source and destination prompts have equal rendered token counts and an explicit token-position alignment.
- Neither answer string appears anywhere in either rendered prompt.
- The two answer labels are each one token under the pinned tokenizer for the primary logit-difference endpoint. Multi-token answers may be retained in a separate secondary stratum using sequence log-probability, with no pooling across the two scales.
- The evaluator derives each answer from the structured operands and operation. It does not use generated output or model logits to define the answer.
- Task family and surface-template family are separate identifiers. Confirmation templates and operand blocks are held out before the discovery run.

The examples above illustrate the structure. The actual operand list, surface templates, tokenizer filters, and split must be frozen in a canonical manifest before generation. If the model cannot reliably solve both members of a paired contrast, that contrast cannot be used to estimate intervention faithfulness.

### Clean and counterfactual conditions

For each frozen pair, call the source prompt `x_a` with answer `y_a` and the destination prompt `x_b` with answer `y_b`. Both are valid prompts generated from a shared task grammar, with the same rule, format, answer type, and output cap. The intended counterfactual changes only the task value needed to change the correct answer. Their probability under the model's unknown training distribution is not observed, so the study will not label them matched-distribution examples as an established fact.

The initial intervention site is a residual-stream state at the final prompt position. A secondary, separately declared site may be the final token of the changed operand span. The first site tests answer-conditioned state at the model's readout boundary. The second tests whether the input-value token carries a transferable contribution. No site may be selected by viewing the confirmation split. Site selection identifies where an intervention has an effect under this setup. It does not by itself show that the site implements a human-understandable variable or a complete circuit.

The runner first verifies that instrumented and uninstrumented forward passes produce the same baseline logits within a predeclared numerical tolerance. The no-op intervention that copies a destination activation back into the same destination must also preserve those logits within tolerance. Failure of either check stops the run.

## Causal intervention and controls

On a discovery split, sweep a predeclared set of layer and position combinations. Freeze at most one primary location and one optional adjacent-layer window before opening fresh confirmation prompts. The sweep is exploratory and is excluded from confirmatory inference.

For a source-destination pair, cache the source activation at the selected location. Run the destination prompt while replacing the destination activation at that location with the source activation. Also run the reverse intervention. Keep all token positions aligned by the frozen manifest. Both swaps are primary. The source-answer margin should move toward the source answer in each direction, with the sign reversed for the reverse swap.

Run these controls for every confirmation pair.

1. **No-op sham.** Reinsert the destination activation into the destination pass.
2. **Matched wrong donor.** Use an activation from another held-out pair matched on template family, token count, answer token length, and position, with a different answer.
3. **Donor permutation.** Permute source activations across matched pairs using a seed frozen before the confirmation pass.
4. **Non-selected layer.** Apply the same operation at a predeclared control layer.
5. **Behavior-only baseline.** Run each source and destination prompt without patching and retain their original outputs.

Do not use Gaussian activation noise as the primary corruption. Zhang and Nanda report that activation-patching localization can vary with corruption method and metric, and discuss distribution shift from noise corruption. The task-derived contrasts are valid, template-matched prompts and should be less artificial than adding activation noise, but they are not guaranteed to match the model's training distribution. The matched controls test whether the measured effect follows the paired task-answer change or arises from generic activation replacement.

## Endpoints

The primary endpoint is directional pair-specific restoration success. For source answer `y_a` and destination answer `y_b`, define

```text
LD_a,b(x) = logit(y_a | x) - logit(y_b | x)
restore_a_to_b = LD_a,b(x_b with source-a activation) - LD_a,b(x_b)
restore_b_to_a = LD_b,a(x_a with source-b activation) - LD_b,a(x_a)
wrong_donor_effect_a_to_b = LD_a,b(x_b with matched-wrong activation) - LD_a,b(x_b)
wrong_donor_effect_b_to_a = LD_b,a(x_a with matched-wrong activation) - LD_b,a(x_a)
specific_restore_a_to_b = restore_a_to_b - wrong_donor_effect_a_to_b
specific_restore_b_to_a = restore_b_to_a - wrong_donor_effect_b_to_a
```

The correct and foil answers are one-token labels for the primary endpoint. Keep two thresholds separate. The numerical tolerance `epsilon_num` is estimated from instrumentation and gates forward equivalence and no-op sham validity. It is not a minimum scientific effect. A distinct minimum meaningful specific-restoration threshold `delta_min` must exceed `epsilon_num` and be frozen using discovery data before confirmation is opened. A pair is a primary success only when both swaps execute, both specific-restoration values exceed `delta_min`, and both sham effects remain within `epsilon_num`. Any missing, non-finite, or failed intervention remains in the planned-pair denominator and counts as no primary success. This is a failure-inclusive operational estimand. Report the success rate by family block and preserve the continuous directional effects.

Let `S_f` be the number of primary-success pairs and `N_f` the number of planned pairs, including failed pairs, in family block `f`. The block rate is `R_f = S_f / N_f`. For a finite family set, the primary aggregate is `R = sum_f w_f R_f` with nonnegative, predeclared weights summing to one. For a sample of exchangeable families, use equal family weights and form uncertainty over family blocks, not over prompt rows. Do not let blocks with more generated pairs silently receive more population weight.

For each direction, also report the baseline source-destination contrast and a normalized restoration fraction when the contrast clears a threshold frozen from discovery data. For the `a` to `b` direction, define `C_a,b = LD_a,b(x_a) - LD_a,b(x_b)` and `F_a,b = restore_a_to_b / C_a,b`; define the reverse direction analogously. Preserve raw contrasts and restoration values for every pair. Do not clip the ratio, since overshoot and movement away from the source answer are informative. Multi-token answer results remain a secondary stratum based on sequence log-probability and are never silently mixed with single-token logit differences. Complete-case continuous estimates may be shown as descriptive secondary results alongside the failure-inclusive primary outcome.

The secondary behavioral endpoint is whether greedy continuation after patching exactly matches `y_a`, scored by the independent evaluator. The corresponding no-patch destination answer is retained. Every planned pair remains in the denominator. A failed generation, non-finite logit, unsupported alignment, or failed intervention is a failure state and cannot disappear from the count.

Aggregate by the predeclared task/template-family block. Prompt rows within a family are not independent replications. Report family-level paired effects and an interval only after the family count and analysis method have been justified by a design simulation. If the family count is too small for that analysis, publish per-family estimates and label the run a feasibility study.

## Split and decision rules

Freeze three namespaces before execution.

- **Instrumentation development** checks tokenizer spans, forward equivalence, tensor shape, intervention replacement, and receipt replay. It contributes no inferential rows.
- **Discovery** selects the candidate layer and position from the fixed sweep. It can generate hypotheses and tune the intervention implementation.
- **Fresh confirmation** uses new operand blocks and held-out surface-template families. It is opened once after the layer, metric, controls, and thresholds have been frozen.

Stop before confirmation if any of these conditions occur.

- The clean and counterfactual prompts fail the prompt-construction or target-leakage contract.
- Instrumented baseline logits differ from the ordinary forward path beyond the frozen tolerance.
- The no-op sham changes the answer margin beyond the same tolerance.
- Clean versus counterfactual prompts do not create a reliable answer-margin contrast in discovery data.
- The candidate intervention location is chosen after inspecting confirmation results.
- A retry or partial computation cannot be represented as a distinct failure-inclusive receipt.

The frozen discovery protocol must also declare a minimum clean-task solve rate before any layer sweep. If the pinned model does not meet that threshold, retain the rows as an unsuccessful feasibility result and do not reinterpret answer-margin movement as useful task computation.

After confirmation, retain a null or opposite-direction effect as an outcome. Do not select a different layer or metric and relabel it as confirmation. A failed confirmation can motivate a new versioned study with a new untouched split. No heatmap or strongest-layer plot can upgrade the outcome to a mechanism claim without the prespecified held-out interchange effect and controls.

## Aleph-specific extension

After Stage A passes its engineering gates, construct a separate paired study from synthetic targets where Aleph has independently found two target-blind prompts that both pass the exact evaluator. Pair a shorter candidate with a longer candidate under a frozen length definition and preserve the full discovery and confirmation budgets. Select the pair on discovery data and evaluate new target/template-family blocks in confirmation.

The mechanistic question would then be whether a pre-specified answer-relevant activation interchange transfers the intended output across the short and long prompt coordinates. The same sham, matched wrong-donor, and held-out-family controls apply. A positive result would support only the tested causal correspondence for the pinned checkpoint, candidate construction policy, and synthetic task family. It would not establish that prompt length preserves a universal representation, explain natural targets, or demonstrate an optimizer advantage.

This extension should start only after the structured feasibility stage demonstrates correct intervention execution and the candidate targets have enough independent template families. It should not add a new benchmark score to the current paper until a powered, independently reviewed confirmation is complete.

## Receipt and retention contract

Each planned source, destination, intervention, and control row records the following.

- Model identifier, immutable snapshot or full file-manifest digest, tokenizer and chat-template digests, MLX and mlx-lm versions, and Python version.
- Target, task-family, template-family, split, and pair identifiers with canonical manifest binding.
- Raw prompt and rendered-prompt digests, token IDs, aligned intervention position, answer and foil identities, and exact evaluator receipt.
- Layer, component, source row, destination row, control assignment, intervention tensor dtype and shape, and an activation-content digest.
- Baseline and patched per-answer log-probabilities, logit margin, generated continuation, stop reason, wall time, and typed failure.
- Separate baseline-forward, patched-forward, generation, and evaluator-call accounting. Hidden state storage bytes and serialization time are reported independently.
- The request ledger declares a maximum number of ordinary, donor-capture, patched, sham, mismatched-donor, and generation forwards for every pair. It records actual forward counts separately from evaluator calls and makes any instrumentation overhead visible.
- A self-excluding canonical digest and a raw-file SHA-256. Verification and replay must not require MLX or model loading.

Retain only the activation positions and components required by the frozen intervention. If raw activation tensors are retained, store them in a separate local artifact with a manifest digest and explicit dtype. The summary receipt still binds the tensor artifact without copying large tensors into every row.

The default retention policy is summary-first. Preserve rendered prompts, token IDs, model and
runtime identities, answer/foil logits, generated text, evaluator results, activation shape and
dtype, and self-excluding activation-content digests in the portable receipt. Keep raw activation
arrays only for a predeclared subset needed to audit an intervention or rerun a representation
analysis, in a separate local artifact with explicit tensor layout, dtype, serialization format,
and access controls. Do not retain hidden chain-of-thought, provider-private traces, or arbitrary
full-model dumps. A raw tensor archive is an audit aid, not a scientific result by itself. Any
inspection of query strings, attention maps, logits, or token ranks must be timestamped as a
discovery diagnostic and excluded from confirmation selection unless the field was frozen in the
protocol.

## Claim boundary

A successful held-out intervention can support a narrow causal statement about how a specified internal activation exchange affects answer preference on the frozen synthetic task and pinned checkpoint. It does not identify a complete circuit. A high-level variable interpretation requires an explicit causal model and alignment, followed by intervention agreement on combinations not used to propose that alignment.

The design cannot establish a mechanism for protected natural targets, training-data provenance, memorization, human readability, model superiority, cross-model transfer, or frontier-model behavior. It supplies an interpretable local probe that can be replicated across the six inspected MLX checkpoints after the first checkpoint passes its contract. Those replications remain separate model-conditional results.

Activation-patching effects can also depend on interactions with other mediators.
Vaidyanathan et al. (2026) rederive single-component patch effects through
mediation analysis and show that an apparent component effect can include
interactions with unpatched mediators. This further limits interpretation of
the Stage-A final-position swap to its stated context and prevents treating its
logit movement as a unique semantic code or isolated circuit.

### Estimation and stability boundary

The single-pair receipt and the 24-cell screen do not define an average
intervention effect over a target population. The `+0.375` changes are two
measurements on one synthetic pair. The 24-cell changes are repeated values
within one arithmetic family. Neither is an effect estimate with a meaningful
sampling interval. A follow-up must declare the input-family distribution and
donor/intervention distribution, then report family-level effects and
sensitivity to the frozen scoring metric. Any layer or prompt selection
remains in discovery. Fresh confirmation must use untouched family blocks.

The 2026 variance analysis of mechanistic-interpretability estimation finds
that single-input causal mediation scores can have high intrinsic variance and
that circuit-selection pipelines can amplify that variance. The later CIF
framework writes interventional fidelity as an expectation of a bounded score
over declared input and intervention distributions, and supplies confidence
intervals or anytime-valid confidence sequences when sampling is adaptive. For
the proposed Pilot-A extension, a fixed family-block confirmation with a
predeclared sample size is the simplest first route. If rows are inspected
adaptively or confirmation stops early, an anytime-valid method must replace
the fixed-sample interval.

## Method references

- Zhang, Fred, and Neel Nanda. 2024. “Towards Best Practices of Activation Patching in Language Models: Metrics and Methods.” ICLR 2024. [arXiv:2309.16042](https://arxiv.org/abs/2309.16042). They report that corruption and metric choices can change localization results, advocate symmetric token replacement for valid in-distribution counterfactuals in their studied settings, and recommend logit difference. Their findings motivate the frozen paired swaps and raw restoration values here. They do not validate this Aleph design.
- Mueller, Aaron, et al. 2025. “MIB: A Mechanistic Interpretability Benchmark.” ICML 2025, PMLR 267. [Paper](https://proceedings.mlr.press/v267/mueller25a.html). MIB evaluates localization of causal pathways and causal variables across benchmark tasks and models. It motivates reporting intervention faithfulness separately from prompt behavior. It does not establish an Aleph contribution.
- Vaidyanathan, Sankaran, David Arbour, Aaron Mueller, Scott Niekum, and David Jensen. 2026. “The Curse of Multiple Mediators: Hidden Interaction Effects in Activation Patching.” NeurIPS 2026. [arXiv:2606.27510](https://arxiv.org/abs/2606.27510). This motivates the context-specific claim boundary for a single-site patch and the need to test interactions before assigning a unique representation.
- Geiger, Atticus, et al. 2025. “Causal Abstraction: A Theoretical Foundation for Mechanistic Interpretability.” *Journal of Machine Learning Research* 26(83):1–64. [Paper](https://www.jmlr.org/papers/v26/23-0058.html). This motivates requiring an explicit high-level causal model and alignment before using a causal-variable interpretation.
- Méloux, Maxime, François Portet, and Maxime Peyrard. 2026. “Mechanistic Interpretability as Statistical Estimation: A Variance Analysis.” ICML 2026, PMLR 306:87639–87657. [Paper](https://proceedings.mlr.press/v306/meloux26a.html). This motivates reporting family-level uncertainty and selection stability rather than treating one-pair scores as fixed component properties.
- Asiaee, Amir. 2026. “Certified Interventional Fidelity: Anytime-Valid, Adaptive Evaluation of Causal Claims in Mechanistic Interpretability.” UAI 2026, PMLR 337:210–227. [Paper](https://proceedings.mlr.press/v337/asiaee26d.html). This formalizes a bounded interventional estimand and confidence sequences for adaptive evaluation. It is relevant if the later confirmation protocol allows peeking, intervention adaptation, or sequential stopping.
