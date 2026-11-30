# November 30 — recoverable branch closeout

This is a maintenance checkpoint for product **1.0.5**. CLI **0.2.0.dev1**,
protocol/scorer **0.2.0**, portable package **0.1.0**, and historical HF mock
**0.1.0** keep their existing identities. See the [terminal evaluation and
accepted-source checkpoint](2026-11-30-terminal-kaggle-checkpoint.md) for the
Benchmark PR #67 / product PR #171 source mapping and offline acceptance.

## Remote branches retired with a public recovery path

The [machine receipt](evidence/recoverable-branch-closeout-20261130.json) records
an atomic, exact-SHA-leased deletion of these three remote heads:

| Branch | Original tip | Disposition |
| --- | --- | --- |
| `codex/maintenance-c2-d1-checkpoint` | `b20a3be7f7729587b2029ed79da182470600f0fd` | Merged through PR #170 and contained in main. |
| `codex/terminal-kaggle-checkpoint-20261130` | `4fa3ef07fe48ef04874c7bbb34dc1d55fef5075d` | Merged through PR #171; merge tree equals accepted head. |
| `fix/compare-recorded-whole-prompt-tokens` | `c0002510180b16b9eb7733ee337f9f3114cce29d` | Superseded by PR #155; main retains all original raw-summary regressions and adds malformed-count validation. This is not ancestor or patch-ID equivalence. |

Before deletion, a full-history three-ref Git bundle was verified, restored in
an independent bare repository, and uploaded as a new asset on the existing
[v1.0.5 release](https://github.com/p-to-q/aleph/releases/tag/v1.0.5). The asset
was downloaded, byte-compared, restored again, and separately downloaded without
authentication. Its name is `aleph-maintainer-branch-archive-20261130.bundle`,
size **3,968,107 bytes**, SHA-256
`c6f05e46199b4afd4457bb24ff3b6d087969538d14b34274c9066ca962315e8b`.
The immutable release tag was not moved.

To recover the original tips into a new directory, download that release asset,
check its SHA-256, and run:

```sh
git init --bare recovered.git
git -C recovered.git bundle verify /absolute/path/aleph-maintainer-branch-archive-20261130.bundle
git -C recovered.git fetch /absolute/path/aleph-maintainer-branch-archive-20261130.bundle 'refs/remotes/origin/*:refs/heads/recovered/*'
```

Remote main remained `549d469e6e429b327ab9d388cddefdb085236981` during deletion.
The two `benchmark/source-*` authority refs and the unique Unicode-proof / MLX
research branches remain. Those research branches need content-specific review;
absence of an open PR does not establish that their content is merged or safe
to discard. Local branches, worktrees and the dirty primary checkout were kept.

## Latest formal-run reconciliation

A [read-only API checkpoint](evidence/r2-readonly-checkpoint-20261130.json) at
**2026-11-30 00:38:00 UTC / 08:38:00 Asia/Shanghai** confirmed the same private
Task v1 and sole run **7849529**, terminal **ERRORED**, with no result. The
backing Notebook remains unpublished. Daily allowance usage was
**USD 0.2008170000000007** and monthly usage **USD 0.2183134999999936**, unchanged
from the previous reconciliation. These are account-window observations, not
this run's cost or an invoice. The prior terminal receipt reconciles this run's
observed debit to **USD 0.1951995**.

The retry-barrier SHA-256 stayed
`fa3063dc7bf2dcb88685a7986b6bbb84b837eee31968c943a76dcc5af8eb77ec`.
No new Task, explicit run or model call was issued. The 129 captured response
slots, of which 128 were wire-qualified, remain partial failure evidence. No
qualified numeric score, public Task attachment or successful evaluation is
claimed.

## Validation

`npm run lint` and offline `npm test` pass on Node **22.23.3**. The Python suites
report **138 search tests**, **530 engine tests with one skipped**, and
**17 MiniPrompt tests all skipped**. Canonical parity passes **126 pinned
assertions / 2,448 differential cases**. The live MLX canary is explicitly off.
These software checks do not consume model quota or qualify a model result.
The documented bundle recovery command was also executed in a fresh bare
repository and restored all three original tips exactly.

## Remaining acceptance and next safe step

Standalone #1/#12/#40/#47 and the upstream research/release parents remain open
against their unmet acceptance. There were no open PRs in either repository at
the pre-cleanup inventory; this checkpoint goes through its own scoped PR.
GitHub main publication, hosted Actions acceptance, HF H2 publication and
qualified Kaggle results are distinct gates. Existing local acceptance is not
relabeled CI-green, and historical public Task v4 rows are not v0.2 scores.

The next execution step is **coordination and a separately reviewed
preregistration**, not another Task. Any future proposal must bind new source,
Task and model identities, investigate the raw empty `finish_reason` using the
retained archive first, declare response/termination policy and logical slots,
set a fresh free-only total and per-call cap, reserve both daily and monthly
headroom, and obtain explicit one-shot authorization. A quota refill is not
permission; no new budget is approved here. Keep the existing consumed journal
unchanged and retain failed r1/r2 archives separately.

For Hugging Face, prepare and validate the reviewed H2 exact-source publication
only after authenticated write authority and #1/#12 cutover gates are satisfied.
Do not replace the historical mock or alter its immutable tag to imply a v0.2
release. The [execution runbook](execution-runbook.md) remains the small-to-large
path; scaling follows qualified reproduction and measured resource evidence.
