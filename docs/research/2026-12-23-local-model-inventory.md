# Local model inventory snapshot

**Initial inventory:** 2026-12-23
**Read-only boundary recheck:** 2026-12-25
**Scope:** Read-only local file inventory and receipt-identity check. This is not a model ranking,
benchmark, or scientific result.

The six complete local MLX text-generation checkpoints in this bounded inventory were subsequently
run through the source-bound, corrected synthetic prompt-sensitivity pre-experiment and the later
token-position follow-up. See
[`2026-12-23-local-mlx-interpretability-preexperiment.md`](2026-12-23-local-mlx-interpretability-preexperiment.md)
for the earlier per-checkpoint receipts and tokenization correction, then
[`2026-12-23-local-mlx-position-followup.md`](2026-12-23-local-mlx-position-followup.md) for the
separately frozen position diagnostic. The inventory and experiments cover the named Full Moon and
cache locations below. They do not establish that every local directory or application store on the
machine contains no additional model.

## Scope and method

Inspected the Full Moon MLX model store, the local Hugging Face hub cache, the FluidAudio
application store, and a scoped auxiliary model cache. Checked common Ollama, LM Studio, Torch
checkpoint, and generic MLX cache locations for presence. Machine-specific absolute paths,
usernames, and unrelated application or project names are omitted because they do not help
reproduce the receipt-bound model identities.

Commands and checks used `find`, `stat`, `git` receipt reads, and Python standard-library file and
JSON inspection. Safetensors checks read only the eight-byte header length and JSON header, then
checked tensor offset bounds, index references, config/index metadata, and file sizes. No model
library load or inference call was made during this inventory. Full-file SHA-256 reads were used
only for the receipt identity comparisons below. The later model executions are recorded separately
in the linked pre-experiment note. No online lookup was used.

This inventory is bounded to those roots and stores. A second filename-only scan covered the home
directory outside the application-library area for model-shaped files larger than 20 MiB, excluding
source and build caches. Separate scans covered common model/app stores and the known Hugging Face
and auxiliary caches. Additional OCR, speech, audio, vision, embedding, and research-checkpoint
artifacts were found. They were not treated as general text-generation checkpoints and were not
loaded or run. The common locations checked and absent were `~/.ollama/models`, the LM Studio model
store under `~/Library/Application Support`, `~/.cache/torch/hub/checkpoints`, and `~/.cache/mlx`.
The Full Moon and FluidAudio stores were present.

The second scan was based on filenames and file sizes. It can miss models stored in unrecognized
formats, databases, application-managed archives, external volumes, or remote stores. The supported
claim is therefore that all six complete MLX text-generation checkpoints found in the two named
generation stores were run in the synthetic pre-experiment. It is not a proof that every model on
the machine was found or evaluated.

## Complete local MLX generation checkpoints

Five complete checkpoints were present in Full Moon and one pinned snapshot was present in the
Hugging Face cache. Configs and safetensors headers were readable. Each checkpoint had a weight
file, a safetensors index whose references pointed to that file, and in-bounds tensor offsets.
Index `total_size` values describe tensor payload bytes and are smaller than the corresponding
weight file sizes because the safetensors file also contains its header.

| Checkpoint | Location | Weight file bytes | Header tensors | Index entries |
|---|---|---:|---:|---:|
| Qwen3-4B-4bit | Full Moon | 2,263,022,529 | 904 | 904 |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | Full Moon | 999,901,724 | 735 | 735 |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | Full Moon | 1,888,373,967 | 735 | 735 |
| Llama-3.2-1B-Instruct-4bit | Full Moon | 695,283,921 | 372 | 372 |
| Llama-3.2-3B-Instruct-4bit | Full Moon | 1,807,496,278 | 648 | 648 |
| Qwen3-1.7B-4bit | HF snapshot `3b1b1768f8f8cf8351c712464f906e86c2b8269e` | 968,080,210 | 704 | 704 |

The Qwen3-8B-4bit cache is incomplete in the inspected HF root. Its `.locks/models--mlx-community--Qwen3-8B-4bit` directory has zero-byte lock files, with no corresponding model directory, snapshot, or weight payload. Lock markers alone do not constitute a checkpoint.

## Other local model artifacts

The broader scan also found these non-candidate classes. Their presence confirms that “local model”
is wider than the six MLX text generators, while their task types and storage formats make them
inappropriate for the current prompt-generation grid.

- A Qwen3 embedding GGUF checkpoint. It is an embedding model and no compatible GGUF runtime was
  identified during this audit.
- OCR and speech-recognition packages in application-managed storage, plus audio, vision,
  embedding, and research-checkpoint files in auxiliary caches. These were inventoried only by
  file type or model name and were not tested as Aleph text generators. No compatible GGUF runtime
  was identified for the local Qwen3 embedding artifact.

## Runtime versions

The two repository interpreters reported Python 3.13.2, MLX 0.31.2, and MLX-LM 0.31.3:

- `search/.venv/bin/python`
- `.venv/bin/python`

Versions were queried through interpreter `--version` and `importlib.metadata`. No model was
loaded in either environment.

## December 25 boundary recheck

On 2026-12-25, the named generation stores and auxiliary artifact path above were checked for
continued presence. The scoped safetensors and index/header checks were not repeated. The six
December 22 target-blind receipt snapshot digests were recomputed from the current local model
files using the repository `snapshot_files` and canonical `digest` functions. Five still match.
The Llama-3.2-1B weight SHA-256 still matches its historical receipt, while its complete snapshot
digest remains different. The eleven inspected Qwen3-8B lock files remain zero bytes, and no
corresponding model directory was present in the inspected Hugging Face root. Both specified
interpreters still report the versions listed above. This recheck read local metadata and hashes
only. It did not load a model, run inference, modify model files, or alter receipts.

### Target-blind v0.3 coverage recheck

On 2026-12-25, the frozen target-blind v0.3 aggregate at
`search/pilot_a/calibration/local-mlx-target-blind-grid-20261223-v030/receipts/grid.json`
was replay-verified with canonical grid digest
`sha256:2bae57e7f5a84bc472f8ab8d4a78b067ad12006a9c017c1f1ec8bfc63f640522`. It contains one
verified 48-row receipt for each of the six complete local generation checkpoints. Each current
on-disk full snapshot digest and model-weight byte SHA-256 matches its v0.3 receipt; the identities
are kept distinct below. Receipt `modelRevision` and `tokenizerRevision` fields remain
`local-path-unpinned`, so these file digests do not assert an upstream revision beyond the exact
local snapshot evidence.

| Checkpoint | Current full snapshot digest | Weight-file SHA-256 | v0.3 receipt digest |
|---|---|---|---|
| Qwen3-1.7B-4bit | `sha256:56e652258999ec2bc54f1af527e448a5582fd16163e716d9f23694742bbeab61` | `sha256:0e86d9677e519323849eac1bc272caae88567a481ff188c431f70be543d9995f` | `sha256:57cc2a885b7fcf6c884f3d86103dec79a48ae253258133346538d9ceef74b6df` |
| Qwen3-4B-4bit | `sha256:02e9223bb02124e83481eade5d5908d777519d1a158a5ead40a0922b273ecdea` | `sha256:e240c0bdc0ebb0681bf0da0f98d9719fd6ebe269a3633f81542c13e81345651d` | `sha256:42b68391ef69e90ee3b1a85aa30f401fc4fde83a13e74dea27c16c71338254dd` |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | `sha256:7d89cf5653235fa6efcdb9af0d59abdb48974b6196f153cfc0b6153399dae851` | `sha256:52809782c0af2ebd9c8a4269baaa3f219daab4f9bdd4f54c0d5d84352dc53edd` | `sha256:158058794d24757851ee7f82b6fed48dfdfe1432bba86742d6fb9d431c4cb88a` |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | `sha256:99786f5c102130a43298492af822006823015c59fd2058ae30ef5c7550e73034` | `sha256:fcaf9e5f931799b433d58ada2ab84d5c3dfc159f131a9029b06e350322d23c60` | `sha256:6f4a8f4773c3b04bbcdd6db6412c3f5198143deac029de77b7c0fbc599ba4fab` |
| Llama-3.2-1B-Instruct-4bit | `sha256:ae060c8253213c541157e53ad3d0d14481042fde41f405bc525b541a3aa7bfb7` | `sha256:35e396644bca888eec399f9c0f843ec7fa78b8f8c5e06841661be62b4edf96dd` | `sha256:fc5664af61f86622c10ee449f48c8a63a9f0b0f9932964357e05b49054abfbe4` |
| Llama-3.2-3B-Instruct-4bit | `sha256:32cd6e9ecdf24f11051c694186f4e19f25bc21e5db8820b4758b40ce9a6755e4` | `sha256:d75e1ee0ea653cc5b76191ec934c7c0d568e94d4e47846619f1f4bc715b7b265` | `sha256:d460601b22b7b7c1dde43ef8c0cfc61333087fc6dc4e23bf84e1803083d03489` |

Both adjacent repository Python 3.13.2 environments, `search/.venv/bin/python` and `.venv/bin/python`,
provide MLX 0.31.2 and MLX-LM 0.31.3. The standard Hugging Face cache also contains the
`duj626/ants-ts-periodic` entry, whose recorded files have no text-generation weight/config
checkpoint; Qwen3-8B-4bit has only zero-byte lock files and no snapshot or weights. Neither is an
eligible target-blind generation checkpoint. All complete local generative checkpoints in the
bounded named stores are already covered by the six verified receipts, so no distinct eligible
checkpoint remains and no additional calibration was run. These receipts remain synthetic-only and
outside the scientific denominator; no model-performance or mechanism claim follows.

## Historical December 22 target-blind grid receipt identities

For each of the six receipts in
`search/pilot_a/calibration/local-mlx-target-blind-grid-20261222/receipts/`, the current
snapshot file records were read and canonicalized with the repository's `snapshot_files` and
`digest` implementations. The stored grid receipt files were left unchanged.

| Checkpoint | Receipt `snapshotFilesDigest` | Current on-disk digest | Full snapshot match | Weight SHA-256 match |
|---|---|---|---|---|
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | `7d89cf5653235fa6efcdb9af0d59abdb48974b6196f153cfc0b6153399dae851` | same | yes | yes |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | `99786f5c102130a43298492af822006823015c59fd2058ae30ef5c7550e73034` | same | yes | yes |
| Llama-3.2-1B-Instruct-4bit | `e106dc3b08ac5269b8844e284d22e1f98a3fb068b0b6b49153232c7d69f2919c` | `ae060c8253213c541157e53ad3d0d14481042fde41f405bc525b541a3aa7bfb7` | no | yes |
| Llama-3.2-3B-Instruct-4bit | `32cd6e9ecdf24f11051c694186f4e19f25bc21e5db8820b4758b40ce9a6755e4` | same | yes | yes |
| Qwen3-1.7B-4bit | `56e652258999ec2bc54f1af527e448a5582fd16163e716d9f23694742bbeab61` | same | yes | yes |
| Qwen3-4B-4bit | `02e9223bb02124e83481eade5d5908d777519d1a158a5ead40a0922b273ecdea` | same | yes | yes |

These are the pre-correction December 22 receipts. Five of six complete snapshot digests match.
For Llama-3.2-1B, the weight file's full-byte SHA-256
matches its grid receipt, while the aggregate snapshot digest differs. The separately archived
2026-12-23 refresh uses that different full snapshot digest and reports changed generated outputs
and diagnostics relative to the old receipt. The refresh is therefore not a same-snapshot
replication. The receipts do not identify which non-weight snapshot file accounts for the digest
difference, and these descriptive differences support no causal or scientific claim.

The corrected December 23 target-blind v0.3 run and paired v0.4 prompt-sensitivity run both bind
the current six snapshot digests. All six full snapshot digests recomputed from the recorded local
paths matched both source-bound artifact sets and the separately frozen v0.20 token-position
follow-up receipts. The corrected target-blind grid records 288 rows,
zero exact target matches, and no generation or diagnostic failures. The paired probe records 55
generation units and 104 evaluator pairs per model. Its per-checkpoint digests and the activation
screen boundaries are in
[`2026-12-23-local-mlx-interpretability-preexperiment.md`](2026-12-23-local-mlx-interpretability-preexperiment.md).

All grid and paired-pilot observations remain synthetic-only controls and exploratory diagnostics.
This inventory does not interpret them as model quality, target accessibility, compression
performance, or evidence for the Pilot-A scientific denominator. The six checkpoints cover three
base model families and include two DeepSeek quantizations; they are six tested checkpoint variants,
not six independent architecture-level replications.

## December 26 additional checkpoint and synthetic calibration

A subsequent 2026-12-26 cache inspection found a complete MLX checkpoint not present in the bounded December 25 inventory: `mlx-community/MiniCPM5-2B-chat-mlx-4bit`, pinned at `813f0481cfbef1e95f529c52fa6300788022247b`. Its 1,416,035,216-byte weight file matches the Hub LFS SHA-256 `c207798696a4a454e7ac211b25227625466c693335941cee8904fb922f295cc1`. The README, chat template, config, conversion metadata, generation config, safetensors index, tokenizer, and tokenizer config also match their Hub Git blob IDs. Hub metadata reports an Apache-2.0 license and names `openbmb/MiniCPM5-2B` revision `d51d4c66ed6602a87bb6db31e61f0517e04cac22` as the quantized base. These checks use public revision metadata and local file hashes only.

The pinned checkpoint was run through the existing six-prefix by eight-target teacher-forced synthetic logit probe. Its 48 rows exactly reproduce on a second execution under MLX 0.31.2 and MLX-LM 0.31.3. The artifact and its limits are recorded in [`2026-12-26-local-mlx-logit-minicpm5-calibration.md`](2026-12-26-local-mlx-logit-minicpm5-calibration.md). This update makes the earlier statement about no distinct eligible checkpoint explicitly time-bounded to the December 25 scan. The added checkpoint is not a new scientific cohort, and its synthetic calibration does not establish model quality, cross-model transfer, or a benchmark result.
