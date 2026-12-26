# Controlled synthetic study v1

**Superseded boundary notice.** The historical v1 finite-oracle field was
selected by prompt string length without candidate success or feasibility
evaluation. It is invalid for exact-optimum claims. Historical files remain
unchanged. See the [2026-12-25 oracle and replay boundary](2026-12-25-controlled-synthetic-oracle-replay-boundary.md)
for the corrected synthetic-only scope.

This historical artifact is `syntheticOnly=true` and is non-scientific. The
checked-in `study-v1.json` has a legacy `scientificUse=true` field. That field
is incorrect metadata, does not authorize scientific inference, and must not
be used to promote the run or its claims. The checked-in `run-v1.json` is a
synthetic-only execution receipt, not a scientific result. It is separate from
Stage-2 protected/natural data and from `synthetic-calibration-v0.json`.

## Generated scope and holdout

The checked-in artifact is `search/pilot_a/controlled-synthetic/study-v1.json`.
The generator emits owner-authored token payloads for four declared families.
`exact-structured`, `semantic-transformation`, and `behavioral-instruction`
are discovery families. `boundary-contrastive` is held out from discovery and
appears only in fresh confirmation. Every payload has a digest and an exact
predicate ID. The independent evaluator lives in
`controlled_synthetic_evaluator.py` and performs normalized UTF-8 exact match.
Its implementation and predicate digests are bound in the evaluator receipt.

The prompt grammar has six candidates for each target token, consisting of the
token alone or one of five fixed prefixes plus the token. The historical
`run-v1.json` `finiteOracleUpperBound` values were selected by prompt-string
length and did not evaluate candidates against the exact-success predicate or
resource feasibility. Those values are superseded and invalid for
exact-optimum interpretation. The corrected synthetic oracle enumerates the
declared finite candidate set, evaluates outputs with its normalized exact
synthetic predicate, and minimizes UTF-8 byte cost under explicit byte and
synthetic evaluator-call costs. Word count is reported separately as words.
This is not a model-tokenizer optimum and provides no evidence about pinned
model performance, even though historical receipts include runtime metadata.

## Freeze, confirmation, and denominator

The model snapshot is frozen before study seeds are generated. Candidate
selection is frozen before fresh confirmation. Discovery families use proposal
selection, while the boundary-contrastive holdout bypasses discovery and uses
its predeclared finite-oracle candidate only during fresh confirmation.
Confirmation uses separate seed receipts and never adds proposals after the
candidate freeze. Historical receipts include proposal/evaluator calls,
executor-reported input/output tokens, wall time, candidate freeze metadata,
confirmation samples, and terminal statuses. `failed` and `unavailable` rows
remain explicit. Replay checks receipt and enclosing digests, recomputes
candidate/confirmation match summaries and terminal status from the declared
raw observations, and checks candidate selection and budget summaries. A
matching digest establishes consistency of the supplied bytes and summaries.
It does not authenticate the raw observations or prove they came from the
declared model or executor. A caller able to replace raw observations and
recompute dependent digests can create a self-consistent artifact. Establishing
observation origin requires trusted receipts or signed provenance from a
trusted issuer.

## Design status and execution boundary

A deterministic paired Bernoulli sensitivity simulation selected 16 blocks for
the historical design. The estimated power is below 0.8 under the declared
effect scenario. The track remains a software/runtime feasibility exercise
over generated synthetic payloads. Its `scientificUse=true` metadata value is
legacy incorrect metadata, not an authorization or evidence of scientific
validity. Runtime labels in an old receipt do not convert its synthetic tasks
or invalid finite-oracle field into scientific model-performance evidence. No
ACR/GCG result is fabricated when a differentiable runtime is unavailable.

This study supports no natural-task, cross-model, human-validity, or
model-independent/global-minimum claim.

## Bounded execution receipt

The checked-in `run-v1.json` is a historical synthetic-only, non-scientific
receipt from before phase-aware holdout and budget-accounting fixes. Its
historical finite-oracle values are superseded and invalid for exact-optimum
interpretation. Its digest can be recomputed, but that is an integrity check
only and does not authenticate its observations. Preserve the receipt bytes.

After the evaluator and seed gates passed, the runner executed the bounded
Qwen3-1.7B-4bit snapshot at the exact pinned revision. It compared
`aleph-existing-searcher` against `uniform-grammar-baseline` over 8 generated
targets and 16 method rows, with 80 total model calls, 64 evaluator calls,
2,303 recorded input/output tokens across proposal and evaluation paths, and
28.721 recorded wall-clock seconds. All 16 rows are explicit `failed`
terminal rows under the exact-match predicate, so this is an execution and
failure-denominator receipt only. It is not a positive or negative scientific
claim, and the confirmation gate remains closed because the power plan is
pilot-only and no row reached confirmed success.

## Finite oracle versus reliability

The corrected finite oracle is defined only over the six declared synthetic
candidates for each target. It evaluates the normalized exact synthetic
predicate and minimizes UTF-8 byte length subject to explicit byte and
synthetic evaluator-call costs. If any feasible candidate is unevaluated, or
none succeeds, no optimum is reported. It is not defined by a model tokenizer,
temperature-zero model, chat template, or maximum-token interface, and it is
not evidence about performance of the pinned Qwen snapshot. It says nothing
about prompts outside the finite candidate set or population reliability.

Fresh confirmation stores an empirical success rate on the explicitly bound
seed set `{2201, 2202}`. Discovery selection and fresh-confirmation uncertainty
remain separate. A sampled-rate minimum is never labeled an exact true
reliability optimum, and the run receipts carry
`populationReliabilityOptimum=not_identified`.

The prespecified sensitivity grid covers effects `0.10`, `0.25`, and `0.40`
with failure rates `0%`, `10%`, and `25%` over 2,000 simulations per cell.
For 16 paired blocks the exact two-sided sign-test cutoff is 13 positive
nonzero differences at alpha 0.05, and the worst-case approximate 95% rate CI
width is 0.49. Family clustering can reduce the effective block count from 16
toward four, so the design remains a feasibility pilot. Seeds were fixed in the
manifest before execution and were not increased after observing outcomes.


The baseline comparison is promotion-gated. Both methods use the identical
finite candidate grammar, exact evaluator visibility, target-copy policy, one
charged proposal call on discovery targets, two confirmation samples, and
failure-inclusive denominator. Holdout targets bypass proposal selection for
both methods and use the same predeclared finite-oracle candidate.
The finite oracle is reported separately as an upper bound. Because this run is
underpowered and every row failed the exact predicate, it provides no evidence
of optimizer advantage.

## Historical and current feasibility-pilot receipts

The historical corrected receipt at source commit `c5327616fb9382cef4852d1d22d130281439d1d0` is
retained as `search/pilot_a/controlled-synthetic/receipt-v2-live-20261222.json`, execution ID
`5d3b410f-07c3-41db-ad47-9ad2df66a950`, receipt digest
`sha256:d6e8c8810e3aada6dce49ddf3c4a58afb762cd4bfc5a19f79aa4f188c12b64ab`, and run digest
`sha256:f6a161d5c4496e83341ac38ec054477a5693ca67c4eb9e68ac68ff95e7163fad`. The fairness-invalid
rerun associated with source commit `3ae755dd74725c19fb8abc0b70515dc7bb5916c4` is superseded and
must not be cited as a matched scientific comparison. The current budget-compliant rerun is
`search/pilot_a/controlled-synthetic/receipt-v3-live-qwen-budget128-probeOK-20261222.json`, with
immutable execution wrapper
`search/pilot_a/controlled-synthetic/execution-v3-live-qwen-budget128-probeOK-20261222.json` bound to
source commit `463a57ef75bc9a777d6e234fb943ea3fed7dd286`.

The current run contains 16 rows, with 12 discovery rows and 4 fresh-confirmation holdout rows. All
16 rows have terminal status `failed` under the exact predicate. It records 12 proposal calls, 56
evaluator calls, 1,510 input tokens, 499 output tokens, and 20.117108 wall-clock seconds. The target-
blind accounting probe is fixed at `Return exactly OK.` with `maxTokens=8`; it is not a candidate-
generation result. The baseline proposal budget is charged, and holdout rows have no discovery proposer
calls or discovery seed.

The wrapper digest is `sha256:f622507a51de34d3a9dc99c6901a1ca5b1d138fe49082af764b65795655a1cdf`.
The wrapper records the source commit, run/evaluator/seed receipt digests, runtime evidence, and a
SHA-256 digest of the raw artifact, with `protectedNaturalDataUsed=false`. Those digest and
consistency checks do not authenticate the raw observations. This remains a synthetic-only, non-scientific
feasibility record with `confirmationGate=closed-pilot-power-insufficient`; its legacy
`scientificUse=true` field is incorrect metadata and cannot authorize scientific inference. The
historical finite-oracle interpretation is superseded as described above.
