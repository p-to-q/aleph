# November 29 — C2/D1 and branch checkpoint

Historical checkpoint: its #77-pending/next-step statements are superseded by the
[November 30 source and terminal-evaluation checkpoint](2026-11-30-terminal-kaggle-checkpoint.md).
The receipts and claims below retain their original source and date.


Product remains **1.0.5**. Benchmark CLI **0.2.0.dev1**, frozen protocol/scorer
**0.2.0**, portable runtime package **0.1.0**, and the historical HF **0.1.0**
mock dataset are separate identities. Maintenance receipts describe their exact
sources; they do not move release tags or re-label earlier binaries.

## Accepted source

- Benchmark [PR #52](https://github.com/p-to-q/aleph-benchmark/pull/52) merged
  C2 at `589c898bdb6484df6745b7a649056d189e72a041`: explicit cp311/cp312
  Linux x86_64 packages with exact offline wheel/provider checks. Canonical
  acceptance: 543 tests, four expected skips. Benchmark #42 and upstream #78
  were closed against that gate. [Source-specific C2 receipt](evidence/benchmark-portable-runtime-c2.json).
- Benchmark [PR #53](https://github.com/p-to-q/aleph-benchmark/pull/53) merged
  D1 at `f052f36f11048adcecef965e498075aa22d65eef`. The merge tree equals
  accepted head `e10bba21a81c9934634acc7894ca0e93bce5df17`. Canonical and
  independent final-head acceptance: 563 tests, four expected skips.
  Three actual Linux amd64 lanes each covered 1,114,112 code points in 272
  ordered shards and nine operation streams, with zero mismatched
  shard-operations. Two typed ambient rejections and eight mutation controls
  passed. Execution used amd64 emulation on macOS arm64, not hosted CI.
  [Source-specific D1 receipt](evidence/benchmark-portable-equivalence-d1.json).
- The [public D1 packet](https://github.com/p-to-q/aleph-benchmark/releases/download/v0.2.0.dev1/aleph-bench-portable-d1-96446c8-20261129.tar.gz)
  was independently downloaded and its verifier passed. SHA256:
  `17ee03c63f356da7017b2c6f9dc2765399f9b53540e3b4c50ff259f0b16bf58b`.

Full upstream #77 is still open. D1 covers single-code-point primitives only;
complete normalization/casefold corpora, adversarial strings, scorer metrics,
error/resource semantics, all S2 ladders and aggregation/serialization remain.
Every candidate stays `unproven`, with null score and zero model calls. Neither
C2 nor D1 completes standalone #1/#12, launch #40/#47 or HF H2.

## Recoverable branch cleanup

Eight accepted, patch-equivalent or superseded product remote heads were
archived before exact-SHA guarded deletion. The [public bundle](https://github.com/p-to-q/aleph/releases/download/v1.0.5/aleph-product-branch-archive-c2d1-20261129.bundle)
was restored and independently downloaded byte-for-byte before deletion;
SHA256 `16eff2e94c8c93dc79253fe1985d11337046e7061ae0d7f794f19cbef49f5f79`.
[Full disposition receipt](evidence/product-branch-cleanup-c2d1-20261129.json).
Main stayed `3fd9ba3d8e8500d04f034b7715bbbc8e680a581c` during cleanup.

Main, both `benchmark/source-*` branches and three unaccepted feature/research
branches were retained. Every local branch/worktree and the dirty primary
checkout were preserved. In particular, the recorded-token comparison fix,
MLX canary work and old Unicode-proof research were not indiscriminately merged.
The benchmark's earlier 13-branch cleanup is separately archived in its own
release; an obsolete governance draft was archived rather than merged.

## Platform checkpoint and next gate

At **2026-11-29 04:41:28 UTC / 12:41:28 Asia/Shanghai**, read-only HF returned
public/enabled dataset commit `5e98afb77c9a21260fa3f6d82c9633450f117f21`.
Kaggle's owner task/run and quota inventory still returned historical diagnostic
run 7827813 as completed with **null result**. No new task, run, model call or
HF mutation occurred. Quota usage is an allowance debit, not billing evidence.
This refresh did not inspect the public Benchmark attachment; the earlier
version-4 attachment versus version-16 latest public task remains a dated
observation, not a new attachment claim.

[Machine-readable checkpoint](evidence/c2d1-platform-checkpoint-20261129.json).
Continue full #77 proof first, then independently qualify the exact candidate,
model evidence, task version, archive/replay and budget before a formal Kaggle
publication/evaluation. Consumed six-call canaries are not reusable scores.
