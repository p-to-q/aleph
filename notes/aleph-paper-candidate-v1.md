# Aleph paper candidate v1

Date: 2026-12-22
Status: research-writing candidate; no scientific result is claimed

This candidate consolidates the current positioning in `notes/aleph-final-positioning-v1.md`, the
December 22 experiment plan and literature red-team, the theory-boundary audit, and the open Pilot A
pull requests. It is intended to guide a later paper draft after the missing experiment gates pass.

## Candidate title

**Provisional, result-contingent title: Typed Inverse Access: Measuring Target-First Prompt Coordinates Across Criteria and Confirmation Phases**

Keep this title only if the paper reports criterion/interface/phase distinctions as tested axes, not
solely schema fields. If a protected primary effect is established, revise the title to name that
specific contrast. If the complete study supports a calibrated null, name the tested boundary. If
protected evidence remains unavailable, use a protocol-development title and make no empirical headline claim.

## Established facts, hypotheses, and unknowns

**Established facts** are limited to the primary-source scopes summarized below and the repository
state: Aleph has development and promotion infrastructure, but Stage-1 is calibration-only and no
protected scientific result or readiness claim is established.

**Hypotheses** are that criterion changes may alter the observed target-first frontier and that
frozen candidates may differ between discovery eligibility and independent fresh confirmation.
These remain untested claims.

**Unknowns** include whether those patterns occur on protected targets, whether they survive matched
closest-baseline comparison, whether the typed protocol changes interpretation, and whether any
narrow benchmark category is novel.

Reject “first prompt-compression benchmark” as a paper claim. A narrower category would require a
written operational definition plus a documented literature search that justifies the distinction.
Current evidence does not justify one.

## Abstract-level framing

Language-model prompting is usually evaluated in the forward direction: a prompt is supplied and its
output is scored. We study the inverse measurement problem of finding prompt coordinates for a
declared target under a fixed model interface, evaluator criterion, and resource budget. We introduce
a typed, failure-inclusive protocol that keeps target and criterion identity, model and tokenizer,
search budget, candidate-selection phase, and fresh confirmation evidence linked in a replayable
archive. Our empirical question is whether changing the acceptance criterion changes the observed
target-first frontier, and whether candidates selected during discovery retain their declared
reliability under independent confirmation. We compare matched search conditions against explicit
reconstruction, target-blind controls, finite-domain enumeration, and the closest applicable
target-first raw-coordinate baseline. We treat exact, structured, semantic, and behavioral criteria
as separate estimands, retain blocked and failed cells in the declared denominator, and report
coordinate length alongside reliability and resource use. The protocol supplies finite-domain
certificates only where exhaustive enumeration applies. Any natural-language shortest-found value is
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
packaging as standalone scientific novelty.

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
| “You are claiming the shortest prompt without proving optimality.” | Use “shortest found” for open natural-language search. Reserve exact optimum language for exhaustive finite domains. | This distinction is already part of the repository thesis and must remain in title, abstract, and plots. |
| “Your optimizer selected on the same data used to certify it.” | Freeze candidates and confirm with fresh independent evidence; provide simultaneous coverage and a complete frozen-candidate denominator. | Promotion and confirmation infrastructure is under review. The current development bundle does not satisfy this scientific gate. |
| “The protected targets are a tiny or biased owner-authored cohort.” | Provide independent review, rights and contamination records, target-family strata, and a preregistered sampling rationale. Use broader cohorts only when actually acquired and screened. | No legally reviewed, independently screened protected payload is currently present. |
| “A target-aware evaluator leaks the answer or rewards formatting.” | Bind evaluator and target identities, test target-material exclusivity, include target-blind controls, and separately audit evaluator validity. | Fail-closed contracts are being added, but digest identity does not prove evaluator correctness or eliminate leakage. |
| “Your baseline comparison is unfair.” | Pin method snapshots and preserve original baseline semantics. Match resource vectors and report incompatible capabilities explicitly. | MiniPrompt reproduction and matched-budget work exist in prior notes, but the current Pilot A comparison is not complete. |
| “Your ‘typed’ contribution is software engineering.” | Show that criterion/phase typing changes empirical interpretation, prevents a concrete selection error, or yields a useful calibrated null. | At present typing is protocol infrastructure. Its empirical value is unestablished. |
| “The result generalizes beyond one model or target family.” | Add independent target families and a second model, with separate transfer estimands and uncertainty. | No denominator-complete second-model result or blind human validity result is available. Keep claims checkpoint-conditional. |
| “The theory is routine concentration and set inclusion.” | Say so. Use these as protocol support and boundary results. Claim a new theorem only after identifying and proving a genuinely additional result. | The December theory audit explicitly classifies current confirmation and frontier facts as standard/supporting, not novel theory. |
| “A public benchmark leaks held-out targets through repeated feedback.” | Keep protected confirmation private and define reuse limits. Treat public per-item feedback as retiring affected items from later holdout claims. | The current red-team already flags this reuse boundary. No reusable public leaderboard claim belongs in this paper. |
| “No result exists yet.” | Present this as a research plan until the protected experiment is complete; do not write result-shaped abstract language. | Correct. The candidate is planning language. No denominator-complete protected comparison or independent confirmation is established in the artifacts reviewed for this draft. |

## Literature boundary

- [ACR / MiniPrompt, NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/66453d578afae006252d2ea090e151c9-Abstract-Conference.html) is direct empirical overlap for target-first short-input search, model-as-decompressor framing, and compression-based memorization. Do not claim the bare inverse search as new.
- [Prompting Complexity, arXiv:2607.06145](https://arxiv.org/abs/2607.06145) is direct formal overlap for shortest plausible prompts, approximate outputs, and behaviors under a fixed model interface. Do not claim the bare model-relative construct as new.
- [The Value of a Prompt, arXiv:2608.16438](https://arxiv.org/abs/2608.16438) studies prompt value using LLM-relative probabilistic Levin-Kolmogorov complexity and probability/computation tradeoffs. This is adjacent formal scope, with a distinct stated estimand.
- [GACC-Bench, arXiv:2610.21893](https://arxiv.org/abs/2610.21893) evaluates goal-adaptive compression of an existing source context against downstream questions. It is adjacent benchmark scope, not the same inverse-synthesis task.
- [CAVEWOMAN, EMNLP 2026, Anthology 2026.emnlp-main.1235](https://aclanthology.org/2026.emnlp-main.1235/) evaluates input/output linguistic compression using task accuracy, realized cost, and output agreement. This is adjacent multi-axis evaluation scope.
- [ProCut, EMNLP Industry 2025, Anthology 2025.emnlp-industry.20](https://aclanthology.org/2025.emnlp-industry.20/) prunes segments of an existing prompt template by attribution. It is directly adjacent to prompt compression and must be distinguished by operation, not ignored.
- [How Reusable Are Benchmarks with Richer Feedback?, arXiv:2609.32109](https://arxiv.org/abs/2609.32109) studies adaptive reuse under multi-criteria feedback, including nondominated profiles. It informs feedback-release and holdout policy, not Aleph's inverse-access construct.

These sources establish that prompt/context compression and prompt-compression benchmarks already exist across several operational settings. “First prompt-compression benchmark” is rejected. A narrower subcategory requires an explicit definition and documented literature search. The current evidence does not establish one. These are literature facts, not Aleph results. The criterion-sensitive frontier and confirmation-retention questions remain hypotheses; protected-target behavior and benchmark contribution remain unknown.

Recommended claim sentence for submission planning:

> We evaluate a typed, selection-aware protocol for measuring target-conditioned prompt coordinates
> across declared criteria and confirmation phases; any claim of criterion-sensitive behavior is
> limited to the protected targets, pinned model interfaces, budgets, and estimands that pass the
> preregistered evidence gates.

Do not add “we find” or name a direction of effect until the protected results are available and
independently replayed.
