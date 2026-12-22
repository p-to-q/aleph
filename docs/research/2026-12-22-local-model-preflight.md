# Local Model Inventory and Bounded Preflight

Initial read-only inventory performed 2026-12-22 on an Apple M4 Max with 36 GB unified memory. No model files were changed, no models were downloaded, and no target data was created. A later synthetic plumbing-only generation rerun is documented below.

## Inventory

| Entry | Local path / revision | Format and size | State |
|---|---|---|---|
| `mlx-community/Qwen3-1.7B-4bit` | `/Users/dujiayi/.cache/huggingface/hub/models--mlx-community--Qwen3-1.7B-4bit/snapshots/3b1b1768f8f8cf8351c712464f906e86c2b8269e` | MLX `model.safetensors`, 968,080,210 bytes; tokenizer/config present | Snapshot links resolve; loaded successfully with MLX-LM. Cache ref file was absent, so the snapshot hash is known but the current named branch ref was not verified. |
| `duj626/ants-ts-periodic` | `/Users/dujiayi/.cache/huggingface/hub/models--duj626--ants-ts-periodic/snapshots/8ba9a77922f80bead1357bf187124892db502967` | registry/inference artifacts; no model weights, config, GGUF, or safetensors checkpoint | Not a loadable language-model checkpoint in this cache. |

The bounded scan found no GGUF or `.mlx` package files. The Qwen snapshot is the sole cached language-model checkpoint found.

## Runtime paths

- Active shell default: `/opt/homebrew/bin/python3` 3.14.7. MLX, MLX-LM, Transformers, PyTorch, llama-cpp, and Hugging Face Hub modules are absent there.
- Existing adjacent environment: `/Users/dujiayi/code/aleph/.venv/bin/python` 3.13.2. It has `mlx` 0.31.2, `mlx-lm` 0.31.3, `transformers` 5.8.1, `huggingface-hub` 1.15.0, `torch` 2.12.0, `sentence-transformers` 5.4.1, `fastapi` 0.136.1, `uvicorn` 0.40.0, and `numpy` 1.26.4. This checkout has no `search/.venv`.
- MLX local load: passed for the cached Qwen snapshot using `mlx_lm.load` and the exact local snapshot path.
- Transformers local-only load: blocked with `ValueError` because the MLX-converted config's quantization config has no Transformers `quant_method` attribute. This is a format/config compatibility failure, not a model-quality observation.
- llama.cpp: no `llama-cli`, `llama-server`, or `llama` executable found, no `llama_cpp` Python module, and no cached GGUF checkpoint.
- Repository pins `mlx-lm==0.31.3`, with `search/preflight.py` identifying Qwen3 1.7B, 4B, and 8B MLX candidates. Only 1.7B is present locally. The larger candidates were not fetched or tested.

## Bounded multi-model preflight matrix

The initial proposed matrix used only locally present checkpoints, one warm load and at most one short deterministic generation per model, a 64-token maximum, a 60-second per-model wall-clock cap, and one model resident at a time. The Qwen 1.7B smoke was subsequently run twice with a 128-token cap as recorded below. This matrix is an inventory of the remaining adapter paths, not a scientific evaluation plan.

| Slot | Checkpoint | Runtime | Current status | Bounded next check |
|---|---|---|---|---|
| A | Qwen3-1.7B-4bit, cached revision above | MLX-LM | Two 128-token-cap plumbing runs passed below | Completed twice; details and receipts follow |
| B | Qwen3-4B-4bit | MLX-LM | Not cached | Skip unless independently provisioned before the run; preflight must not download |
| C | Qwen3-8B-MLX-4bit | MLX-LM | Not cached | Skip unless independently provisioned before the run; preflight must not download |
| D | Existing GGUF checkpoint, if later found | llama.cpp | No binary, binding, or checkpoint found | Recheck only after runtime and GGUF are provisioned |
| E | Existing Transformers-native checkpoint, if later found | Transformers | No such checkpoint found in the bounded cache scan | Recheck with local-only loading after locating a native checkpoint |

## Blockers and scope

The isolated checkout has no `search/.venv`; the local preflight and both MLX runs used the pinned dependencies in the adjacent checkout's environment. Cache presence alone does not establish loadability. This section describes the initial inventory; the separately bounded plumbing reruns are documented below and are not scientific evidence.

## Receipt identity and follow-up replay scope

The canary exports distinguish two hash inputs. A raw file SHA-256 hashes every byte of `exports/aleph-run.json`, including formatting and the embedded `artifactRef`. The declared `artifactRef.projectionDigest` hashes canonical `aleph-canonical/0.2.0` bytes after parsing the JSON and excluding the entire top-level `artifactRef`; this avoids a circular self-reference. Both were independently recomputed from the on-disk bytes with Python `hashlib.sha256` and the repository canonicalizer.

| Existing export | Raw bytes | Raw file SHA-256 | Canonical bytes after excluding `artifactRef` | Recomputed self-excluding digest | Declared digest | Match |
|---|---:|---|---:|---|---|---|
| `search/engine/receipts/aleph-mlx-canary-001/exports/aleph-run.json` | 2,062 | `sha256:03f8448ac930aa5e9878552fdd9bf469dca741a7d1ec859c3551d985e1940a29` | 1,789 | `sha256:c82da1ca9c2c6c1a2497c7daa315db6104c26a53cff34411f6fefc00a9f15893` | `sha256:c82da1ca9c2c6c1a2497c7daa315db6104c26a53cff34411f6fefc00a9f15893` | yes |
| `search/engine/receipts/aleph-mlx-canary-20261127/exports/aleph-run.json` | 2,072 | `sha256:be5881117d32e2835b12342ede1f10e920d459ffbe4b713ecd50feb57f3559bf` | 1,794 | `sha256:5f7ec12dbb7dc638a955fbc0e102bdaab1b3c5f4930c13dda2dcd124e9400983` | `sha256:5f7ec12dbb7dc638a955fbc0e102bdaab1b3c5f4930c13dda2dcd124e9400983` | yes |

The pinned runtime and local snapshot remain available: `mlx-community/Qwen3-1.7B-4bit`, revision `3b1b1768f8f8cf8351c712464f906e86c2b8269e`, MLX `0.31.2`, and MLX-LM `0.31.3`. The snapshot is also the tokenizer revision. Raw tokenizer file hashes are `tokenizer.json` = `sha256:aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4` and `tokenizer_config.json` = `sha256:253153d0738ceb4c668d2eff957714dd2bea0b56de772a9fdccd96cbf517e6a0`.

The original 2026-11-27 canary used the same arithmetic target (`42`) with `maxNewTokens=64`. Its retained run records 12 samples, 1,684 input tokens and 232 output tokens across six evaluations. The independent verifier replays those six evaluations with `measurementReplay=retained_tokens_and_usage`; two verifier invocations produced byte-identical summaries (SHA-256 `41e371cea90892dfca297ab7960e3bafa809b4c047854e64ed2f42fc46c505a5`). The separate older `aleph-mlx-canary-001` receipt verifies structurally and reports `evaluationsReplayed=0` with `measurementReplay=unavailable_legacy_structural_only`. These historical receipts are distinct from the bounded 128-token reruns below.

## Synthetic plumbing rerun at 128 tokens

The existing checked-in fixture `search/engine/fixtures/canary.py` was run twice with the pinned runtime, using fresh bundles under `search/engine/receipts/aleph-mlx-plumbing-128-a` and `...-128-b`. The original fixture values were preserved: target `42`, label `aleph-mlx-canary smoke target: the number forty-two`, target digest, candidates, operator plan, and two samples per evaluation. No cohort or new target was created. The fixture source has no `scientificUse` field, so each run's model manifest was augmented in-memory at invocation with `scientificUse: false`; no fixture or application source was edited.

| Identity or outcome | Both reruns |
|---|---|
| Model and revision | `mlx-community/Qwen3-1.7B-4bit`, `3b1b1768f8f8cf8351c712464f906e86c2b8269e` |
| Runtime | Python 3.13.2, MLX 0.31.2, MLX-LM 0.31.3, macOS 26.5 arm64 |
| Tokenizer revision / view | Same snapshot revision above; `aleph-mlx-canary/qwen3-tokenizer/0.1.0` |
| Tokenizer file digest | `tokenizer.json` raw SHA-256 `sha256:aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4` |
| Scientific-use declaration | `scientificUse: false` in each run's model manifest |
| Requested cap | `maxNewTokens=128` per generation, two samples per evaluation |
| Used output tokens | Per run, 12 samples used `[11, 11, 3, 3, 3, 3, 33, 33, 33, 33, 33, 33]` tokens, 232 total; maximum observed was 33 of 128 |
| Stop reason | `stop` on all 12 samples in both runs |
| Replay | Six evaluation receipts replayed per bundle, both verifications passed; output text, token counts, and stop reasons matched exactly across runs |

The deterministic sample tuple signature for each rerun was `sha256:6c45858ae478532163652312c8751f19b70d37d49031d77dafe53f717758a782`. Bundle identifiers differ, so canonical projection digests differ as expected.

| New export | Raw file bytes | Raw file SHA-256 over every on-disk byte | Canonical byte count after parsing and excluding the entire top-level `artifactRef` | Recomputed canonical self-excluding SHA-256 | Declared `artifactRef.projectionDigest` | Match |
|---|---:|---|---:|---|---|---|
| `aleph-mlx-plumbing-128-a/exports/aleph-run.json` | 2,071 | `sha256:3be8de39a959f3234e21a1e59a23a22c766510d2b0303a4bb10c18b54fe36c16` | 1,794 | `sha256:8e7f3144f9e4b989c18179a00c278150eb7b172eccc85afc228c30ef2e4c2ae2` | `sha256:8e7f3144f9e4b989c18179a00c278150eb7b172eccc85afc228c30ef2e4c2ae2` | yes |
| `aleph-mlx-plumbing-128-b/exports/aleph-run.json` | 2,071 | `sha256:c995a61e5e6fa29f91dfe99f2148f434542796b84e8a67fe194bdd0f7d055e33` | 1,794 | `sha256:11fe352b704ab4c1f1612745b040ba80328c2aadd9dec838deaf95c6c71f7204` | `sha256:11fe352b704ab4c1f1612745b040ba80328c2aadd9dec838deaf95c6c71f7204` | yes |

The raw-file digest includes JSON formatting and `artifactRef`. The canonical projection digest uses `aleph-canonical/0.2.0` bytes for the parsed projection after excluding `artifactRef`, which removes the self-reference. Both values above were recomputed from each saved export's bytes. This was a synthetic plumbing smoke only; its metric fields are not scientific evidence, and no scientific performance claim is made.

## Llama-3.2-1B target-blind refresh

The later local refresh is archived separately at
`search/pilot_a/calibration/local-mlx-target-blind-grid-refresh-20261223/receipts/`.
It preserves the prior 48-row Llama receipt and adds a new receipt plus its supplied aggregate
grid. Both old and new receipts pass their canonical receipt-digest checks, contain 48 completed
rows, have zero exact output/target matches, and pass the target-blind prompt-string audit with
zero target strings present in candidate prompts. These are counts for the fixed negative-control
grid. “48 non-matches” describes exact-string outcomes and does not mean 48 failed model calls.

The model-weight SHA-256 and byte count are identical between the two runs, but
`runtime.snapshotFilesDigest` changed from
`sha256:e106dc3b08ac5269b8844e284d22e1f98a3fb068b0b6b49153232c7d69f2919c` to
`sha256:ae060c8253213c541157e53ad3d0d14481042fde41f405bc525b541a3aa7bfb7`. The receipts leave
the model and tokenizer revisions unpinned. Thus the full snapshot identity is not held constant.
Eight aligned generated outputs changed; all 48 rows changed on target-NLL and first-token rank
diagnostics, top-five values, and wall time. The available artifact does not explain the snapshot
digest mismatch or the output/diagnostic changes. No causal interpretation is assigned.

The raw old/new receipt SHA-256 values are
`sha256:a014b781442e677c3ac2afe94da0f67caa76b79a1e7cde649a55d0cc0536b223` and
`sha256:2456815ad87a0ba51d6eea3bfbee82cfdf402db9e95a1954208a7f58f2c5cee9`. Their canonical
receipt digests are
`sha256:132059f5bc47687e0ba372a124fe64a3f86503500910a9e81b31250be1e52688` and
`sha256:f7efd2710d8870450346875a0df0039a0c7cc5211d75295d18a81092a6965bd2`. The immutable source
aggregate is retained as `grid-source.json`; `grid.json` changes only the temporary output pointer
to a repository-relative path and recomputes the aggregate digest. The row-level comparison is
stored in `old-new-comparison.json`.

This is additional local plumbing/control evidence, not an experiment on prompt compression,
target-visible behavior, reliability, or model quality. It remains excluded from the scientific
denominator.
