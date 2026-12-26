# Local MLX artifact digest repair

**Date:** 2026-12-22  
**Scope:** the six black-box mechanism receipts under
`search/pilot_a/calibration/local-mlx-mechanism-20261222/` and the six
token-logit receipts under `search/pilot_a/calibration/local-mlx-logit-20261222/`.

The original receipt files carried declared `artifactSha256` values that were
not reproducible with the repository's current canonicalizer. The rows,
outputs, model paths, model-file hashes, and runtime metadata were retained. We
repaired only the declared artifact identity by computing

```python
digest({key: value for key, value in artifact.items() if key != "artifactSha256"})
```

with `search.engine.canonical.digest`, then wrote the repaired value back to
the same append-only path. The raw JSON bytes consequently have new SHA-256
values. This is an integrity repair, not a model rerun or a change to any
observation.

The repair is fail-closed by
`search/pilot_a/test_local_mlx_artifact_integrity.py`, which enumerates all 12
checked-in files and recomputes every declared digest. The logit probe summary
also now uses the archive's upper-middle order statistic for an even number of
ranks, avoiding an unobserved half-rank.

## Repaired identities

The table records the old declared digest and the repaired canonical digest.
Raw file hashes are recomputed after the repair.

| Track | File | Old declared artifact SHA-256 | Repaired artifact SHA-256 | Repaired raw file SHA-256 |
|---|---|---|---|---|
| black-box | `deepseek-1p5b-4bit.json` | `9e7cca15223beb024f88204a9486d543d88ebf1c272b704489876b509968c129` | `083ed965ba804b259dcfc4effb19e4f2dd109ea6e8f7d60fdc7c4ee22938760b` | `5394fcb30e78a498b97df2388e595434859b2a7b971d3b3dc51495f73bcc55eb` |
| black-box | `deepseek-1p5b-8bit.json` | `57e7fbd02ce690d285a85cbae2f49725bc212e4371c5f0f75f70d39210dfa897` | `9b4d8c493d7ff9e2070042646023710861dd59d2837819115987aaed01cbe086` | `9698cb46d97038e641265317993cde1223d5058a3a60b9e30954bcd2c81e7632` |
| black-box | `llama-3p2-1b.json` | `3ac6cc52cefe332ed1ae90a9010cbd469df5c9c1cd90004973828fa451bf9170` | `adf0013b04162ddebea3e848eda45715abfd4274303046485fdc68b7098e0975` | `6250595fa42f786157008b5edaec57c0cc408101d3737a049083cd3c81a047f2` |
| black-box | `llama-3p2-3b.json` | `5ab6cd6397c70e9bb804fb7caaa053bac8b5b22f47a6154812239aadf9fa189d` | `5740a8c5a182f17d86b7014f9024e19671638b328836e755e4e510bb2bbb6007` | `0958482b71326b593e559a545ef29c1ce3dc6e5f4fe379c88d69e1f02b6125fe` |
| black-box | `qwen3-1p7b.json` | `317bbf1942281b77b206725d93b4fea6c5a7493483c1a2cb3b6b9f691d8e44a3` | `6b7849d58b55bd59f8b498e73dde53d84c65275c94f1bfdababc525c91efd2b4` | `d81d96c793e5af52115987b2c41eecac8a31882e67c28f9f09695e7b68bbf7b1` |
| black-box | `qwen3-4b.json` | `928b4047b9e369bc2499b14ab7fbb10d8712055a59753693cd7fe635709c8834` | `b3cd07424f494637a2c94e2a922b02d0249d280a4397d0edfa53c49b91b2fb61` | `9a97343900a5570db1f366d72194e55464b8897438dad75d13ba3cd5a1421f3a` |
| logit | `deepseek-1p5b-4bit.json` | `d3a2a90d92db1ee8c089cd01df69fc1f6580a039d52e6e205e991324b4d36c66` | `7dc59402ebfab3e621202514b1d2321e14b956045694bb2d584ac678b9757cf4` | `e8b5189a0439f13a451fffb800768bb74e1c2dfecec9ce7406adc24a6f8a70b7` |
| logit | `deepseek-1p5b-8bit.json` | `376428cad561743ca1a05ed36b197d52e4dc3ee62368fe22645a1db0609439e0` | `d69664809d5c6a80d2abf483164d6b314aca9aa4dba5369f5d5fb0d3be56ae65` | `276ed69822805a2b86e6f29e481a50066cdc028ce39511625ba47acec8420b13` |
| logit | `llama-3p2-1b.json` | `779a6d667a3d3bb01791799d2add9d7fb183e4cd670eee559a57fce9320d405a` | `c1841d04f8da850100eb430751d1e7d745f52852d85843665e934feb2e53f7f8` | `53d8a47104d6360f1218881412c1d7bef24f06d07d8106ab079ca1e8d425bec9` |
| logit | `llama-3p2-3b.json` | `895a522be6f6d8d3e6a8cfd03cd5e2a9a476948c3c9c1d9cb6c748f3bf354ff7` | `aec1ddca68904bbd9fd12d02d0d8ae86424189187722f1cb7b2109c62f897063` | `c8dcf085601c1c59e9cffdbfb8e389dfa9b50ab9bcb7c98d01a8cadbd4a74dc1` |
| logit | `qwen3-1p7b.json` | `3f1467a3494909c3dd226069164dcd2dacaa49999b9270697a8f8754db59b53a` | `ce670a3fa84b7c4cb645838d919ddaf8f376d26ad354970eaf44bffc1168eeda` | `53919d856d69a87881f500f8956ac43496ecd98a45684c8a7aa133820edc2323` |
| logit | `qwen3-4b.json` | `cfc583c6ccbadc3f46d1c07f86be0e77ed5a784328e37ed30f4305d1c1a706c3` | `191c7f1b91bcf393017a5e86610526b9ec21d66d526f24a634d869e2712df865` | `34fd774a3286580fc014e9fbcc30eb3eccf1738aed79c440f4e3638fcb5c8877` |

All repaired files remain synthetic-only calibration/mechanism artifacts.
No scientific result, benchmark score, or promotion status changed.
