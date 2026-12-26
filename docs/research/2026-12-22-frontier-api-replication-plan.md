# Frontier API replication plan

**Date:** 2026-12-22  
**Status:** planning gate. No frontier API execution or scientific result is recorded here.

This note defines how to add hosted frontier models after the local MLX calibration and
mechanism pre-experiment. It keeps the local white-box track and the hosted black-box track as
separate access tiers. A hosted run may supply external-validity evidence only after its receipts,
budget, evaluator, and confirmation gates pass.

## Decision

Do not add a hosted model to the current local mechanism denominator. The six local MLX models
have logits and model-file identities that support white-box diagnostics. A hosted model should be
treated as a separate black-box replication arm unless the provider explicitly exposes a stable,
recordable log-probability interface. Hidden reasoning, hidden activations, and undocumented
provider internals are not mechanism evidence and must not be inferred from output text.

The first hosted run should be a calibration-only replay on the existing synthetic grid. It should
exercise the receipt path, failure mapping, usage accounting, retry handling, and evaluator
independence before any protected target is submitted. The calibration is not a benchmark score and
does not enter the scientific denominator.

## Hosted experimental roles

The first replication question should treat the hosted model as the **target decoder**. The proposer
and candidate-selection procedure stay frozen and local, and a separately implemented deterministic
evaluator scores the frozen output. This isolates whether the target model changes behavior under the
same candidate-generation policy. The hosted model must not both propose and uniquely judge its own
candidate.

A hosted proposer is a separate experiment. It may be compared with a frozen local proposer only when
candidate access, target visibility, evaluator visibility, and per-target proposal and confirmation
budgets are recorded independently. Results from proposer and target-decoder roles must not be pooled
into one model score. A provider model used as evaluator is a third role and requires an independent
reference evaluator plus its own agreement study.

The intended primary black-box endpoint is the failure-inclusive exact-evaluator outcome for a
candidate frozen before a fresh confirmation request. Prompt-token length, provider-reported usage,
latency, refusals, and stop state are separate secondary measurements. Hidden reasoning or provider
internal token counts are not observable unless returned in the request receipt.

## Access-tier contract

Each hosted arm receives a frozen access declaration before requests begin.

- `modelId` and provider endpoint, including provider API version when exposed
- request schema, system/developer instructions, chat template or serialization bytes when visible
- temperature, top-p or equivalent sampling fields, output cap, stop rules, tool settings, and seed
  when supported
- evaluator visibility, proposal visibility, target-copy policy, and whether the model is proposer,
  evaluator, or both
- call, input-token, output-token, wall-time, retry, and billing limits
- whether log probabilities are available. If they are absent, the arm remains black-box.

Model aliases must be resolved to an exact provider model identifier before the run. A later alias
resolution cannot silently rewrite a historical receipt. If the provider does not expose a stable
revision, the receipt records the exact model identifier, request timestamp, endpoint, and provider
response metadata, and the arm is conditional on that provider state.

The exact Opus or GPT model identifiers available to the account, their immutable revision support,
current price, quota, and endpoint limits remain unverified. Resolve these from the provider's current
official account surface immediately before a planned run. Record both the requested and returned
model identifiers. A friendly product label alone does not pin a model revision.

## Matched budget

A single request count is not a matched compute measure. Use the existing access-tier budget vector
with at least these fields per target and per method:

```text
proposalCalls, proposalInputTokens, proposalOutputTokens,
evaluatorCalls, evaluatorInputTokens, evaluatorOutputTokens,
confirmationCalls, confirmationInputTokens, confirmationOutputTokens,
wallSeconds, retries, failures, billedCostWhenAvailable
```

The primary black-box matching unit is target-evaluator input plus output tokens, with a call cap and
an explicit proposer allowance. A local logits arm and a hosted black-box arm are reported as access
tradeoffs unless a declared token-equivalent mapping is frozen before comparison. Unknown compute or
provider-side caching stays `unknown`, not an imputed FLOPs value.

The per-cell cap also fixes maximum requests, retries, input and output tokens, wall time, and a cost
ceiling when billing is available. Cached, reasoning, image, or other provider-specific token fields
are retained separately. When two providers expose different usage definitions, report the fields
side by side and label the arms incomparable on that dimension. Do not translate local MLX forward
passes or memory use into hosted tokens.

## Receipt requirements

Every request gets a logical-cell identity and an immutable receipt for each physical attempt. Keep
the logical cell distinct from the transport attempts that may have been needed to resolve it. Each
attempt receipt contains:

1. Logical-cell and physical-attempt IDs
2. Target, prompt, candidate, evaluator, phase, and exact serialized request-body digests
3. Model and provider identity, provider API version, request parameters, seed, and output cap
4. Provider request/response IDs, request timestamp, HTTP or transport status, returned model ID,
   finish reason, refusal state, timeout phase, and partial-response state
5. Raw returned text or a protected-store reference, normalized evaluator input, every usage field
   returned by the provider, latency, and billed usage when available
6. Retry policy and attempt number, with idempotency-key digest when supported
7. Failure-inclusive terminal state and the reason a row was excluded from any later selection
8. A self-excluding canonical digest plus a raw-file digest

Every retry is a new physical-attempt receipt and is charged to the declared budget. Disable
transparent SDK retries where possible. If the client times out after sending a request and cannot
establish whether the provider executed it, mark the attempt and logical cell `indeterminate`, keep
usage and cost unknown, and do not silently retry it as a zero-cost failure. A retry after an
indeterminate attempt needs a predeclared idempotency policy and remains a distinct attempt.

The run manifest binds the full target map, evaluator identity, budget declaration, split, seed map,
and model identity. A verifier must replay all digest and denominator checks without contacting the
provider. Any missing request receipt, ambiguous retry, or recomputed manifest mismatch closes the
promotion gate.

## Minimal calibration

Before protected data, run a small deterministic calibration with the same synthetic target grid used
by the local probe, while keeping provider-specific fields visible. The calibration must check:

- exact grid coverage and target-blind proposal accounting
- evaluator independence and target-copy controls
- repeated request behavior under the declared seed or no-seed condition
- output cap and stop-reason accounting
- retry and timeout handling, including rows that never return a candidate
- receipt replay, raw/canonical digests, and failure-inclusive denominator

A calibration may identify plumbing defects or mechanism hypotheses. It cannot establish model
ranking, cross-model transfer, population reliability, or a protected-study result.

## Staged execution gates

| Gate | Work | Exit condition |
| --- | --- | --- |
| G0, offline adapter | Use a fake provider to exercise success, refusal, rate limit, server error, timeout before send, timeout after send, partial response, missing usage, duplicate callback, and explicit retry paths. | All physical attempts, logical-cell terminal states, budgets, and receipts replay without a provider call or bill. |
| G1, connectivity calibration | Make a small, bounded set of synthetic requests for each selected exact model ID. | Serialization, returned model ID, request IDs, usage fields, output caps, and receipt replay are verified. These rows are plumbing only. |
| G2, synthetic grid | Freeze the shared 8-target × 6-prefix synthetic grid, evaluator, prompts, output cap, and a predeclared replicate count for each model. Record seed support or the absence of a seed. | Full failure-inclusive grid and attempt receipts replay. Results remain outside scientific denominators and are not promoted as a leaderboard. |
| G3, protected confirmation | Use rights-cleared payloads, source/template-family IDs, independent evaluator receipts, separate discovery and confirmation namespaces, and the frozen primary analysis. | Rights, contamination, family clustering, budget, power, fresh confirmation, and blinded validity gates all pass. Otherwise stop before protected requests. |

Do not begin G1 until the offline adapter passes. Do not begin G2 until the exact model identity and
cost ceiling have been verified. G3 is not currently authorized by the existence of this plan.

Before any paid hosted request, estimate the maximum calls, output cap, retry exposure, and cost from
the provider's current pricing and account quota. Set a hard cost ceiling and stop at it. No API call,
quota-consuming request, or protected-payload transfer is part of this planning change. Protected
content remains local until rights, privacy, retention, and provider-use conditions have been checked
and the specific external transfer has been authorized.

## Promotion to protected cohort

A hosted arm enters the protected cohort only when all of the following are true:

- rights and contamination receipts exist for every target family
- source/template-family IDs are frozen and independent-family clustering is possible
- the evaluator is independently executable and bound to target material by digest
- discovery, candidate freeze, and confirmation namespaces are separated
- proposal and evaluator budgets are equalized or explicitly declared incomparable
- all terminal states, including no-response, refusal, timeout, and invalid output, are retained
- a fresh confirmation receipt exists for the frozen candidate set
- the planned primary contrast, uncertainty method, and stopping rule were fixed before opening
  protected confirmation data

If any gate fails, the hosted run remains calibration or feasibility evidence. It is not promoted by
renaming the receipt or by adding more models.

## Red-team failure modes

- **Alias drift:** a friendly model name resolves to a different provider revision. Pin the exact ID and
  timestamp and fail on silent changes.
- **Hidden budget leakage:** cached input, retries, tool calls, or provider-side reasoning consume work
  that is absent from the declared vector. Record each returned usage field and keep unavailable fields
  unknown.
- **Selection leakage:** the hosted model sees confirmation targets or a leaked evaluator message.
  Bind phase and visibility in the request manifest and reject holdout rows with proposal calls.
- **False mechanism transfer:** output style or fluency is treated as an internal explanation. Hosted
  text can support behavior summaries only. Mechanism claims remain local-white-box or require a
  separately exposed diagnostic.
- **Provider non-determinism:** identical requests differ despite a nominal seed. Retain every request
  and report seed stability instead of collapsing samples to one result.
- **Metric substitution:** a provider's token usage or log-probability field is silently substituted
  for a local MLX metric. Keep access tiers and estimands separate.

## Recommended sequence

1. Freeze the local exploratory analysis and its synthetic-only boundary.
2. Implement and test the hosted receipt adapter against a fake provider before using a paid endpoint.
3. Verify exact provider model identifiers, endpoint behavior, current price, quotas, and a hard cost
   ceiling before a bounded synthetic request.
4. Run G1 and then G2 separately for each selected model, preserving all failures and attempts.
5. Independently review the evaluator, budget manifest, and request receipts.
6. Acquire and freeze protected payload rights, lineage, contamination, and family map.
7. Run the preregistered matched-budget discovery and fresh confirmation study only after G3 gates pass.
8. Report local mechanism diagnostics, hosted black-box replication, and protected confirmation as
   separate result families.

The provisional working title can remain result-contingent. This plan does not create a benchmark
claim, a model ranking, or a population reliability claim.
