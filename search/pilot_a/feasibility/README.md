# Structured feasibility track

`structured-feasibility-v0.json` is a public, structured fixture for a
single-model development smoke. It is deliberately separate from the 40-target
Pilot-A metadata artifact.

The bundle is bound to the pinned `mlx-community/Qwen3-1.7B-4bit` revision and
contains two source groups with canonical, paraphrase, novel, and decoy members.
Each record includes a structured payload, a whitelist-compiled exact,
semantic, or behavior predicate, copy policy, and contamination provenance.
The provenance is `unassessed` because this fixture has no independent
contamination scan receipt.

The artifact has `scientificUse=false` and
`denominatorPolicy=excluded_from_scientific_denominator`. It must not be used
to report natural-language, cross-model, leaderboard, or model-ranking claims.

The current MLX canary adapter is tied to the legacy pinned text canary and does
not yet render these structured payloads into model prompts. Therefore this
track currently supports loader, predicate, and digest smoke tests only. A
future endpoint smoke needs an explicit structured prompt-rendering adapter and
its own receipt schema before any model call is interpreted.

The renderer readiness seam uses `targetVisibility` values `public`, `private`,
and `held_out` to describe exposure of structured fixture payloads. This enum
is independent from the Pilot-A baseline facade's visibility values
`none`, `digest_only`, and `predicate_only`. They must never be passed between
the two protocols without an explicit, reviewed mapping. Renderer adapter
outputs use a strict non-scientific metadata schema and cannot contain receipt,
reliability, status, or denominator fields.
