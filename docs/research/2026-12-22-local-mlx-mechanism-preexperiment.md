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
| Qwen3-1.7B-4bit | `/Users/dujiayi/.cache/huggingface/hub/models--mlx-community--Qwen3-1.7B-4bit/snapshots/3b1b1768f8f8cf8351c712464f906e86c2b8269e` | `0e86d9677e519323849eac1bc272caae88567a481ff188c431f70be543d9995f` | `317bbf1942281b77b206725d93b4fea6c5a7493483c1a2cb3b6b9f691d8e44a3` | `4bd7a73052ec9a666931b753c45cbb7c757ef30c55a68d8eb18bdd6a09cd7eb1` | 48 | 0 | 24 | 1 | 23 | 15.9167 | 47.744178 |
| Qwen3-4B-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/Qwen3-4B-4bit` | `e240c0bdc0ebb0681bf0da0f98d9719fd6ebe269a3633f81542c13e81345651d` | `928b4047b9e369bc2499b14ab7fbb10d8712055a59753693cd7fe635709c8834` | `ebefbe5a822539d2a419e8e065b4dc40dfd7c04af99df32000fa65107429b466` | 48 | 1 | 31 | 6 | 10 | 14.7083 | 74.467497 |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-4bit` | `52809782c0af2ebd9c8a4269baaa3f219daab4f9bdd4f54c0d5d84352dc53edd` | `9e7cca15223beb024f88204a9486d543d88ebf1c272b704489876b509968c129` | `455fbd6a01ee90612e58bf90b2024af2e570f6fc70030503cf52bc0874e9928b` | 48 | 0 | 40 | 0 | 8 | 17.0000 | 32.768366 |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-8bit` | `fcaf9e5f931799b433d58ada2ab84d5c3dfc159f131a9029b06e350322d23c60` | `57e7fbd02ce690d285a85cbae2f49725bc212e4371c5f0f75f70d39210dfa897` | `3ce9c109aa693aae1e5559f4f3f0d598fb2c8c9cb4c619e59e90568202f3a82` | 48 | 0 | 44 | 0 | 4 | 17.0000 | 37.819501 |
| Llama-3.2-1B-Instruct-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/Llama-3.2-1B-Instruct-4bit` | `35e396644bca888eec399f9c0f843ec7fa78b8f8c5e06841661be62b4edf96dd` | `3ac6cc52cefe332ed1ae90a9010cbd469df5c9c1cd90004973828fa451bf9170` | `1e5510d550dc341d4baff60e1550a6ab472458f58ee40743709ef213dc791b5e` | 48 | 2 | 32 | 2 | 12 | 15.5417 | 30.196906 |
| Llama-3.2-3B-Instruct-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/Llama-3.2-3B-Instruct-4bit` | `d75e1ee0ea653cc5b76191ec934c7c0d568e94d4e47846619f1f4bc715b7b265` | `5ab6cd6397c70e9bb804fb7caaa053bac8b5b22f47a6154812239aadf9fa189d` | `857202917628aaf355e1933bf57dc1a488d952529dc56179af0b87bf44322bf6` | 48 | 8 | 24 | 0 | 16 | 13.2083 | 75.327717 |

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
fields. No receipt is rewritten because changing its payload would invalidate
its stored `artifactSha256`. Any future mechanism receipt intended for a
promotion-aware pipeline must use a new schema revision and include
`modelRevision`, `scientificUse=false`, `syntheticOnly=true`, and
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
