# Frontier API replication plan

**Date:** 2026-12-22  
**Status:** planning gate. No frontier API execution or scientific result is recorded here.

This note defines how to add hosted frontier models after the local MLX calibration and
mechanism pre-experiment. It keeps the local white-box track and the hosted black-box track as
separate access tiers. A hosted run may supply external-validity evidence only after its receipts,
budget, evaluator, and confirmation gates pass.

## Local pre-experiment update, 2026-12-23

The bounded local model inventory and six-checkpoint synthetic pre-experiment are now complete for
the recorded stores. The corrected local grid retained 288 target-prompt rows with no exact
target-blind matches. The six-model paired probe completed 55 generation units and 104 evaluator
pairs per checkpoint, with no runtime, evaluator, or diagnostic failures. Across 30 fixed
model-by-prefix contrasts, 27 showed lower target NLL for at least seven of the same eight
synthetic strings relative to the suffix-only prompt. No target-blind paired generation exactly
matched its assigned string, while the target-visible copy arm matched 11 of 288 rows. This is
finite synthetic description and mechanism-hypothesis evidence, not a benchmark result, a model
ranking, or independent-family inference. Qwen3-1.7B also completed a 24-cell activation-interchange
engineering screen over one arithmetic task family. Capture and no-op controls passed, while
answer-margin changes were mixed and at most 0.25 in absolute value. The screen does not provide
population evidence because it has no independent task families, permutation control, or held-out
confirmation. The earlier repeatable single-pair `+0.375` result does not describe a stable
direction across that finite screen. A separate Qwen3-1.7B teacher-forced query trace completed 48
fixed prompt-target diagnostics, recording target token IDs, token-level NLL, first-token ranks, and
top-five next-token log-probabilities. The target ranked first in one row. It excludes hidden
activations and chain-of-thought and remains discovery-only diagnostic evidence. Exact identities
and limitations are in
[`2026-12-23-local-mlx-interpretability-preexperiment.md`](2026-12-23-local-mlx-interpretability-preexperiment.md).
The post hoc first-token-down/second-token-up pattern appears in all ten two-target-by-prefix cells
for Qwen3-1.7B, but only one of ten for DeepSeek 1.5B 8-bit and none for Qwen3-4B or DeepSeek 1.5B
4-bit. The two Llama tokenizers represent every target in this grid as one token, so those rows
cannot test a second-position contrast. The observed pattern is checkpoint- and tokenizer-conditional
and should not be presented as a local-model-wide mechanism.

A later follow-up froze a separate 64-string, four-family tokenizer-conditioned target map and ran
all six checkpoints against one reference query and five fixed prefixes. All 2,304 rows completed,
with no generation or diagnostic failures, and the exact-match evaluator returned
0/2,304 matches. Two-position target NLL and deterministic top-five token traces were retained for
each row. The first-down/second-up direction occurred in 25 to 86 of 320 fixed target-by-prefix cells per
checkpoint. It appeared in every checkpoint but at different frequencies, so these counts do not
support a uniform model-level pattern. The generated strings were not
lexically screened, so the set is not described as verified nonwords. The full receipt and limits
are in
[`2026-12-23-local-mlx-position-followup.md`](2026-12-23-local-mlx-position-followup.md). This
adds token-level exploratory visibility but no hidden-state, causal, or compression-mechanism
evidence.

A separate six-checkpoint semantic-cue grid completed 144 synthetic rows. It produced five exact
association matches among 48, 32/48 literal-copy matches, and 0/48 neutral matches. A Qwen-only
visible-output replay reproduced the earlier raw-output digests for all 24 rows and showed why
exact and semantic endpoints must remain separately specified: five nonmatching association
outputs contain the target with additional formatting or explanation, while two stop before the
target at the 16-token cap. This is post hoc diagnostic evidence, not a semantic score or
independent replication. The local stage therefore has useful output- and logit-level hypotheses,
but no supported mechanism, benchmark, or frontier-model comparison result.

This local stage is a completed plumbing and descriptive pre-experiment. It does not satisfy the
protected-cohort scientific gates and does not need to be enlarged by adding models to the current
denominator. Any later open-model comparison should use frozen natural or legally cleared targets,
independent family lineage, declared endpoints, a matched proposer/evaluator resource vector, and
fresh confirmation. Hosted API models remain a separate access tier and may begin only with a
synthetic-only calibration after account, retention, request logging, and spending limits have been
checked and the request is specifically authorized.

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

## Dated candidate shortlist

The following are concrete provider-documentation examples checked on 2026-12-23 Asia/Shanghai
(2026-12-22 UTC). They are
shortlist entries only. They do not establish account access, quota, contractual eligibility, or
authorization to make a paid call.

| Candidate | Exact API model ID | Published standard text price per MTok | Design consequence |
|---|---|---:|---|
| Claude Opus 5.6 | `claude-opus-5-6` | $4 input / $20 output | Adaptive thinking is always on, with effort control. Treat reported usage and hidden reasoning behavior as provider-specific and do not equate it with local MLX forward passes. |
| GPT-6.3 Astra | `gpt-6.3-astra` | $8 input / $40 output | Freeze reasoning effort and endpoint. The provider documents separate cached-input, cache-write, batch, and long-context rates, so the run must avoid accidental tier changes or record them explicitly. |
| Claude Sonnet 5.6, optional cost control | `claude-sonnet-5-6` | $2 input / $10 output | A lower-cost same-provider comparison candidate if the question requires it. |
| GPT-6.2 Sol, optional cost control | `gpt-6.2-sol` | $2 input / $10 output | A lower-cost same-provider comparison candidate if the question requires it. |

Prices and model availability can change. Recheck the live provider pages immediately before any
future budget freeze. The Opus 5.6 documentation also states a 30-day data-retention requirement
unless the organization is eligible for zero data retention. OpenAI's API documentation describes
up to 30-day default abuse-monitoring retention and says zero-retention controls require approval.
Those documented defaults are not evidence of this project's account settings or eligibility.

The next hosted step, if separately authorized, is a no-protected-data synthetic calibration. Before
even that request, verify the project account, endpoint entitlement, billing state, spend cap, current
price schedule, retention settings, and request logging in the provider console. Do not enable
billing or send a paid request from this plan. Protected or natural payloads remain barred from
provider transfer until legal rights, provider-specific retention, account controls, and an explicit
protected-data release protocol are independently cleared.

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

## Receipt requirements

Every request gets a request identity and an immutable receipt containing:

1. target, prompt, candidate, evaluator and phase digests
2. model and provider identity, request parameters, seed and output cap
3. request/response status, stop reason, retry count, timeout or refusal state
4. raw returned text, normalized text used by the evaluator, token usage as returned by the provider,
   latency, and billed usage when available
5. failure-inclusive terminal state and the reason a row was excluded from any later selection
6. a self-excluding canonical digest plus a raw-file digest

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
3. Run one small synthetic calibration for each selected hosted model and preserve all failures.
4. Independently review the evaluator, budget manifest, and request receipts.
5. Acquire and freeze protected payload rights, lineage, contamination, and family map.
6. Run the preregistered matched-budget discovery and fresh confirmation study.
7. Report local mechanism diagnostics, hosted black-box replication, and protected confirmation as
   separate result families.

## Provider references checked 2026-12-23 Asia/Shanghai (2026-12-22 UTC)

- Anthropic, [Claude Opus 5.6 model card and API specification](https://platform.claude.com/docs/en/models/opus-5-6/overview), including model ID, release date, adaptive-thinking behavior, price, and retention requirement.
- Anthropic, [Claude Sonnet 5.6 model card](https://platform.claude.com/docs/en/models/sonnet-5-6/overview), for the optional same-provider cost control.
- Anthropic, [API and data retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention), for provider retention conditions.
- OpenAI, [GPT-6.3 Astra model page](https://developers.openai.com/api/docs/models/gpt-6.3-astra), including model ID, standard price, reasoning-effort options, and rate-tier notes.
- OpenAI, [GPT-6.2 Sol model page](https://developers.openai.com/api/docs/models/gpt-6.2-sol), for the optional same-provider cost control.
- OpenAI, [API data controls](https://developers.openai.com/api/docs/guides/your-data), for default abuse-monitoring retention and approval-gated retention controls.

The provisional working title can remain result-contingent. This plan does not create a benchmark
claim, a model ranking, or a population reliability claim.
