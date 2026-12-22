# Controlled synthetic study v1

This is a separately identified `scientificUse=true`, `syntheticOnly=true`
controlled-synthetic study. It is separate from Stage-2 protected/natural data
and from `synthetic-calibration-v0.json`, whose `scientificUse=false` smoke
boundary remains unchanged.

## Generated scope and holdout

The checked-in artifact is `search/pilot_a/controlled-synthetic/study-v1.json`.
The generator emits owner-authored token payloads for four declared families.
`exact-structured`, `semantic-transformation`, and `behavioral-instruction`
are discovery families. `boundary-contrastive` is held out from discovery and
appears only in fresh confirmation. Every payload has a digest and an exact
predicate ID. The independent evaluator lives in
`controlled_synthetic_evaluator.py` and performs normalized UTF-8 exact match.
Its implementation and predicate digests are bound in the evaluator receipt.

The prompt grammar is finite. For each target token it exhaustively enumerates
five prompts consisting of the token alone or one of four fixed prefixes plus
the token. The exact optimum claim is limited to this declared grammar, the
pinned Qwen3-1.7B-4bit model snapshot, and the declared greedy decoding/chat
interface. It is not a global minimum claim.

## Freeze, confirmation, and denominator

The model snapshot is frozen before study seeds are generated. Candidate
selection is frozen before fresh confirmation. Confirmation uses separate seed
receipts and never adds proposals after the candidate freeze. The runner writes
immutable digest-bound receipts with proposal/evaluator calls, input/output
tokens,
wall time, candidate freeze metadata, confirmation samples, and terminal
statuses. `failed`, `unavailable`, and `unsupported` remain explicit rows and
are not removed from denominators. `verify_run_replay` recomputes every receipt
and the enclosing run digest.

## Design status and execution boundary

A deterministic paired Bernoulli sensitivity simulation selected 16 blocks for
this bounded design. The estimated power is below 0.8 under the declared effect
scenario, so this is a pilot and the confirmation gate remains closed. The
artifact contains generated payloads, evaluator receipt, and post-freeze seed
receipts, but no Qwen scientific result. The runner accepts an injected
black-box executor and two proposal functions for the existing Aleph searcher
and a uniform finite-grammar baseline. A live Qwen run must use the pinned
runtime and produce the same digest-bound receipts. No ACR/GCG result is
fabricated when a differentiable runtime is unavailable.

This study supports no natural-task, cross-model, human-validity, or
model-independent/global-minimum claim.

## Bounded execution receipt

After the evaluator and seed gates passed, the runner executed the bounded
Qwen3-1.7B-4bit snapshot at the exact pinned revision. It compared
`aleph-existing-searcher` against `uniform-grammar-baseline` over 8 generated
targets and 16 method rows, with 80 total model calls, 64 evaluator calls,
2,303 recorded input/output tokens across proposal and evaluation paths, and
19.288 recorded wall-clock seconds. All 16 rows are explicit `failed`
terminal rows under the exact-match predicate, so this is an execution and
failure-denominator receipt only. It is not a positive or negative scientific
claim, and the confirmation gate remains closed because the power plan is
pilot-only and no row reached confirmed success.
