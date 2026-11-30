# Reconcile the terminal Kaggle evaluation checkpoint

## Scope

Synchronize the Aleph product release map and operator handoff with independently
accepted Aleph-Benchmark main `e0dae63c9ddeb21d103776ffb3c6b361b748fe50`
(PR #67). Retain product 1.0.5, CLI 0.2.0.dev1, protocol/package 0.2.0,
portable-runtime package 0.1.0 and historical HF mock 0.1.0 as separate axes.
The main product checkout has unrelated local changes and must remain intact.

## Acceptance

- Verify and retain exact source-specific r2 terminal-failure and final-head
  canonical acceptance receipts, with their hashes and immutable source links.
- Record the fresh read-only Task/run/quota, HF revision and production-health
  observations. A private failed Task or a healthy app is not a model score.
- Supersede the old C2/D1 next-step narrative with completed D4/hosted gates and
  the consumed r1/r2 evaluations, preserving all historical receipts.
- Keep authority/HF/qualified-public-score gates open and allow no further model
  call, Task creation, retry, publication or benchmark attachment in this slice.
- Run `npm run lint`, JSON/hash/source-copy checks and `git diff --check`, then
  submit one scoped PR. Read back its exact merge tree and retain CI limitations.

## Follow-up

Review remaining remote branches individually against current code and tests;
merge only necessary validated fixes, preserve research and authority branches,
and never delete an unmerged branch merely to reduce the count.
