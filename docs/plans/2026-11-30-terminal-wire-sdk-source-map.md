# Sync the terminal-wire SDK gate into Aleph

Tracking: [#55 — canonical Aleph Bench release surface](https://github.com/p-to-q/aleph/issues/55).

## Scope

Refresh Aleph's machine-readable benchmark source map after standalone
Aleph-Benchmark PR #68. Keep the Kaggle terminal-failure checkpoint and the new
offline SDK diagnosis distinct. Record the exact merged source identity, local
acceptance scope, release/version axes, and remaining publication/authority
gates. This is documentation and evidence synchronization only.

## Source evidence to verify

- Benchmark PR #68 is merged to `main`; the merged tree equals the reviewed
  PR head tree.
- The terminal-wire SDK receipt and its acceptance record are present in that
  merged tree with verified hashes.
- The receipt uses only synthetic MockTransport cases and OS-level networking
  denial. It preserves empty, explicit-null, and missing termination values;
  the qualification gate rejects each incomplete value.
- The exact final response retained from the consumed private r2 run remains
  unqualified. Offline parsing can locate the missing termination field at the
  observed response boundary, but cannot attribute it to the provider versus
  proxy translation or justify relaxing the gate.
- The Kaggle task/run status is read-only evidence. It must not trigger a retry,
  a new task, another model call, publication, or attachment.

## Acceptance

- Add a hash-bound receipt in Aleph that points to the exact Benchmark main,
  PR head, tested source, acceptance record, and terminal-wire receipt.
- Add an additive `latestSourceCheckpoint` to `release-status.json`; preserve the
  prior Kaggle terminal checkpoint and all earlier release evidence.
- Keep product 1.0.5, CLI 0.2.0.dev1, protocol/scorer 0.2.0, portable runtime
  0.1.0, and historical HF mock 0.1.0 as separate, unchanged version axes.
- Explicitly keep hosted CI, model score, HF H2, and protocol-authority cutover
  unconfirmed/open.
- Validate JSON, version mapping, `npm run lint`, and `git diff --check`.

## Out of scope

No benchmark code change, Kaggle write, task/run dispatch, HF mutation, release
or tag movement, score promotion, or issue closure. The one-shot r2 authorization
is consumed; a future evaluation requires separate coordination and a new
preregistered authorization after the termination boundary is addressed.

## Results — 2026-11-30

PR #68 is merged to Benchmark main `f20964aa7d845db3fa966c0b1ea1df7e44d32724`; its tree equals accepted head `b1e9277ac68bb8e1a2dd8a9ba8b273d555c18c90` (tree `8a5f78c181f3007db554ec3459645a998081e58c`). The exact offline receipt, SDK replay hashes, and prior private Kaggle terminal state are now referenced in `docs/maintenance/evidence/benchmark-terminal-wire-sdk-20261130.json` and `release-status.json`. Versions, scorer authority, HF publication, and public score state did not change. The r2 task remains consumed; this sync made no Kaggle/HF writes and no model calls.
