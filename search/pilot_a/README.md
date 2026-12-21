# Pilot A declaration contract

`search.pilot_a.manifest` freezes the cross-method study identity before a
run. It intentionally separates three things that are easy to blur.

- `TargetSpec` records split, source stratum, and a contamination-screen receipt
  without embedding target text in the public declaration.
- `MethodSpec` records access tier, baseline role, code/config identity, and a
  multidimensional `BudgetVector`. Budget fields remain separate and are never
  collapsed into one scalar.
- `PilotManifest.digest` binds the declaration with the repository's canonical
  NFC/JCS-compatible SHA-256 form.

The parser is fail-closed. Unknown fields, missing fields, duplicate IDs,
invalid digests, invalid split/role values, and a missing development,
confirmation, or held-out split are rejected before any search begins.

This is a declaration contract only. It does not certify a result, compare
methods, or imply that the target text is uncontaminated. Those claims require
the archive, confirmation, human-panel, and analysis contracts.

## Paired outcome states

`search.pilot_a.paired` records the outcome of each method/target/seed row with
the versioned state vocabulary `aleph-pilot-a-outcome/0.1.0`. The terminal
states are `completed`, `failed`, `blocked`, `timed_out`, `invalid_output`,
`unscorable`, and `cancelled`. Every state other than `completed` carries a
non-empty `failureCode`; a completed row carries a `receiptDigest` and cannot
carry a failure code. The older `indeterminate` value remains readable for
existing 0.1 archives as an analysis/confirmation state and is not reclassified
as a runtime failure.

Replay output is versioned as `aleph-pilot-a-paired-replay/0.2.0`. The existing
`byStatus` and `byMethod` four-state projection is preserved for old consumers.
The additive `byOutcomeState` and `byMethodOutcomeState` maps expose every
state explicitly, so new outcomes are neither dropped nor silently counted as
`failed`. These fields only report row counts. They define no score mapping,
reweighting, or change to the scientific denominator.

## Reference evaluator contract

`reference_evaluator.py` provides an offline golden-vector evaluator with
schema `aleph-pilot-a-reference-evaluator/0.1.0`. Exact mode compares canonical
output digests. Semantic mode requires both an opaque `predicateRef` and a
callable predicate injected by the caller. The callable is never serialized or
looked up implicitly.

Results retain canonical output envelopes and are digest-bound under
`aleph-pilot-a-reference-result/0.1.0`. Empty, malformed, duplicate, tied, and
unscorable outputs are explicit fail-closed states. `replay_evaluation` and
`replay_evaluations` recompute results from retained outputs without model calls
or target payloads. This contract reports evaluator state only. It defines no
scientific score or denominator.

## Submission contract

`submission.py` declares an offline submission under
`aleph-pilot-a-submission/0.1.0`. It binds the manifest digest, method identity,
access tier, budget vector, and reference-evaluator digest. Every declared
target appears exactly once. Completed entries retain a canonical evaluator
output and its `outputDigest`; blocked and other failure states carry an
explicit failure code. Protected target text, unknown fields, duplicate target
IDs, and manifest/evaluator mismatches are rejected before replay.

`replay_submission` only replays retained outputs through the reference
evaluator. Blocked and unscorable entries remain preserved states. The replay
contract reports declaration state and evaluator state, without producing a
scientific score or changing any denominator.
