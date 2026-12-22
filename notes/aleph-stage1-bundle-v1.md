# Aleph Stage-1 owner-authored bundle

`search/pilot_a/bundles/pilot-a-stage1-v1/` is a fresh target material layer
with identity `pilot-a-stage1-private-bundle-v1`. It is separate from the
metadata-only `pilot-a-targets-v0` artifact and from the synthetic calibration
fixture.

The bundle contains 40 self-authored records with a balanced 16/8/16 split
across four target families. Each record binds a target digest, material digest,
generator version, transformation ID, evaluator predicate, and contamination
screen receipt. `bundle.json` binds the evaluator protocol, renderer revision,
rights receipt, copy policy, contamination ledger, and records digest.

The executable predicates are implemented in
`search/pilot_a/stage1_evaluator.py`. The prompt renderer intentionally omits
the hidden `answerKey` from model-visible prompt bytes. The bundle is designed
for a controlled Stage-1 local study. It does not establish natural-task
generalization, cross-model transfer, or benchmark readiness by itself. A
scientific denominator still requires a model run, matched baselines, fresh
confirmation, archive/replay validation, and the promotion gate.

Validation currently covers bundle shape, digest binding, private-loader split
binding, answer-key hiding, and all four executable predicates.
