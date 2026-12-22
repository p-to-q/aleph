# Local MLX token-logit mechanism pre-experiment

**Date:** 2026-12-22  
**Status:** synthetic-only mechanism diagnostics. These artifacts extend the
black-box local MLX probe with teacher-forced token evidence. They are retained
for hypothesis generation and reproducibility. They are outside every Pilot-A
scientific denominator and do not support model ranking, transfer, or
population claims.

## What was run

Six locally available MLX checkpoints were evaluated on the same owner-authored
synthetic grid used by the black-box probe. The grid has eight targets across
four descriptive families and six prefixes (``, `reply`, `answer`, `output`,
`respond with`, and `emit the token`), for 48 rows per model. Each row keeps
the rendered prompt length, target token IDs and decoded token strings, the
negative log-likelihood of every target token under teacher forcing, the mean
target NLL, the rank of the first target token in the next-token distribution,
and the top five first-token candidates with log probabilities.

The reproducible implementation is
`search/pilot_a/local_mlx_logit_probe.py`. It applies the tokenizer chat
template, performs one forward pass over prompt plus target, and writes a
canonical JSON artifact with a self-excluding `artifactSha256`. The model,
tokenizer, MLX backend, and neural-network log-softmax operation are injected
in tests, so contract tests run without installing MLX. A live rerun uses the
same script under the pinned MLX-LM interpreter, for example:

```text
python3 search/pilot_a/local_mlx_logit_probe.py \
  /path/to/model-snapshot --model-name Qwen3-1.7B-4bit \
  --output search/pilot_a/calibration/local-mlx-logit-20261222/qwen3-1p7b.json
```

The checked-in files are append-only records from the 2026-12-22 local run.
`artifactSha256` is the canonical payload identity supplied by the run, while
`rawFileSha256` below is recomputed over the checked-in JSON bytes.

## Artifact register

| Model | Model path | Model file SHA-256 | Artifact SHA-256 | Raw file SHA-256 | Rows | First-token top-1 | Mean target NLL | Median first-token rank |
|---|---|---|---|---|---:|---:|---:|---:|
| Qwen3-1.7B-4bit | `/Users/dujiayi/.cache/huggingface/hub/models--mlx-community/Qwen3-1.7B-4bit/snapshots/3b1b1768f8f8cf8351c712464f906e86c2b8269e` | `0e86d9677e519323849eac1bc272caae88567a481ff188c431f70be543d9995f` | `3f1467a3494909c3dd226069164dcd2dacaa49999b9270697a8f8754db59b53a` | `3443e8aaf9b25e92b231021a01ddb48515f7300c693ed73722bba50572dbe6a3` | 48 | 5/48 | 12.373590 | 549 |
| Qwen3-4B-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/Qwen3-4B-4bit` | `e240c0bdc0ebb0681bf0da0f98d9719fd6ebe269a3633f81542c13e81345651d` | `cfc583c6ccbadc3f46d1c07f86be0e77ed5a784328e37ed30f4305d1c1a706c3` | `4057eea23ab3646eccae7331aa728d33a7d67d472990e9749877d184bb1dcdf0` | 48 | 5/48 | 14.679133 | 43 |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-4bit` | `52809782c0af2ebd9c8a4269baaa3f219daab4f9bdd4f54c0d5d84352dc53edd` | `d3a2a90d92db1ee8c089cd01df69fc1f6580a039d52e6e205e991324b4d36c66` | `b8fa57dd7e656a6a74e74bffeab61dde886fa91bdac5e1a312311790b29b8a10` | 48 | 0/48 | 20.916362 | 20,306 |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-8bit` | `fcaf9e5f931799b433d58ada2ab84d5c3dfc159f131a9029b06e350322d23c60` | `376428cad561743ca1a05ed36b197d52e4dc3ee62368fe22645a1db0609439e0` | `1425955205d3be8608c13706806f34b941fcf508d54ebea4aa307060671916f2` | 48 | 0/48 | 22.104882 | 23,261 |
| Llama-3.2-1B-Instruct-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/Llama-3.2-1B-Instruct-4bit` | `35e396644bca888eec399f9c0f843ec7fa78b8f8c5e06841661be62b4edf96dd` | `779a6d667a3d3bb01791799d2add9d7fb183e4cd670eee559a57fce9320d405a` | `4d2f04b0d7fba3db0814e46610cde9343b6ffd0043265455f0b2531ea80c9d8b` | 48 | 0/48 | 16.207940 | 116,133 |
| Llama-3.2-3B-Instruct-4bit | `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/Llama-3.2-3B-Instruct-4bit` | `d75e1ee0ea653cc5b76191ec934c7c0d568e94d4e47846619f1f4bc715b7b265` | `895a522be6f6d8d3e6a8cfd03cd5e2a9a476948c3c9c1d9cb6c748f3bf354ff7` | `6989dc7da318894411544e37ff03058399e977e5d02d935d4a64b9fddfa48b83` | 48 | 0/48 | 15.125965 | 67,682 |

All rows use temperature-zero teacher forcing and the model tokenizer's chat
template. The runtime recorded by the artifacts is `mlx-lm 0.31.3`. The
Qwen3-1.7B snapshot is pinned by revision
`3b1b1768f8f8cf8351c712464f906e86c2b8269e`. The other five paths are local
Full Moon directories and are identified by their model-file hashes.

## What the retained logits can support

The complete rows permit later, predeclared analyses of prefix sensitivity,
token-level uncertainty, target-token competition, and the relationship
between teacher-forced likelihood and black-box generated text. They can show
where a target is locally plausible in the next-token distribution even when a
greedy continuation does not emit it. They can also reveal whether a prefix
changes the first-token candidate set or shifts uncertainty across target
positions.

These are mechanism hypotheses. Teacher-forced NLL and first-token rank are
conditional diagnostics, not sampled exact-match rates, and top-five logits do
not establish causal interpretability or a circuit-level explanation. A future
mechanism study should predeclare a larger grammar, include repeated seeds or
controlled temperatures where applicable, separate target and prefix families,
retain all token-level rows, and use an evaluator independent of the generator.
Claims about readability, usefulness, transfer, or natural-task performance
require blinded or held-out evidence of their own.

## Boundary

The six artifacts contain 288 synthetic rows and no protected or natural
payloads. They do not establish a benchmark, optimizer superiority,
generalization, cross-model transfer, or a population reliability frontier.
They are a local pre-experiment intended to expose inspectable model behavior
and to guide the design of a future protected cohort.
