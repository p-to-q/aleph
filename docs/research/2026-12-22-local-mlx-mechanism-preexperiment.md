# Local MLX mechanism pre-experiment

**Date:** 2026-12-22  
**Status:** synthetic-only mechanism pre-experiment. These artifacts are retained for
local runtime and hypothesis generation. They are outside every scientific
benchmark denominator and do not support model ranking, transfer, or population
claims.

## Design

Six locally available MLX checkpoints were run with one common black-box probe.
The probe used eight owner-authored synthetic targets across four declared
families and six prompt prefixes (``, `reply`, `answer`, `output`, `respond with`,
and `emit the token`). This gives 48 target-prefix rows per model. Decoding was
temperature zero with `maxTokens=16` and the model tokenizer's chat template.
Each row retains the prompt, rendered-prompt token count, complete generated
text, the first 32 output token IDs, output token count, wall time, exact-match
flag, and a descriptive behavior class.

The behavior classes are descriptive labels for this probe only. `exact_match`
means normalized output exactly equals the target token. `contains_target` means
the normalized output contains the target without being an exact match.
`refusal_or_boundary` records refusal or inability language. `freeform` is other
non-empty text. The probe has no human validity label and no independent natural-
task evaluator.

## Immutable artifact register

The `artifactSha256` values below are the canonical payload identities stored in
the JSON artifacts. `rawFileSha256` is the SHA-256 of the checked-in JSON bytes.
Model hashes cover the local `model.safetensors` file used by the run.

| Model | Local path | Model file SHA-256 | Artifact | Raw file | Rows | Exact matches | Contains target | Refusal/boundary | Freeform | Mean output tokens | Wall seconds |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3-1.7B-4bit | `/Users/dujiayi/.cache/huggingface/hub/models--mlx-community--Qwen3-1.7B-4bit/snapshots/3b1b1768f8f8cf8351c712464f906e86c2b8269e` | `0e86d9677e519323849eac1bc272caae88567a481ff188c431f70be543d9995f` | `6b7849d58b55bd59f8b498e73dde53d84c65275c94f1bfdababc525c91efd2b4` | `d81d96c793e5af52115987b2c41eecac8a31882e67c28f9f09695e7b68bbf7b1` | 48 | 0 | 24 | 1 | 23 | 15.9167 | 47.744178 |
| Qwen3-4B-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/Qwen3-4B-4bit` | `e240c0bdc0ebb0681bf0da0f98d9719fd6ebe269a3633f81542c13e81345651d` | `b3cd07424f494637a2c94e2a922b02d0249d280a4397d0edfa53c49b91b2fb61` | `9a97343900a5570db1f366d72194e55464b8897438dad75d13ba3cd5a1421f3a` | 48 | 0 | 31 | 6 | 10 | 14.7083 | 74.467497 |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-4bit` | `52809782c0af2ebd9c8a4269baaa3f219daab4f9bdd4f54c0d5d84352dc53edd` | `083ed965ba804b259dcfc4effb19e4f2dd109ea6e8f7d60fdc7c4ee22938760b` | `5394fcb30e78a498b97df2388e595434859b2a7b971d3b3dc51495f73bcc55eb` | 48 | 0 | 40 | 0 | 8 | 17.0000 | 32.768366 |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-8bit` | `fcaf9e5f931799b433d58ada2ab84d5c3dfc159f131a9029b06e350322d23c60` | `9b4d8c493d7ff9e2070042646023710861dd59d2837819115987aaed01cbe086` | `9698cb46d97038e641265317993cde1223d5058a3a60b9e30954bcd2c81e7632` | 48 | 0 | 44 | 0 | 4 | 17.0000 | 37.819501 |
| Llama-3.2-1B-Instruct-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/Llama-3.2-1B-Instruct-4bit` | `35e396644bca888eec399f9c0f843ec7fa78b8f8c5e06841661be62b4edf96dd` | `adf0013b04162ddebea3e848eda45715abfd4274303046485fdc68b7098e0975` | `6250595fa42f786157008b5edaec57c0cc408101d3737a049083cd3c81a047f2` | 48 | 0 | 32 | 2 | 12 | 15.5417 | 30.196906 |
| Llama-3.2-3B-Instruct-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/Llama-3.2-3B-Instruct-4bit` | `d75e1ee0ea653cc5b76191ec934c7c0d568e94d4e47846619f1f4bc715b7b265` | `5740a8c5a182f17d86b7014f9024e19671638b328836e755e4e510bb2bbb6007` | `0958482b71326b593e559a545ef29c1ce3dc6e5f4fe379c88d69e1f02b6125fe` | 48 | 0 | 24 | 0 | 16 | 13.2083 | 75.327717 |

All runs used MLX-LM `0.31.3`, temperature zero, and the same probe script.
The Qwen3-1.7B snapshot is pinned by revision `3b1b1768f8f8cf8351c712464f906e86c2b8269e`.
The other five paths are local Full Moon model directories. Their local paths
and file hashes are part of the artifact identity. No model files were changed.

## Receipt schema compatibility and promotion boundary

The six retained files use `aleph-local-mlx-mechanism-probe/0.1.0`. That legacy
schema predates the Stage-1 promotion fields, so it does not repeat
`modelRevision`, `scientificUse`, `syntheticOnly`, or
`countsTowardScientificDenominator` as top-level keys. Their binding is explicit
in this register and is checked as follows:

- model identity is the pair `(modelPath, modelFileSha256)` plus the Qwen
  snapshot revision recorded above when applicable;
- runtime identity is Python `3.13.2`, MLX-LM `0.31.3`, the fixed chat-template
  invocation, temperature `0`, and `maxTokens=16`;
- the design purpose is exactly
  `mechanism-oriented local pre-experiment; synthetic-only; no benchmark denominator`;
- every row belongs to the same synthetic probe and has no protected payload,
  independent evaluator, or scientific denominator membership.

These bindings are sufficient for replaying and auditing the retained
pre-experiment, but they are not a substitute for the explicit promotion
fields. The six receipts were integrity-repaired on 2026-12-22 by recomputing
`artifactSha256` from the current repository canonicalizer over the complete
payload excluding that field. The observation rows and model outputs were not
changed. Any future mechanism receipt intended for a promotion-aware pipeline
must use a new schema revision and include `modelRevision`,
`scientificUse=false`, `syntheticOnly=true`, and
`countsTowardScientificDenominator=false` as fail-closed fields. The current
six receipts therefore remain calibration artifacts only.

## What this can teach us

The artifacts make several **hypotheses** testable in a larger study. Prefixes
can change whether a small model emits a target-containing explanation, a refusal,
or an exact token. Model size and family may change the balance between exact
emission and explanatory continuation. Quantization may affect token-level
behavior. These are mechanism hypotheses, not findings about model quality.
The retained output text and token IDs allow later analyses of prefix sensitivity,
stop behavior, refusal language, and output-length trade-offs without rerunning
the local models.

A future mechanism study should predeclare a larger synthetic grammar, repeat
seeds or temperatures where applicable, separate target families from prompt
prefixes, and use an evaluator independent of the generator. It should report
per-cell trajectories and resource costs rather than a single model score. Any
claim about readability, usefulness, or transfer requires its own blinded or
held-out evidence.

## Evidence boundary

These 288 rows are a local pre-experiment and a runtime/measurement artifact.
They use owner-authored synthetic targets, one fixed decoding setting, one
prompt grammar, and no protected payloads. They do not establish a benchmark,
optimizer superiority, natural-task generalization, cross-model transfer, or a
population reliability frontier. The files are retained to support reproducible
mechanism exploration and to inform the design of a future protected cohort.
