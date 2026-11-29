# Reconcile C2/D1 platform state and retire accepted branches

## Scope

Follow the owner's authorized maintainer closeout. Product `1.0.5`, benchmark
CLI `0.2.0.dev1`, protocol/scorer `0.2.0`, C2 package `0.1.0` and historical HF
`0.1.0` are independent version domains. Correct stale current-version prose;
do not retag old binaries or pretend every source maintenance change was in a
released binary. Mirror exact accepted benchmark C2/D1 receipts and current
read-only platform observations. No product runtime changes or new model runs.

## Branch disposition

Preserve the dirty primary checkout, every local branch/worktree, `main`, both
`benchmark/source-*` authority branches and unaccepted feature branches.
Candidates for remote cleanup are only exact heads proven ancestor-of-main or
patch-equivalent to accepted main; an obsolete Next.js 16.2.7 bump may also be
archived because accepted main already pins 16.4.6. Unresolved research/scoring
fix branches require separate review and tests, not indiscriminate merges.

Before any remote deletion: refresh heads, record exact SHA and disposition,
create a restorable Git bundle, publish it on the existing product release,
independently download and verify bytes, and confirm main is unchanged. Delete
only the recorded head with an exact-SHA force-with-lease guard. Independently
read remaining remote heads and retain a public JSON receipt. Unknown mutation
outcomes must be reconciled before any retry. No local branch/worktree deletion.

## Acceptance

Small PR, `npm run lint`, source-specific raw receipt, verified exact PR head and
merge-tree readback. Keep upstream #77 and standalone #1/#12/#40/#47 open until
their own gates pass. C2/D1 are offline acceptance, not qualified Kaggle scores,
HF H2, protocol authority cutover or hosted Actions success. Public platform
readback must retain exact task versions and null results without counting old
six-call diagnostics as scores.
