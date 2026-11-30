# Recoverable closeout of accepted or superseded product branches

## Reviewed targets

- `codex/maintenance-c2-d1-checkpoint`: accepted through PR #170 and contained
  in main. Preserve its exact original tip before deleting the remote head.
- `codex/terminal-kaggle-checkpoint-20261130`: accepted through PR #171; the
  merged tree equals the tested head. Preserve the original tip as well.
- `fix/compare-recorded-whole-prompt-tokens`: its three-file fix was restored
  through merged PR #155. Current source adds the stricter malformed-count
  guard; current tests include every original raw-summary regression and a
  malformed-count regression. This is deliberate supersession, not Git-ancestor
  containment or an assertion of equal patch IDs. Preserve the original tip.

## Acceptance and mutation boundary

Create a full Git bundle containing exactly those remote-tracking refs, verify
it and restore every tip in an independent bare repository. Publish a fresh,
non-replacing recovery asset on the existing product 1.0.5 release; download it
and compare SHA-256/bytes. Only then delete the three remote heads with exact
SHA leases in one atomic push, provided main and both accepted PRs still match
the inspected identities. Retain local branches/worktrees and the dirty primary
checkout. Record refs, reasons, archive identity, restore/readback and deletion.

The 4 current RawSummaryTests pass; repeat neither model execution nor archived
research. Keep main, both benchmark/source authority branches, and the unique
Unicode-proof / MLX research branches. Their content is not automatically safe
to merge merely because no PR is open. This cleanup does not move product tags,
change the app/scorer, close scientific acceptance gates, or authorize model use.
