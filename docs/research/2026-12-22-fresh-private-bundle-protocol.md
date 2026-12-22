# Fresh private target bundle protocol

Status: protocol design only. This document does not create scientific target material, open a denominator, or convert the owner-authored Stage-1 calibration into a benchmark result.

## Purpose

Pilot-A needs a fresh target store before any confirmation or held-out claim can be made. The checked-in Stage-1 bundle is owner-authored and useful for plumbing calibration. It is not a protected holdout because its generator, payloads, evaluator predicates, and records are available in the repository. A future scientific run must therefore use a new target-set identity and a new private bundle identity.

## Existing contracts

- `PilotTargetSet` binds `targetSetId`, version, split counts, family balance, target IDs, target digests, source kind, and contamination-screen fields. Its canonical digest is recomputed from metadata.
- `PrivateTargetMaterial` binds one `targetId` to one `targetDigest`, a `materialKind`, a payload or predicate, and a `materialDigest`. Unknown fields and digest mismatches fail closed.
- `PrivateTargetBundle` binds `targetSetId`, `targetSetDigest`, one split, and the sorted material records. Its `bundle.digest` is derived from the canonical bundle.
- Stage-1 bundle metadata records evaluator protocol, renderer revision, rights receipt, contamination ledger, records digest, and `scientificUse=true`. Those fields describe a controlled owner-authored study, but repository visibility prevents it from serving as a protected holdout.
- PilotManifest v0.2 adds an explicit `targetSetDigest` requirement for scientific promotion. Historical v0.1 manifests remain replayable and cannot open the scientific denominator.
- Protected-store access separates target split names (`development`, `confirmation`, `held_out`) from access phases (`discovery`, `confirmation`, `held_out`). `discovery` may map to `development` for calibration access, while confirmation and held-out material require the protected v0.2 path.

## Fresh-store construction

1. Create a new `targetSetId` and version. Do not reuse `pilot-a-stage1-targets-v1`, the legacy metadata-only set, or any checked-in calibration ID.
2. Generate or import target material in a private location. For each target, compute the payload-derived `materialDigest` and a target digest that includes the new target-set identity and material digest. Do not derive a scientific target digest from an ordinal alone.
3. Attach provenance fields before hashing the bundle. At minimum record source kind, authorship or license basis, acquisition timestamp, generator or import revision, and a rights evidence digest. If a target has no lawful provenance, exclude it instead of marking it clean.
4. Run the contamination screen independently of the evaluator. Store a screen receipt with screen version, input digest, corpus or lexicon revision, result, and evidence digest. A target with `unassessed`, `screened_risk`, or `excluded` status cannot enter confirmation or held-out denominators.
5. Build split-specific private bundles for discovery/development, confirmation, and held-out material. Each bundle must bind the same `targetSetId` and `targetSetDigest`, contain exactly the declared split IDs, and expose only its own `bundleDigest` to run manifests.
6. Freeze selection before model execution. The selection-freeze receipt must bind the target-set digest, split counts, target ID list digest, contamination ledger digest, evaluator protocol digest, renderer revision, bundle metadata digest, and freeze timestamp. Any mutation after freeze creates a new bundle identity and invalidates the old receipt.
7. Release access by phase. Discovery can read development material. Confirmation access requires a fresh confirmation release receipt and must reject held-out IDs. Held-out access remains unavailable until the confirmation analysis and review gate are recorded. A request that names a target outside the released phase fails closed.
8. Start a new run manifest with schema v0.2, the fresh `targetSetDigest`, bundle digest, evaluator protocol digest, model revision, tokenizer/runtime digests, and vector budget caps. The manifest must be frozen before candidate search.
9. Archive every source sidecar and evaluator receipt with source digests, protocol digests, status, reliability, prompt length, phase, method, target ID, and seed. Replay must compare all envelope identities against the release and run bindings.

## Promotion gates

A run can be promoted from calibration to scientific discovery only when all of the following hold.

- The target set is fresh, payload-derived, provenance-bound, and contamination-screened.
- The private store manifest, selection-freeze receipt, and phase release receipt are mutually digest-consistent.
- The run uses PilotManifest v0.2 with a matching `targetSetDigest`.
- Every declared target/seed/method unit has one archive row, including failures and unavailable material.
- Evaluator receipts are independently bound to source output and evaluator protocol digests.
- No target material, evaluator answer key, or rich per-item feedback was exposed during search for the phase being evaluated.
- The confirmation split is untouched during discovery and is released only after the discovery analysis is frozen.
- Held-out material remains untouched until the post-freeze predictive-validity analysis.

These gates establish protocol eligibility. They do not establish a positive effect. A scientific claim still requires denominator-complete matched baselines, uncertainty, failure-inclusive paired analysis, and a fresh confirmation result.

## Current blocker

The repository has the parser and binding infrastructure, plus an owner-authored Stage-1 bundle. It does not yet contain a legally reviewed, independently screened, protected target payload that satisfies the fresh identity and release requirements above. Until such a store exists, local model runs are calibration or plumbing checks and must remain outside the scientific denominator.
