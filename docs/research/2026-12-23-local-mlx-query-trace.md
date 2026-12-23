# Local MLX query-trace receipt

**Date:** 2026-12-23 Asia/Shanghai  
**Status:** completed synthetic plumbing and mechanism-hypothesis trace  
**Scientific use:** excluded from every Pilot-A denominator

This note records a compact, predeclared query trace from the pinned
`mlx-community/Qwen3-1.7B-4bit` checkpoint. It is an instrumentation artifact for
examining how a small local MLX model scores fixed target strings under generic,
target-blind prompts. It is not a benchmark, reliability estimate, compression
result, optimizer result, or mechanism claim.

## Design and retention

The trace evaluates six fixed generic prompts against eight fixed synthetic strings
(`42`, `17`, `red`, `blue`, `stop`, `continue`, `north`, and `south`). The prompts
contain none of those strings. Each of the 48 rows records the rendered prompt
length, target token IDs and decoded token strings, per-token teacher-forced NLL,
mean target NLL, first-target-token rank, and the top five next-token candidates with
IDs, decoded text, and log-probabilities. Every row is retained. A scoring or
serialization failure would remain as a typed failure row.

First-token rank is competition rank, computed as one plus the number of tokens with
strictly greater log-probability. The fixed-size top-five list sorts by raw
log-probability and breaks exact ties by ascending token ID. A tied token can have
competition rank 5 while being omitted from that five-entry list because another
same-score token wins the deterministic tie-break. Stored log-probabilities are
rounded to six decimals, so displayed equality alone does not establish a raw-score
tie.

The receipt deliberately does not retain hidden activations, attention maps, chain
of thought, or arbitrary model dumps. The portable artifact keeps the fields needed
to replay the query-level diagnostic and to audit its tokenization and digest. Raw
hidden-state retention remains opt-in and would require a separate predeclared
subset and manifest.

## Verified artifact

The tracked receipt is
`search/pilot_a/calibration/local-mlx-query-trace-qwen3-1p7b-20261223.json`.
It contains 48 completed rows and 0 failed rows. Runtime identity is MLX 0.31.2,
MLX-LM 0.31.3, and tokenizer revision
`3b1b1768f8f8cf8351c712464f906e86c2b8269e`. The model weight SHA-256 is
`sha256:0e86d9677e519323849eac1bc272caae88567a481ff188c431f70be543d9995f`, and
the complete snapshot digest is
`sha256:56e652258999ec2bc54f1af527e448a5582fd16163e716d9f23694742bbeab61`.
The self-excluding receipt digest is
`sha256:f0e13cfef1ef1638540beb06a3b0d550d5a29d180b622c851a80f74311edfe3e`.

The strict MLX-free verifier can be run from the repository root with

```sh
python3 -m search.pilot_a.verify_local_mlx_query_trace \
  search/pilot_a/calibration/local-mlx-query-trace-qwen3-1p7b-20261223.json
```

The strict verifier checks the self-excluding digest, synthetic-only flags,
exact prompt-target coverage, model and runtime identity, producer-source digest,
failure-inclusive row summary, finite token-level scores, and top-five structure.
It does not load the model and does not regenerate logits.

## Interpretation boundary

The receipt is a finite diagnostic over one checkpoint, one tokenizer, one prompt
set, and eight synthetic strings. A top-k candidate or a lower target NLL is a
query-level observation. It is not evidence that the model recovered a target,
that a prompt is compressed, or that a particular internal mechanism caused the
observation. Any query, rank, or logit inspection used to propose a later mechanism
hypothesis remains discovery-only unless a fresh split and selection freeze are
specified in advance.
