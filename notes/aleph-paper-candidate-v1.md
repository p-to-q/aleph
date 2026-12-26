# Aleph paper candidate v1

Date: 2026-12-22
Status: research-writing candidate; no scientific result is claimed

This candidate consolidates the current positioning in `notes/aleph-final-positioning-v1.md`, the
December 22 experiment plan and literature red-team, the theory-boundary audit, and the open Pilot A
pull requests. It is intended to guide a later paper draft after the missing experiment gates pass.

## Candidate title

**Provisional, result-contingent title: Target-Conditioned Prompt Search: Measuring Typed Prompt Coordinates Across Criteria and Confirmation Phases**

Keep this title only if the paper reports criterion/interface/phase distinctions as tested axes, not
solely schema fields. If a protected primary effect is established, revise the title to name that
specific contrast. If the complete study supports a calibrated null, name the tested boundary. If
protected evidence remains unavailable, use a protocol-development title and make no empirical headline claim.

## Established facts, hypotheses, and unknowns

**Established facts** are limited to the primary-source scopes summarized below and the repository
state: Aleph has development and promotion infrastructure, but Stage-1 is calibration-only and no
protected scientific result or readiness claim is established.

The `receipt-v2-live-20261222.json` artifact is retained as historical feasibility evidence for
source commit `c5327616fb9382cef4852d1d22d130281439d1d0`, execution ID
`5d3b410f-07c3-41db-ad47-9ad2df66a950`, receipt digest
`sha256:d6e8c8810e3aada6dce49ddf3c4a58afb762cd4bfc5a19f79aa4f188c12b64ab`, and run digest
`sha256:f6a161d5c4496e83341ac38ec054477a5693ca67c4eb9e68ac68ff95e7163fad`. It is not the current
rerun. The fairness-invalid rerun associated with source commit
`3ae755dd74725c19fb8abc0b70515dc7bb5916c4` is superseded and must not be cited as a matched
comparison or scientific result.
The current budget-compliant run is
`search/pilot_a/controlled-synthetic/receipt-v3-live-qwen-budget128-probeOK-20261222.json`, bound
by the immutable execution wrapper
`search/pilot_a/controlled-synthetic/execution-v3-live-qwen-budget128-probeOK-20261222.json` to
source commit `463a57ef75bc9a777d6e234fb943ea3fed7dd286`. Its wrapper digest is
`sha256:f622507a51de34d3a9dc99c6901a1ca5b1d138fe49082af764b65795655a1cdf`, raw run digest is
`sha256:ffe468f32423dc9424f279e16c4c19e903eb456ca8b73194ba103463cc184f08`, and raw artifact digest is
`sha256:c470fe7742ca84c5bb7945511a2b98d102475fa0c8d6529d5296f0c15d804d99`. It contains 16 rows,
with 12 discovery rows and 4 fresh-confirmation holdout rows, all terminal `failed` under the exact
predicate. Replay, evaluator, seed, source-commit, and budget-accounting checks verify, while the
confirmation gate is `closed-pilot-power-insufficient`; the study is marked `scientificUse=true` and
`syntheticOnly=true` with owner-authored payloads and `protectedNaturalDataUsed=false`. This is no
optimizer-performance, scientific, natural-task, population-reliability, cross-model, or human-validity
claim.

The bounded local MLX pre-experiment also covers six complete checkpoint variants across three
base-model families. Their corrected synthetic target-blind grid has 288 completed rows and zero
exact matches; paired prompt-sensitivity receipts have 330 generation units and 624 completed
evaluator pairs. A Qwen3-1.7B query trace adds 48 completed teacher-forced target-blind diagnostics,
with first-token target rank 1 in one row. It retains target token IDs and token-level scores while
omitting hidden activations and chain-of-thought. These fixed-grid observations remain exploratory
and outside the protected scientific denominator.

A separate, larger tokenizer-conditioned position diagnostic then crossed 64 syllable-shaped
synthetic strings, six fixed prompts, and all six checkpoints. All 2,304 rows completed with zero
exact matches and no execution failures. Each row retains per-position target NLL and deterministic
top-five vocabulary traces. The first-down, second-up pattern varied from 25 to 86 of 320 fixed
target-by-prefix contrasts across checkpoints. Because the strings are not lexically screened and
the four generator families are not sampled independent task families, this remains an exploratory
output-layer probe. It provides no hidden-state, causal, compression-performance, or population
evidence. See the [full receipt and limits](../docs/research/2026-12-23-local-mlx-position-followup.md).

A Qwen3-1.7B visible-output audit replayed the 24 associative-cue, literal-copy, and neutral rows.
It reproduced all 24 earlier raw-output digests. Under the frozen exact evaluator, the association
arm still has 1/8 matches. Five of the seven nonmatching outputs visibly contain the expected target
with additional formatting or explanation, while two stop at the 16-token cap. This is a narrow
output-format audit, not an independent replication or semantic score. It reinforces that any later
benchmark must freeze exact and semantic-validity endpoints separately before model calls. The
receipt and output-level limits are documented in
[`2026-12-23-local-qwen-visible-output-audit.md`](../docs/research/2026-12-23-local-qwen-visible-output-audit.md).

**Hypotheses** are that criterion changes may alter the observed target-first frontier and that
frozen candidates may differ between discovery eligibility and independent fresh confirmation.
These remain untested claims.

**Unknowns** include whether those patterns occur on protected targets, whether they survive matched
closest-baseline comparison, whether the typed protocol changes interpretation, and whether any
narrow benchmark category is novel.

Reject “first prompt-compression benchmark” as a paper claim. A narrower category would require a
written operational definition plus a documented literature search that justifies the distinction.
Current evidence does not justify one.

Before any empirical headline or benchmark claim, the next stage must add natural legal
payloads with rights and contamination records, a second pinned model or model family, powered fresh
confirmation with preregistered independent samples and uncertainty, and blinded human validity for
surface readability and target-link constructs. The live synthetic receipt does not satisfy any of
those external-validity or construct-validity gates.

## Abstract-level framing

Language-model prompting is usually evaluated in the forward direction: a prompt is supplied and its
output is scored. We propose to study target-conditioned prompt search, an inverse measurement problem
that starts from a declared target and finds prompt coordinates under a fixed model interface, evaluator
criterion, and resource budget. Most prompt-compression benchmarks instead shorten a supplied source
prompt or context while preserving downstream utility, so Aleph should not present those operations as
the same task. We introduce
a typed, failure-inclusive protocol that would keep target and criterion identity, model and
tokenizer, search budget, candidate-selection phase, and fresh confirmation evidence linked in a
replayable archive. The planned empirical question is whether changing the acceptance criterion
changes the observed target-first frontier, and whether candidates selected during discovery retain
their declared reliability under independent confirmation. The planned study would compare matched
search conditions against explicit reconstruction, target-blind controls, finite-domain enumeration,
and the closest applicable target-first raw-coordinate baseline. It would treat exact, structured,
semantic, and behavioral criteria as separate estimands, retain blocked and failed cells in the
declared denominator, and report coordinate length alongside reliability and resource use. Prompt-coordinate
length is a separate estimand from end-to-end lifecycle cost. Any claim about savings would require a
ledger for proposal/search, evaluator, confirmation, input/output generation, runtime, retries, hardware,
and billed cost, plus a predeclared break-even reuse count against an explicit baseline. Without that
evidence, claims are restricted to coordinate length, reliability, and legibility. Such a protocol could
supply finite-domain certificates only where exhaustive enumeration applies. Any natural-language shortest-found value is
conditional on the searcher, budget, tokenizer, candidate archive, criterion, and confirmation
procedure. The study will report its primary contrast only if protected targets, frozen selection,
fresh confirmation, and complete denominator coverage are established. The present repository
contains calibration and measurement infrastructure, but no such result is yet available.

## Contribution matrix

| Candidate contribution | What the paper may claim if completed | Evidence required | Current status / claim boundary |
|---|---|---|---|
| Typed inverse-access measurement contract | A target-conditioned coordinate measurement that declares criterion, interface, budget, phase, and terminal states separately | Frozen protocol and evaluator identities, complete replay, matched comparison showing the distinctions affect interpretation or decisions | Contract and promotion infrastructure are under open PRs #176–#189. Infrastructure alone is not a scientific or benchmark result. |
| Criterion-indexed observed frontier | Empirical differences between exact, structured, semantic, or behavioral feasible sets for the same target/model conditions | Criterion-specific calibration and evaluators, paired target blocks, frozen thresholds, complete failures, protected fresh confirmation | A nesting relation may be a protocol invariant. A strict natural-task difference is unobserved and conditional on sound evaluators. |
| Selection-aware confirmation | Evidence about discovery-to-confirmation retention under a declared candidate-selection procedure | Private protected target material, candidate freeze, fresh independent samples, simultaneous bounds and denominator-complete replay | The concentration argument is standard sample-splitting plus simultaneous coverage, not a new theorem. Current Stage-1 material is development-only. |
| Finite-domain exactness anchor | Exact optimum and coverage for a specifically enumerated grammar/domain | Exhaustive oracle, independently replayable receipts, declared grammar and evaluator | Supports only the finite domain. It cannot establish a natural-language global minimum. |
| Benchmark/instrument value | A useful instrument for comparing target-first coordinates if its protected, matched results change or constrain a scientific interpretation | At least one complete matched comparison, closest applicable baseline, fresh confirmation, independently reviewed targets, narrowly estimated primary contrast | Benchmark-as-instrument is conditional. Schemas, digests, receipts, and passing tests do not establish empirical value by themselves. |

Engineering protocol is the means by which observations become interpretable. The scientific
contribution, if any, is the protected empirical result or a useful calibrated null produced under
that protocol. Do not describe archive schemas, canonicalization, digest binding, CI, or reproducible
packaging as standalone scientific novelty. Cosma's July 2026 Prompting Complexity already defines
exact and behavioral shortest-prompt quantities and explicitly calls for empirical study. Aleph's
empirical protocol is distinguishable only if actual search, a faithful observed archive,
frozen-selection/fresh-confirmation separation, and construct-validity evidence are completed and
shown to change or sharpen interpretation. These are candidate contributions, not current results.

## Experiment and cohort section

### Study sequence

1. **Finite-domain calibration.** Enumerate a small declared prompt grammar for each target and
   criterion. Compare the search result with the exact feasible optimum, explicit reconstruction,
   and target-blind enumeration. Keep grammar cells with no feasible candidate as zero-feasibility
   outcomes. This is a correctness anchor, not evidence about natural-language global minimality.
2. **Primary matched target-first comparison.** On a protected target set, compare the same frozen
   search policy under preregistered criteria. The preferred primary estimand in the current
   positioning note is the paired, block-level change in the frontier across exact and
   semantic/behavioral criteria after candidate freeze and fresh confirmation. Specify one primary
   contrast, direction, practical margin, inferential unit, interval, multiplicity rule, and failure
   mapping before protected outcomes are opened.
3. **Baseline and control comparison.** Include explicit reconstruction, target-blind random or
   length-stratified controls, and a matched raw-coordinate target-first baseline. MiniPrompt/ACR is
   the closest empirical neighbor and should be used when the pinned model/interface supports a fair
   comparison. Preserve its published method separately from any audited adaptation. Match a vector
   resource budget and report forward/backward work, proposer/evaluated tokens, wall time, and memory
   as distinct accounts.
4. **Secondary validity analyses.** Evaluate search-seed stability, rank/selection changes between
   discovery and confirmation, criterion-specific failure, and cross-model transfer only as separate
   secondary estimands. Human readability requires a blinded human cohort and cannot be inferred
   from token likelihood, prompt fluency generated by the target model, or a readability proxy.
   Provenance and causal source attribution are outside the current primary paper route unless
   independently trained intervention pairs and their own inferential plan are added.

### Cohort and target construction

Use target blocks that distinguish surface familiarity from content. A planned natural-text block
contains a canonical public-domain passage, a meaning-preserving paraphrase, a newly authored or
procedurally generated topic/style/length-matched composition, and an entropy-matched or permuted
negative control. Add structured and executable targets only as separately declared strata after
their evaluators are frozen. Record source, rights, language, transformation links, contamination
review, tokenizer-specific lengths, and target-set identity. The current Stage-1 bundle contains
16 owner-authored development targets and is calibration-only. It is not the protected scientific
cohort and must not enter a scientific denominator.

For fixed-checkpoint search comparisons, pair by target block and retain each target × method × seed
cell, including timeout, refusal, invalid output, unavailable method, and no-feasible-candidate
states. For claims over model-training randomness, the independently randomized and trained sibling
pair is the inferential cluster. Candidate prompts, decoding samples, and associations within a
pair are repeated measurements, not independent model replicates. If only one checkpoint is used,
state that the result is conditional on that checkpoint.

### Analysis and reporting commitments

- Freeze target-store access, model/tokenizer/runtime, evaluator, criteria, budgets, seeds, candidate
  selection, and confirmation plan before discovery begins.
- Freeze candidates before confirmation and use fresh evidence that did not influence search or
  selection. Preserve every blocked and failed row in coverage accounting.
- Report exact, semantic, structured, and behavioral outcomes separately. Do not create one pooled
  score that hides criterion or failure differences.
- Report the observed shortest-found coordinate only as an algorithm- and budget-conditioned
  quantity. Label exact optima only for exhaustive finite domains.
- Use paired target-block estimates for fixed-checkpoint comparisons. Use cluster/hierarchical
  uncertainty when target families share templates or generators. Do not infer population effects
  from candidate or sample counts.
- Separate discovery statistics, confirmation bounds, resource use, readability ratings, and
  transfer. No post-freeze candidate replacement may rescue a failed cell.
- If target protection, denominator completeness, or fresh confirmation is absent, report protocol-
  development status only and omit empirical headline claims.

## Figure plan

| Figure | Planned content | Claim it can support | Guardrail |
|---|---|---|---|
| 1. Measurement object and phase flow | Target and criterion → budgeted discovery archive → frozen candidates → fresh confirmation → criterion-indexed observed frontier; show failures and blocked states | Defines the study object and where selection is separated from confirmation | Label the oracle finite-domain quantity separately from natural-language shortest-found observations. |
| 2. Finite-domain calibration | Enumerated feasible sets and exact optima beside search outputs across grammar/criterion cells | Correctness and coverage within the declared finite domains | Do not extrapolate to unrestricted prompt spaces. Include empty feasible sets. |
| 3. Primary criterion comparison | Paired target-block frontier contrasts with interval and all denominator states | The predeclared criterion-sensitive frontier result or calibrated null | Plot per-block outcomes and failures. Avoid a smooth curve that implies unobserved intermediate prompts. |
| 4. Discovery-to-confirmation retention | Frozen discovery eligibility/ranking versus fresh confirmation reliability, by method and criterion | Selection effect or confirmation stability under the tested protocol | Distinguish provisional discovery estimates from confirmation-supported bounds. |
| 5. Resource and baseline comparison | Reliability/length against the declared budget vector for reconstruction, controls, raw baseline, and Aleph condition | Matched-budget method comparison if complete and adequately powered | Show multiple resource accounts. Do not equate call counts with compute. |
| 6. Secondary validity panel, only if powered | Readability ratings, seed stability, or cross-model transfer as separate small multiples | Only the corresponding secondary estimand | Omit unrun or underpowered panels. Never use them to repair a failed primary endpoint. |

## Reviewer-objection table

| Likely objection | Response the paper needs | Current answer |
|---|---|---|
| “This is ACR/MiniPrompt under new terminology.” | Identify the narrow additional object, preserve a pinned closest-baseline reproduction, and show a matched result that cannot be explained by a different budget or success predicate. | The novelty boundary is acknowledged. No protected matched result is available. |
| “The coordinate is just a prompt, and the frontier is just a score curve.” | Define the target, evaluator, coordinate domain, budget, phase, and terminal state. Show criterion-indexed feasible sets and observed archive membership. | Definitions and contracts exist across research notes and open PRs. Natural-task validation remains pending. |
| “This is ordinary prompt compression or output-to-prompt inversion.” | Distinguish shortening a supplied source context from searching from a target, and distinguish recovering a historical hidden prompt from finding any typed target-satisfying coordinate. | Nagle, Cmprsr, BenchPress, GACC-Bench, and CAVEWOMAN cover supplied-context compression. output2prompt, RPE, end-to-end inversion, PTP, and PILS cover inversion neighbors. Aleph's distinction remains conditional on completed evidence. |
| “You are claiming the shortest prompt without proving optimality.” | Use “shortest found” for open natural-language search. Reserve exact optimum language for exhaustive finite domains. | This distinction is already part of the repository thesis and must remain in title, abstract, and plots. |
| “Your optimizer selected on the same data used to certify it.” | Freeze candidates and confirm with fresh independent evidence; provide simultaneous coverage and a complete frozen-candidate denominator. | Promotion and confirmation infrastructure is under review. The current development bundle does not satisfy this scientific gate. |
| “The protected targets are a tiny or biased owner-authored cohort.” | Provide independent review, rights and contamination records, target-family strata, and a preregistered sampling rationale. Use broader cohorts only when actually acquired and screened. | No legally reviewed, independently screened protected payload is currently present. |
| “A target-aware evaluator leaks the answer or rewards formatting.” | Bind evaluator and target identities, test target-material exclusivity, include target-blind controls, and separately audit evaluator validity. | Fail-closed contracts are being added, but digest identity does not prove evaluator correctness or eliminate leakage. |
| “Your baseline comparison is unfair.” | Pin method snapshots and preserve original baseline semantics. Match resource vectors and report incompatible capabilities explicitly. Include RPE only if it is reproducible under the same access and budget. | MiniPrompt reproduction and matched-budget work exist in prior notes, but the current Pilot A comparison is not complete. |
| “Your ‘typed’ contribution is software engineering.” | Show that criterion/phase typing changes empirical interpretation, prevents a concrete selection error, or yields a useful calibrated null. | At present typing is protocol infrastructure. Its empirical value is unestablished. |
| “The result generalizes beyond one model or target family.” | Add independent target families and a second model, with separate transfer estimands and uncertainty. | No denominator-complete second-model result or blind human validity result is available. Keep claims checkpoint-conditional. |
| “The theory is routine concentration and set inclusion.” | Say so. Use these as protocol support and boundary results. Claim a new theorem only after identifying and proving a genuinely additional result. | The December theory audit explicitly classifies current confirmation and frontier facts as standard/supporting, not novel theory. |
| “A public benchmark leaks held-out targets through repeated feedback.” | Keep protected confirmation private and define reuse limits. Treat public per-item feedback as retiring affected items from later holdout claims. | The current red-team already flags this reuse boundary. No reusable public leaderboard claim belongs in this paper. |
| “No result exists yet.” | Present this as a research plan until the protected experiment is complete; do not write result-shaped abstract language. | Correct. The candidate is planning language. No denominator-complete protected comparison or independent confirmation is established in the artifacts reviewed for this draft. |

## Literature boundary

- [ACR / MiniPrompt, Schwarzschild et al., NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/66453d578afae006252d2ea090e151c9-Abstract-Conference.html) ([arXiv:2404.15146](https://arxiv.org/abs/2404.15146)) is a memorization metric and direct overlap for target-first short-prompt elicitation. It is not a generic input/context-compression benchmark. Do not claim the bare inverse search as new.
- [Prompting Complexity, Adrian Cosma, arXiv:2607.06145](https://arxiv.org/abs/2607.06145), submitted July 7, 2026, directly defines exact and behavioral shortest-prompt quantities and explicitly calls for empirical study. Empirical estimation alone is not a distinction. A possible Aleph contribution depends on completed search, faithful archive, frozen-selection/fresh-confirmation separation, and construct-validity evidence.
- [Fundamental Limits of Prompt Compression, Nagle et al., NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/ac8fbba029dadca99d6b8c3f913d3ed6-Abstract-Conference.html) ([arXiv:2407.15504](https://arxiv.org/abs/2407.15504)) formalizes mapping an input sequence x to a shorter m while preserving downstream response behavior for query q, characterizes query-aware and query-agnostic rate-distortion limits, and evaluates synthetic and small natural-language settings. It is direct input-compression theory/benchmark prior art, while its source-input-shortening task differs from Aleph's inverse target-conditioned elicitation.
- [Prompt Compression in the Wild, Kummer et al., arXiv:2604.02985](https://arxiv.org/abs/2604.02985), submitted April 3, 2026, studies 30,000 queries across several open models and three GPU classes, tracking quality, latency, rate adherence, and memory. It is adjacent input/context-compression benchmark and systems scope, not inverse target-conditioned elicitation.
- [Cmprsr, arXiv:2511.12281](https://arxiv.org/abs/2511.12281), submitted November 15, 2025 and revised January 8, 2026, presents a comprehensive LLM-as-compressor benchmark over 25 open and closed models. It compresses supplied inputs and measures semantic preservation and rate adherence, so it is a close benchmark precedent but not target-conditioned prompt search.
- [BenchPress / No Mean Feat, arXiv:2510.20797](https://arxiv.org/abs/2510.20797), submitted October 23, 2025, provides a standardized context-compression suite across datasets, model scales, compression ratios, and short-to-mid-range contexts. It evaluates supplied-context compression rather than synthesis from a target.
- [The Value of a Prompt, arXiv:2608.16438](https://arxiv.org/abs/2608.16438) studies prompt value using LLM-relative probabilistic Levin-Kolmogorov complexity and probability/computation tradeoffs. This is adjacent formal scope, with a distinct stated estimand.
- [GACC-Bench, arXiv:2610.21893](https://arxiv.org/abs/2610.21893), submitted October 15, 2026, evaluates goal-adaptive compression over 500 goals, 2,571 questions, 281 contexts, and 10 compressors with evaluator questions withheld. It is a close goal-conditioned source-context benchmark, not inverse target-conditioned prompt synthesis.
- [CAVEWOMAN, EMNLP 2026, Anthology 2026.emnlp-main.1235](https://aclanthology.org/2026.emnlp-main.1235/) evaluates linguistic input and output compression on nine models and five short-answer benchmarks, including task accuracy, output agreement, and realized cost. It is adjacent multi-axis compression evaluation and reinforces the need to separate prompt-coordinate length from end-to-end lifecycle cost.
- [ProCut, EMNLP Industry 2025, Anthology 2025.emnlp-industry.20](https://aclanthology.org/2025.emnlp-industry.20/) prunes segments of an existing prompt template by attribution. It is directly adjacent to prompt compression and must be distinguished by operation, not ignored.
- [How Reusable Are Benchmarks with Richer Feedback?, arXiv:2609.32109](https://arxiv.org/abs/2609.32109) studies adaptive reuse under multi-criteria feedback, including nondominated profiles. It informs feedback-release and holdout policy, not Aleph's inverse-access construct.
- [Extracting Prompts by Inverting LLM Outputs, Zhang et al., EMNLP 2024](https://aclanthology.org/2024.emnlp-main.819/) ([arXiv:2405.15012](https://arxiv.org/abs/2405.15012)) recovers prompts from observed outputs and evaluates functional re-generation. [Reverse Prompt Engineering, Li and Klabjan, EMNLP 2025](https://aclanthology.org/2025.emnlp-main.1333/) uses a black-box genetic algorithm for semantic prompt recovery. [Language Model Inversion through End-to-End Differentiation](https://arxiv.org/abs/2602.11044) optimizes prompts through white-box differentiation. [PTP](https://arxiv.org/abs/2607.29378) performs black-box near-exact prompt reconstruction, and [PILS](https://arxiv.org/abs/2506.17090) recovers hidden prompts from logprob sequences. These are direct inversion neighbors. Aleph must state that it searches for any prompt satisfying a typed target predicate and minimizing a declared coordinate length, rather than recovering an original hidden prompt or matching an observed output. RPE is a matched baseline only if the same access and budget can be reproduced; otherwise it is unavailable, with no unrelated substitute.

These sources establish that input/context compression has formal rate-distortion results and substantial empirical benchmark/system evaluations, while direct shortest-prompt work already includes an explicit empirical agenda. “First prompt-compression benchmark” is rejected. A narrower subcategory requires an explicit definition and documented literature search. The current evidence does not establish one. These are literature facts, not Aleph results. The criterion-sensitive frontier and confirmation-retention questions remain hypotheses; protected-target behavior and benchmark contribution remain unknown.

A permissible result-contingent claim, only if the planned work is completed and passes its evidence gates, could be:

> We evaluate a typed, selection-aware protocol for measuring target-conditioned prompt coordinates
> across declared criteria and confirmation phases; any claim of criterion-sensitive behavior is
> limited to the protected targets, pinned model interfaces, budgets, and estimands that pass the
> preregistered evidence gates.

Do not add “we find” or name a direction of effect until the protected results are available and
independently replayed.
