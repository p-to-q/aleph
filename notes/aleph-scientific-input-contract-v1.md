# Aleph scientific input contract v1

This note defines the minimum input boundary for a real Pilot-A scientific run. It is a readiness contract, not a result. The promotion gate is read-only and must return typed blocks until every boundary below is present and digest-bound. The checked-in structured feasibility fixture remains `scientificUse=false` and cannot enter a scientific denominator.

## Required artifacts and identities

| Artifact | Required fields or files | Visibility |
| --- | --- | --- |
| Frozen target-set metadata | `targetSetId`, version, target IDs, `targetDigest`, split, source kind/stratum, contamination status, screen version, evidence digest. The standard layout is 16 development, 8 confirmation, and 16 held-out targets. | Public metadata is allowed. Target content is excluded. |
| Run manifest | Manifest schema, study/version/time, model ID and revision, tokenizer/runtime digests, `targetSetId`, confirmation protocol, contamination-ledger version, declared methods, access tiers, multidimensional budgets, method config digests. | Public, before execution. |
| Private target bundle | JSONL file or directory of JSON/JSONL records. Each record has `schema=aleph-pilot-a-private-target/0.1.0`, `targetId`, matching `targetDigest`, `materialKind` (`payload` or `predicate`), exactly one `payload` or `predicate` field, and `materialDigest = digest({materialKind, field: material})`. The bundle binds `targetSetId`, `targetSetDigest`, split, and its own bundle digest. Coverage must be exact for the requested split with no duplicate, extra, or wrong-split IDs. | Payloads and predicate text are private. IDs and digests may be disclosed. |
| Bound run projection | `schema=aleph-pilot-a-bound-run-manifest/0.1.0`, public manifest, `targetMaterialBundleDigest`, `targetSetId`, `targetSetDigest`, and split. | Public digest-only projection. |
| Evaluator protocol | A separately versioned evaluator declaration and `evaluatorProtocolDigest`. It must define the allowed predicate operations, output schema, pass/fail/indeterminate behavior, and failure handling. The target-material loader treats predicates as opaque and never executes them. | Protocol and code can be public. Private predicate text remains private when disclosure would leak targets. |
| Renderer envelope | For a scientific run, `scientificUse=true` and digest-bound `promptDigest`, `bundleDigest`, `targetDigest`, `materialDigest`, `evaluatorProtocolDigest`, phase, split, visibility, and copy policy. Public renderer fixtures with `scientificUse=false` are readiness-only. | Prompt/material bytes private for scientific targets. Envelope metadata and digests can be public. |
| Selection and confirmation identities | Independent digest-bound candidate freeze, confirmation sample set, randomness identity, and renderer-to-baseline visibility mapping. A manifest digest cannot substitute for any of these. | Declarations and digests can be public before execution. Held-out contents remain private. |
| Archive and replay | Paired archive bound to the manifest digest, with failure-inclusive method/target/seed records and request/receipt digests. Replay must expose `archiveDigest` matching the parsed archive. | Archive metadata and receipts can be public subject to target leakage review. |

The gate also requires a private-material declaration with `visibility=private` and a valid `materialDigest`. Missing any artifact, digest, or cross-object binding is a block. No model, evaluator, or scientific row is written by the gate.

## Evaluator predicates

A scientific evaluator must be independently versioned and identified by digest. It must specify executable, deterministic predicates or a constrained allowlist, canonical output interpretation, and explicit `completed`, `failed`, `blocked`, and `indeterminate` semantics. The loader only validates the declared material and digest. Execution belongs to the evaluator implementation, whose receipt must bind the source material digest, evaluator protocol digest, status, and observed output. A predicate name or renderer field alone is not evidence that an evaluator ran correctly.

## Public versus private boundary

Public artifacts may include schemas, versions, model/runtime identities, method declarations, budgets, target IDs, target-set and bundle digests, contamination-screen receipts, evaluator protocol/code identities, candidate/sample/randomness declarations, and digest-only archive/replay metadata. Private artifacts include target payloads, predicate text, held-out material, and any renderer prompt that would reveal those contents. Publishing a digest does not publish the material it identifies. Any post-run release of prompts or outputs requires a separate leakage review.

## Minimal one-target smoke

A one-target smoke is sufficient to validate plumbing, not to support a scientific estimate. It needs a dedicated smoke manifest naming one target and one model/interface, one private bundle containing exactly that target with matching digest, one evaluator protocol and predicate, one candidate-freeze declaration, one randomness identity, one confirmation-sample declaration if the phase is confirmation, one visibility mapping, one renderer envelope, one archive record, and one replay receipt. The run must remain clearly labelled smoke/readiness unless the target belongs to a pre-registered scientific split and the independent confirmation rule is satisfied.

## Full Pilot-A input

The complete batch needs the frozen 16/8/16 target layout, exact private material for every required split, source-group/member-role layout and contamination evidence, all declared methods and matched budgets, separate discovery candidate freeze, untouched confirmation and held-out material, fixed confirmation sample-set digest, per-run randomness identity, evaluator protocol and receipts, renderer visibility mapping, failure-inclusive archive records for every method-target-seed cell, and replay plus manifest/target-material digest bindings. Discovery may inspect only its allowed split. Confirmation must use a fresh precommitted sample set. Held-out material must remain inaccessible until its registered evaluation phase.

## Review-head status (2026-12-22, current review head `00d4431`)

The review sequence culminating in `5315097`, following documentation commit `57770a8`, adds the current fail-closed paired-block estimator contract. Estimation requires a supplied `ArchiveCoverageSpec` bound to a complete `ArchiveCoverageResult`: the declared coverage digest, split, and expected record count must agree, and the result's manifest and archive digests must match the analysis artifact. The coverage specification must include both compared methods and declare exactly one target/seed paired unit per analysis pair; it may include additional methods. An explicit independent-unit attestation is also required. The median paired difference and exact sign interval are protocol outputs. They do not supply a scientific denominator or result, and the estimator is not itself a paper-level scientific contribution.

Archive-aware row validation and receipt binding remain required before an analysis artifact can be treated as admissible input. The repository now contains an owner-authored Stage-1 bundle with deterministic evaluator predicates, plus a pinned Qwen3-1.7B development calibration and replayable sidecars. Those sidecars are explicitly `scientificUse=false` and the scientific denominator remains disabled. The receipts bind a private-record digest, while the checked-in `bundle.json` carries a distinct full-metadata digest. The analysis contract now links these legal identities explicitly, and the model-free development report replays successfully. Confirmation, held-out, matched-baseline comparison, and benchmark-readiness gates remain unmet. This does not change the manuscript's proposed contribution framing or its existing experiment gates.

Until the remaining inputs exist and the promotion gate returns `eligible=true`, Aleph must report the run as blocked or readiness-only. In particular, the public synthetic fixture or the checked-in owner-authored Stage-1 bundle cannot be converted into a benchmark score by adding a receipt or by relabelling its denominator.
