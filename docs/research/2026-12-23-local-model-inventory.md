# Local model inventory snapshot

**Date:** 2026-12-23  
**Scope:** Read-only local file inventory and receipt-identity check. This is not a model ranking,
benchmark, or scientific result.

The six complete local MLX text-generation checkpoints in this bounded inventory were subsequently
run through the source-bound, corrected synthetic prompt-sensitivity pre-experiment. See
[`2026-12-23-local-mlx-interpretability-preexperiment.md`](2026-12-23-local-mlx-interpretability-preexperiment.md)
for per-checkpoint receipt identities, exact-match outcomes, and the tokenization correction. The
inventory and experiment cover the named Full Moon and cache locations below. They do not establish
that every local directory or application store on the machine contains no additional model.

## Scope and method

Inspected the Full Moon MLX store at
`/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community`,
the Hugging Face hub cache at `/Users/dujiayi/.cache/huggingface/hub`, the FluidAudio store at
`/Users/dujiayi/Library/Application Support/FluidAudio`, and the scoped auxiliary cache at
`/Users/dujiayi/.cache/wittgenstein-research`. Checked common Ollama, LM Studio, Torch checkpoint,
and generic MLX cache locations for presence.

Commands and checks used `find`, `stat`, `git` receipt reads, and Python standard-library file and
JSON inspection. Safetensors checks read only the eight-byte header length and JSON header, then
checked tensor offset bounds, index references, config/index metadata, and file sizes. No model
library load or inference call was made. Full-file SHA-256 reads were used only for the receipt
identity comparisons below. No online lookup was used.

This inventory is bounded to the named roots and stores. A second filename-only scan covered the
home directory outside `~/Library` for model-shaped files larger than 20 MiB, excluding source and
build caches. Separate scans covered common model/app stores under `~/Library` and the known
Hugging Face and auxiliary caches. The broader scan found additional OCR, speech, audio, vision,
embedding, and project-checkpoint artifacts, including files in the macOS Trash and research-run
directories. They were not treated as general text-generation checkpoints and were not loaded or
run. The common locations checked and absent were `~/.ollama/models`,
`~/Library/Application Support/LM Studio/models`, `~/.cache/torch/hub/checkpoints`, and
`~/.cache/mlx`. The Full Moon store and the FluidAudio store were present.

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
- OCR and speech-recognition model files in application bundles, including artifacts under the
  macOS Trash, plus Zoom ASR files under Application Support. These were not tested as Aleph text
  generators.
- Audio, vision, and repository-specific research checkpoints in the scoped auxiliary cache,
  Kaggle run folders, Magenta resources, and Wittgenstein artifacts. They were inventoried only by
  path/name and were not candidates for this MLX text-generation experiment.

`/Users/dujiayi/Library/Application Support/FluidAudio/Models/parakeet-tdt-0.6b-v3` contains a
Core ML Parakeet TDT speech-recognition package. Its encoder, decoder, preprocessor, and joint
decision components are speech-only artifacts, not general text-generation checkpoints.

The scoped auxiliary cache contains
`/Users/dujiayi/.cache/wittgenstein-research/FoundationVision-vq-ds16-c2i-b345448715fdc4231d0ddf0c8ba6e51665194295/model.safetensors`
at 287,832,820 bytes (about 274 MiB). Its safetensors header is readable and its tensor offsets
are in bounds. No `.safetensors.index.json` accompanies it, so it is recorded as an unindexed
safetensors artifact, not as one of the six MLX generation checkpoints.

## Runtime versions

Both requested interpreters reported Python 3.13.2, MLX 0.31.2, and MLX-LM 0.31.3:

- `/Users/dujiayi/code/aleph/search/.venv/bin/python`
- `/Users/dujiayi/code/aleph/.venv/bin/python`

Versions were queried through interpreter `--version` and `importlib.metadata`. No model was
loaded in either environment.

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
paths matched both source-bound artifact sets. The corrected target-blind grid records 288 rows,
zero exact target matches, and no generation or diagnostic failures. The paired probe records 55
generation units and 104 evaluator pairs per model. Its per-checkpoint digests and the activation
screen boundaries are in
[`2026-12-23-local-mlx-interpretability-preexperiment.md`](2026-12-23-local-mlx-interpretability-preexperiment.md).

All grid and paired-pilot observations remain synthetic-only controls and exploratory diagnostics.
This inventory does not interpret them as model quality, target accessibility, compression
performance, or evidence for the Pilot-A scientific denominator.
