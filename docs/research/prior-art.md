# Prior Art and Relationship

Aleph has real technical neighbors, but it should not be collapsed into any one of them. This file records relationships and boundaries.

## Computer-science center of gravity

Aleph is being developed as a computer-science system, not as a collection of mathematical anecdotes.
Its closest methodological domains are:

| CS domain | Aleph question | Evidence Aleph eventually owes |
| --- | --- | --- |
| program synthesis | Can a target behavior act as a partial specification for a compact prompt program? | typed search space, proposal operators, exhaustive finite cases, counterexamples, and regret against an oracle where possible |
| formal methods and theorem proving | Which claims or finite invariants can be represented as machine-checkable statements? | pinned statement, proof term or certificate, trusted-base declaration, replay, and an independent statement-fidelity review |
| test-time compute and search | Which allocation of proposals, revisions, branches, and verifier calls improves discovery at fixed budget? | complete budget ledger, matched-compute baselines, failure-inclusive scaling curves, and stop rules |
| prompt optimization | Which white-box, black-box, evolutionary, and textual-feedback operators search the coordinate space? | common evaluator/archive boundary, ablations, and no hidden target access |
| benchmark science and reproducible systems | Which claims survive frozen data, model/runtime drift, and independent replay? | immutable releases, sample evidence, uncertainty, environment/model identity, and artifact readback |
| HCI and checkability | Can a human detect errors and understand why a compact coordinate relates to its target? | independent rater protocol, decoys, abstention, reliability, and a performance/checkability tradeoff |

Mathematical problems are valuable because they expose search, specification, verification, and
interface failures sharply. They do not turn a company demonstration into Aleph's contribution. The
system-level synthesis is in
[`math-computation-ai-systems.md`](math-computation-ai-systems.md), and the staged research roles and
gates are in
[`model-relative-coordinate-landmarks.md`](../plans/model-relative-coordinate-landmarks.md).

## Closest direct neighbors: ACR/MiniPrompt and Prompting Complexity

[Adversarial Compression Ratio and MiniPrompt](https://arxiv.org/abs/2404.15146) already formulate
the target-first shortest-input problem, treat the model as a decompressor, and use GCG plus
prompt-length search on arbitrary target strings. [Prompting Complexity](https://arxiv.org/abs/2607.06145)
is the closest formal neighbor: it studies shortest plausible prompts relative to a fixed language
model and gives exact, soft, and behavioral variants plus coding-style bounds.

Why this matters for Aleph:

- Aleph cannot claim novelty for target-first search, the model-as-decompressor interpretation,
  shortest-input compression, or the bare model-relative minimum.
- MiniPrompt is the mandatory closest white-box empirical baseline, with its paper configuration and
  an audited adapter reported separately.
- Aleph must earn its contribution through the readable-versus-raw measurement contract, full
  observed paths, independent confirmation, reproducible budget accounting, provenance channels, and
  controlled source interventions.

Boundary:

- MiniPrompt's heuristic best found is not an oracle minimum, its teacher-forced success is not
  sampled reliability, and its free-token count omits fixed scaffolding. Aleph must reproduce rather
  than silently repair the published baseline, then label its audited extension separately.
- Prompting Complexity supplies a direct formal neighbor, not Aleph's human-readability protocol,
  search system, empirical laws, or source interpretation.

## Lower-level fixed-output optimization: ARCA

ARCA formulates auditing as discrete fixed-output optimization. The public `auditing-llms` repository
includes a **Reversing LLMs** path with a configurable prompt length.

Why this matters for Aleph:

- It supplies a compatible gradient-ranked coordinate-substitution comparator.
- It helps audit fixed-length white-box search behavior and target-likelihood screening.

Boundary:

- ARCA is a lower-level raw-coordinate comparator, not the closest predecessor and not a substitute
  for the mandatory MiniPrompt baseline.
- Its access, CUDA, seed, trace, and teacher-forced-versus-generation assumptions must be explicit.

## Black-box prompt optimization families

Automatic Prompt Engineer, PromptAgent, PromptWizard, and related search systems optimize prompts through generate-score-mutate loops rather than direct white-box likelihood search.

Why this matters for Aleph:

- It gives a practical route for hosted black-box runs.
- It supports an iterative candidate loop before full white-box scoring is stable.
- It reinforces that prompt search can be productively staged without claiming global optimality.

Boundary:

- These systems usually optimize task performance, not model-relative description length.
- Aleph should borrow the loop shape, not inherit a generic prompt-engineering identity.

## Textual-gradient optimization

TextGrad treats optimization over prompts or other text variables as an automatic-differentiation-style loop, where LLMs provide textual feedback that acts like gradients over a computation graph.

Why this matters for Aleph:

- It gives a useful computational metaphor for prompt-space optimization without requiring literal numeric gradients everywhere.
- It reinforces the idea that Aleph may eventually optimize not only prompts but other text-bearing parts of a run.
- It strengthens the bridge between workbench UI language and deeper optimizer design.

Boundary:

- TextGrad is a general framework for textual optimization over compound AI systems.
- Aleph still has a narrower object: shortest-known prompt coordinates for target outputs under fixed run conditions.

## Reflective and Pareto optimizers

GEPA and related reflective optimizers treat prompt optimization as a multi-objective search problem and use feedback to evolve candidates.

Why this matters for Aleph:

- Aleph's workbench is naturally Pareto-shaped.
- Shortness, recoverability, stability, human evidence, and versioned copy-channel violations should
  remain visible tradeoffs; the complete provenance profile must not be collapsed into one number.
- Reflective mutation is a plausible route for future search adapters.

Boundary:

- Aleph should not depend on a full optimization framework to justify its product shape.
- This is a route for future search quality, not a requirement for v0/v1.

## Mathematical discovery and verification systems

The relevant family is not a single model. It is a set of system decompositions that combine learned
proposal, structured search, executable or formal feedback, large compute budgets, and human
interpretation.

- **Program-search systems.** [FunSearch](https://www.nature.com/articles/s41586-023-06924-6)
  and [AlphaEvolve](https://storage.googleapis.com/deepmind-media/DeepMind.com/Blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/AlphaEvolve.pdf)
  search in code space under executable evaluators. Their power depends on a well-specified candidate
  language and an evaluator that is cheap and faithful enough to drive search.
- **Neural-symbolic and formal proof systems.** [AlphaGeometry](https://www.nature.com/articles/s41586-023-06747-5),
  [AlphaProof](https://www.nature.com/articles/s41586-025-09833-y),
  [LeanDojo/ReProver](https://arxiv.org/abs/2306.15626), and OpenAI's
  [statement-curriculum prover](https://cdn.openai.com/papers/Formal_Mathematics_Statement_Curriculum_Learning__ICML_2022.pdf)
  use a learned proposer or guide around a symbolic or kernel-checked environment. They separate
  generative breadth from a narrower correctness oracle.
- **Research-assistant and autoformalization cases.** OpenAI's
  [First Proof submissions](https://openai.com/index/first-proof-submissions/) and Anthropic's
  [Fermat formalization artifact](https://github.com/anthropics/fermats-last-theorem) expose two
  different review surfaces: manually selected natural-language attempts with ongoing community
  feedback and unresolved states, and a large formal artifact for a known proof route that can be
  replayed against a pinned Lean theorem. First Proof receives no categorical review grade;
  the FLT artifact checks its encoded result but does not make the closed generation run reproducible.

The cases must be read through three separate predicates:

1. **description:** did the system produce a candidate explanation, program, construction, or proof?
2. **discovery:** is the result new relative to a documented literature and baseline search, rather
   than a rediscovery or reformulation?
3. **verification:** which exact executable predicate or formal statement was checked, by which
   checker, under which assumptions and trusted base?

These predicates do not imply one another. A Lean kernel can validate a proof of an encoded theorem
without establishing that the theorem is a faithful formalization of the intended natural-language
claim. An evaluator can certify a construction's score while missing a property absent from its
specification. Expert approval can support a mathematical argument without supplying an independent,
machine-checkable certificate.

Why this matters for Aleph:

- A finite coordinate world can be treated as a synthesis problem and exhaustively enumerated before
  open prompt search is trusted.
- Search should emit candidate programs/prompts plus evaluator receipts, not polished prose alone.
- Formalization is useful for selected invariants and certificates, but the paper cannot outsource
  construct validity or novelty to Lean.
- Long runs should be justified by a verifier or evaluator ladder and report the six
  `ResourceLedger/0.1.0` accounts. Proposer calls, discovery-time evaluation, and retries remain
  typed search-work children; human refinement remains provenance and wall-clock metadata rather
  than an invented additive cost account.

Boundary:

- Aleph does not claim mathematical discovery merely because a model generated a proof-like text.
- Aleph does not claim formal verification until a pinned artifact replays, and even then states the
  statement-fidelity and trusted-base boundary.
- These systems motivate architecture and experiments; their headline results are not the empirical
  evidence for Aleph's own claims.

## GCG and hard-prompt optimization

Greedy Coordinate Gradient searches over discrete token sequences using gradient-informed candidate selection. It is relevant as a lower-level raw-coordinate comparator, especially for open-weight models.

Why this matters for Aleph:

- It can become a comparator or proposal adapter for optimized raw-token candidate generation.
- It gives a concrete route for searching token prompts rather than only generating heuristic candidates.

Boundary:

- GCG is usually framed around adversarial suffixes and safety attacks.
- Aleph should not inherit the safety/attack identity unless a future mode explicitly does so.
- Integration depends on tokenizer/model support and compute budget, and it does not replace the
  mandatory variable-length MiniPrompt comparison.

## Probe Sampling and accelerated prompt optimization

Probe Sampling uses a smaller draft model to filter prompt candidates for GCG-like optimization when the draft model is similar enough to the target model.

Why this matters for Aleph:

- It suggests a future speed path for expensive search.
- It reinforces the need to record model, decoding, metric, and budget with every run.

Boundary:

- Not v0 scope.

## Soft and continuous prompt methods

Prompt tuning, prefix tuning, and related continuous-prompt methods optimize prompt-like parameters while keeping the model weights frozen.

Why this matters for Aleph:

- They give the strongest technical reading of "prompt is a parameter."
- They offer a future path for continuous search followed by projection into discrete prompts.

Boundary:

- Aleph's user-facing object is still a discrete prompt coordinate and visible compression path.
- Continuous prompt optimization should remain a future adapter until it can be related back to the product honestly.

## Reverse Prompt Engineering and Language Model Inversion

Reverse Prompt Engineering attempts to recover an original hidden prompt from outputs. Embedding inversion attempts to reconstruct text from dense embeddings.

Why this matters for Aleph:

- These fields share the broader inversion theme.
- They help explain what Aleph is not.

Boundary:

- Aleph does not promise to recover the original hidden prompt.
- Aleph searches for a usable prompt coordinate for a target output under fixed model conditions.

## Garden-path-like prompt coordinates

Garden path sentences are locally or temporarily ambiguous sentences that can
lead a reader or parser into an initial wrong analysis before later material
forces reanalysis. Li, Ji, and Li (2025) study whether LLMs can analyze these
sentences across English and Chinese, and report that LLMs show garden-path
effects in syntactic analysis while differing across languages and between
syntax and semantics.

Why this matters for Aleph:

- Custom API search sometimes surfaces very short, strange prompts that steer a
  model toward the target output without reading like ordinary instructions.
- These prompts may be useful model-relative coordinates because they exploit
  learned associations, parsing priors, or temporary ambiguity-like cues.
- They are especially relevant near the left side of the slider, where prompts
  may stop looking like human summaries.

Boundary:

- Aleph should call this **garden-path-like prompt behavior**, not formal garden
  path syntax, unless the prompt is itself a sentence with a clear ambiguity and
  disambiguating region.
- In black-box Custom API mode, Aleph can observe successful outputs but cannot
  prove a model-internal reanalysis path.

## Aquin-style instrumentation

Aquin's public site uses a strong instrumentation language: causal trace, circuit attribution, inherited signal, loss curves, exposure vectors, layer scans, and eval suites.

Why this matters for Aleph:

- It validates the direction of a readable, observable model workbench.
- It offers useful UI primitives for secondary panels.

Boundary:

- Aleph should translate these into compression-specific panels: token loss, prompt attribution, compression exposure, eval suite, waveform, and search dial.
- Aleph should not claim mechanistic interpretability without real model internals.

## Benchmark systems and public runtimes

[HELM](https://github.com/stanford-crfm/helm), `lm-evaluation-harness`, LiveBench, and other maintained
evaluation systems show why scenarios, adapters, rendered requests, model revisions, item-level
outputs, metrics, and aggregates must remain separable. Their engineering patterns inform Aleph's
release and replay contracts; no external leaderboard defines the readable-coordinate construct.

Kaggle is a hosted execution environment and quota-bearing scheduler for Aleph Bench. A Kaggle pass
becomes portability evidence only after output retrieval, checksum validation, and offline replay. It
is not a mathematical oracle, a scientific definition, or an official benchmark result by itself.
GitHub and Hugging Face are durable code/data/publication surfaces; all three must point to the same
versioned scientific artifacts rather than maintain independent truths.

## December 22, 2026 literature recheck

This recheck uses the primary proceedings or paper records and separates direct overlap from adjacent
scope. It does not establish a scientific result for Aleph.

| Work | Established scope in the primary source | Relation to Aleph | Boundary for claims |
|---|---|---|---|
| [ACR / MiniPrompt, Schwarzschild et al., NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/66453d578afae006252d2ea090e151c9-Abstract-Conference.html) ([arXiv:2404.15146](https://arxiv.org/abs/2404.15146)) | ACR is a memorization metric: it asks whether an arbitrary training string can be elicited with a much shorter adversarial prompt. MiniPrompt searches over prompt lengths and adversarial prompts. | Direct overlap on target-first short-prompt elicitation and model-as-decompressor framing. | This is a memorization metric and target-first elicitation work, not a general input/context-compression benchmark. Do not claim the bare inverse search, shortest-input objective, or compression-based memorization framing as new; keep it as the closest empirical baseline.
| [Prompting Complexity, Adrian Cosma, arXiv:2607.06145](https://arxiv.org/abs/2607.06145) (submitted 2026-07-07) | Defines exact shortest plausible prompts for target texts, soft prompting complexity for approximate outputs, and behavioral prompting complexity for outputs satisfying a specification. It explicitly proposes empirical study of accessible texts and behaviors under a fixed LM interface. | Direct formal overlap, including the exact and behavioral shortest-prompt quantities and an empirical research agenda. | Aleph cannot distinguish itself by empirical estimation alone. A distinction is conditional on actually completed search, a faithful observed archive, frozen selection with fresh confirmation, and construct-validity evidence that adds an empirically supported interpretation.
| [Fundamental Limits of Prompt Compression: A Rate-Distortion Framework for Black-Box Language Models, Nagle et al., NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/ac8fbba029dadca99d6b8c3f913d3ed6-Abstract-Conference.html) ([arXiv:2407.15504](https://arxiv.org/abs/2407.15504), submitted 2024-07-22) | Formalizes mapping an input token sequence x to a shorter sequence m while preserving downstream response behavior for query q. It characterizes query-aware and query-agnostic limits, derives the optimal distortion-rate function as a linear program, and evaluates synthetic Markov-generated prompts plus natural-language queries/answers and a small natural-language dataset. | Direct prior art in input/prompt compression, rate-distortion limits, and empirical comparison of compression schemes. Its operation shortens an existing input for a downstream query; Aleph searches inversely for a coordinate that elicits a declared target. | Do not claim to be first to formalize prompt compression, derive an optimum, or empirically evaluate prompt compression. Distinguish the inverse target-conditioned elicitation estimand and only claim incremental contribution if completed evidence supports it.
| [Prompt Compression in the Wild: Measuring Latency, Rate Adherence, and Quality for Faster LLM Inference, Kummer et al., arXiv:2604.02985](https://arxiv.org/abs/2604.02985) (submitted 2026-04-03; accepted ECIR 2026) | Reports a systematic study with 30,000 queries, several open-source LLMs and three GPU classes, jointly tracking compression overhead, decoding latency, output quality, rate adherence, and memory use. | Adjacent large-scale input/context-compression benchmark and systems evaluation, with operational quality and deployment-cost outcomes. It compresses retrieved/source input to preserve downstream task performance. | Do not claim the first broad empirical prompt-compression or quality/cost benchmark. Its input-compression task differs from inverse target-conditioned coordinate elicitation.
| [Prompt Compression via Activation Aggregation, Ardoin et al., arXiv:2607.08399](https://arxiv.org/abs/2607.08399) (submitted 2026-07-09) | Replaces a fixed instruction token sequence with a learned weighted sum of intermediate-layer activations injected at an early target-model layer; the abstract reports under a two-percent accuracy drop relative to processing the full prompt. | Direct activation-space prompt-compression and internal-representation prior art. Its learned continuous vector and fixed-instruction objective differ from Aleph's searched discrete text coordinate and target-first evaluator. | Do not claim first prompt compression or first activation-space compression. Distinguish the task and coordinate and compare compute, memory, accuracy, and task scope on a genuinely matched setup before making lifecycle-savings claims.
| [Cmprsr, arXiv:2511.12281](https://arxiv.org/abs/2511.12281) (submitted 2025-11-15; revised 2026-01-08) | Presents a comprehensive LLM-as-compressor benchmark over 25 open and closed models, measuring semantic preservation and adherence to a requested compression rate, with downstream-task evaluation and a trained compressor. | Closest broad benchmark precedent for compressing supplied inputs with another LLM. It transforms a source prompt/context; Aleph starts from a target and searches for a prompt coordinate. | “First prompt-compression benchmark” is unavailable. Do not equate its source-input compression operation or benchmark score with Aleph's inverse target-conditioned search.
| [BenchPress / No Mean Feat, arXiv:2510.20797](https://arxiv.org/abs/2510.20797) (submitted 2025-10-23) | Defines a reproducible context-compression evaluation suite spanning datasets, model scales, compression ratios, and short-to-mid-range contexts, with baselines for reading-comprehension tasks. | Direct benchmark precedent for standardized supplied-context compression evaluation. | It does not search for a prompt from a target output. Cite it when delimiting benchmark scope and avoid any broad first-suite claim.
| [The Value of a Prompt, arXiv:2608.16438](https://arxiv.org/abs/2608.16438) | Defines prompt value using LLM-relative probabilistic Levin-Kolmogorov complexity and algorithmic mutual information, combining success probability and computation. | Adjacent formal scope on model-relative value and computational cost of prompts. | It is not the same stated estimand as Aleph's shortest typed coordinate under a declared evaluator. Do not claim broad priority for model-relative prompt value or complexity.
| [GACC-Bench, arXiv:2610.21893](https://arxiv.org/abs/2610.21893) (submitted 2026-10-15) | Goal-adaptive context-compression benchmark with 500 goals, 2,571 questions, 281 document or agent-trace contexts, seven collections, and 10 compressors. Associated evaluator questions are withheld from the compressor. | Closest goal-conditioned supplied-context benchmark. It compresses a source context for a goal, whereas Aleph searches inversely for a prompt coordinate that elicits a declared target. | Its scale and withheld-question design rule out an unqualified “first prompt-compression benchmark” claim. Do not treat goal-conditioned context retention as target-conditioned prompt synthesis.
| [CAVEWOMAN, EMNLP 2026, Anthology 2026.emnlp-main.1235](https://aclanthology.org/2026.emnlp-main.1235/) | Evaluates linguistic input and output compression on nine models and five short-answer benchmarks, including task performance, output agreement, and realized cost. | Adjacent multi-axis evaluation of compressed linguistic inputs and outputs. | It does not define Aleph's target-first coordinate or selection/confirmation estimand. Its cost accounting also means prompt-coordinate length cannot be presented as net inference savings without an end-to-end ledger.
| [Extracting Prompts by Inverting LLM Outputs, Zhang et al., EMNLP 2024](https://aclanthology.org/2024.emnlp-main.819/) ([arXiv:2405.15012](https://arxiv.org/abs/2405.15012)) | Recovers a prompt that generated observed LLM outputs, using output-to-prompt inversion and functional re-generation evaluation. | Direct adjacent output-to-prompt inversion. Aleph searches for any coordinate satisfying a typed target predicate and minimizes coordinate length, rather than recovering the historical hidden prompt or optimizing similarity to observed outputs. | Include as an inversion baseline only when task, access, target model, and budget are compatible. It does not establish Aleph's fresh-confirmed reliability frontier.
| [Reverse Prompt Engineering, Li and Klabjan, EMNLP 2025](https://aclanthology.org/2025.emnlp-main.1333/) | Uses a zero-shot genetic algorithm to recover prompts from model responses in a black-box setting, with semantic reconstruction as the inversion objective. | Direct adjacent black-box prompt recovery. | RPE is a required matched baseline only if its implementation can run under the same allowed access and budget. If it cannot be reproduced, record it as unavailable and do not substitute an unrelated optimizer.
| [PTP: Previous-Token Prediction based LLM Inversion for Near-Exact Prompt Reconstruction, arXiv:2607.29378](https://arxiv.org/abs/2607.29378) | Trains an inverse language model on synthetic responses from a target LLM to reconstruct prompts in a black-box setting, targeting near-exact prompt recovery. | Direct adjacent black-box inversion and functional re-generation work. | Its historical-prompt reconstruction objective differs from Aleph's typed target predicate and length-minimization objective. Do not use it as a matched baseline unless its access, training data, and budget can be reproduced fairly.
| [Language Model Inversion through End-to-End Differentiation, arXiv:2602.11044](https://arxiv.org/abs/2602.11044) | Formulates target-output-to-prompt inversion through end-to-end differentiation of a frozen language model, using optimized prompts under white-box or gradient access. | Direct adjacent white-box inversion, with a different access regime and recovery objective. | Do not compare its optimized prompt length to Aleph without an access-matched protocol and explicit budget accounting. It recovers prompts for a target output rather than estimating typed, fresh-confirmed target predicates.
| [Better Language Model Inversion by Compactly Representing Next-Token Distributions, Nazir et al., NeurIPS 2025 (PILS)](https://proceedings.neurips.cc/paper_files/paper/2025/hash/0ccd06ff26fd6a7829293ce90e0e7f7d-Abstract-Conference.html) ([arXiv:2506.17090](https://arxiv.org/abs/2506.17090)) | Prompt Inversion from Logprob Sequences recovers hidden prompts from multi-step next-token probability outputs, including hidden system messages, using a compact representation of logprob sequences. | Direct adjacent inversion with logprob access. | Its objective is historical prompt recovery and its access channel differs from Aleph's target-conditioned coordinate search. Treat it as a related inversion comparator, not a compression-benchmark equivalent.
| [ProCut, EMNLP Industry 2025, Anthology 2025.emnlp-industry.20](https://aclanthology.org/2025.emnlp-industry.20/) | Compresses an existing prompt template by segment-level attribution and pruning, evaluated against task performance and prompt-size costs. | Directly adjacent to prompt compression benchmarks and baselines, but its operation is source-prompt pruning rather than target-first coordinate synthesis. | Do not claim the first prompt-compression benchmark or first attribution-based prompt compression. Treat it as a baseline only where the input/template and task conditions make comparison meaningful.
| [How Reusable Are Benchmarks with Richer Feedback?, arXiv:2609.32109](https://arxiv.org/abs/2609.32109) | Studies adaptive model selection under multi-criteria feedback and reports a worst-case sample-complexity result plus attacks using nondominated task profiles. | Adjacent benchmark-validity work directly relevant to exposing multi-axis or Pareto feedback over repeated reuse. | It does not invalidate a sealed, one-shot confirmation. Public per-item multi-criteria feedback needs an explicit reuse policy and cannot be treated as a perpetually fresh holdout.

**Benchmark claim rule.** Reject “first prompt-compression benchmark” as a headline. A narrower category could be named only after a written operational definition and a fresh search demonstrate that the listed direct and adjacent works do not already instantiate it. Even then, prefer describing the exact protocol and task rather than claiming priority.

**Established facts, hypotheses, and unknowns.** Established from the cited sources: the listed works have the scopes summarized above, and direct target-first compression plus multiple prompt/context-compression evaluations predate this proposal. Hypothesis: a typed, selection-aware inverse-access protocol may expose criterion-dependent frontiers or discovery-to-confirmation changes that matter for interpretation. Unknown: whether either pattern occurs on protected targets, whether the protocol changes conclusions against the closest baselines, and whether any narrower benchmark subcategory is genuinely novel. No Aleph scientific result or submission readiness follows from this literature map.

## December 2026 positioning refresh

This bounded refresh rechecked the primary texts for [ACR/MiniPrompt](https://arxiv.org/abs/2404.15146),
[Prompting Complexity](https://arxiv.org/abs/2607.06145), [The Value of a Prompt](https://arxiv.org/abs/2608.16438),
and [iPOE](https://aclanthology.org/2026.emnlp-main.1631/). The current boundary remains appropriate:
ACR/MiniPrompt is the direct empirical predecessor, Prompting Complexity the direct formal neighbor,
and The Value of a Prompt adjacent probability/computation-aware prompt-value work. iPOE studies
explanation-guided optimization and human judgments of annotation-guideline contribution, which
does not measure Aleph's target-conditioned shortest-coordinate construct. Aleph should avoid broad
claims to prompt interpretability or human-readable prompt optimization and retain only its specified
surface-intelligibility and target-link constructs, conditional on independent validation.

The [Reusable Holdout](https://arxiv.org/abs/1506.02629) and the 2026 preprint
[How Reusable Are Benchmarks with Richer Feedback?](https://arxiv.org/abs/2609.32109) make adaptive
reuse and the granularity of released feedback part of the evaluation protocol. This does not
invalidate a frozen one-shot research confirmation. It does mean that full public per-item Pareto
and provenance outputs retire that split from future leaderboard claims. Any ongoing public reuse
needs a separately declared feedback/query policy; frozen thresholds alone do not make a revealed
test split reusable.
