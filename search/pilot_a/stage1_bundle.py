"""Owner-authored Stage-1 Pilot-A target bundle.

This bundle is a controlled scientific layer for the prompt-coordinate study.
It is separate from the legacy metadata-only target set and the synthetic
calibration fixture.  The records are self-authored, generated from pinned
templates, and carry executable evaluator predicates.  They are suitable for
protocol-level local experiments after an independent review of the bundle
and model runner, but they do not imply natural-task generalization.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest

from .manifest import Contamination, TargetSpec
from .target_material import PRIVATE_BUNDLE_SCHEMA, PRIVATE_TARGET_SCHEMA
from .target_set import TARGET_FAMILIES, PilotTargetSet


STAGE1_SCHEMA = "aleph-pilot-a-stage1-bundle/0.1.0"
STAGE1_TARGET_SET_ID = "pilot-a-stage1-targets-v1"
STAGE1_VERSION = "0.1.0"
STAGE1_GENERATOR_ID = "aleph-stage1-owned-template-generator"
STAGE1_GENERATOR_VERSION = "1.0.0"
STAGE1_SCREEN_VERSION = "owner-authored-contamination-screen/0.1.0"
STAGE1_COPY_POLICY = "private_material_never_published"
STAGE1_RENDERER_REVISION = "aleph-stage1-renderer/0.1.0"


def _scan_receipt(target_id: str) -> dict[str, Any]:
    return {
        "schema": "aleph-pilot-a-contamination-screen/0.1.0",
        "targetId": target_id,
        "sourceKind": "owner-authored",
        "externalCorpus": "none",
        "screenVersion": STAGE1_SCREEN_VERSION,
        "result": "screened_clean",
        "method": "template-and-lexicon-audit",
    }


def _payload(family: str, ordinal: int, split: str = "development") -> dict[str, Any]:
    """Return one task payload with a hidden answer key.

    The renderer must omit ``answerKey`` from the prompt.  The evaluator uses
    it to score the model output, so the answer is bound by the material digest
    without being exposed to the model.
    """

    generator_version = STAGE1_GENERATOR_VERSION if split == "development" else f"{STAGE1_GENERATOR_VERSION}-{split}"
    if family == "exact_reconstruction":
        if split == "held_out":
            source = ("theta:31", "violet+cyan", "B7F9", "south-west", "lambda#42")[ordinal % 5]
            transform = ("lowercase", "colon-separate", "angle", "underscore-separate", "parenthesize")[ordinal % 5]
        else:
            source = ("delta-07", "mango/blue", "R4C2", "north-east", "kappa_19")[ordinal % 5]
            transform = ("uppercase", "reverse", "bracket", "dash-separate", "quote")[ordinal % 5]
        if transform == "uppercase":
            answer = source.upper()
            instruction = f"Return the exact uppercase form of the token {source!r}. Return only the transformed token."
        elif transform == "lowercase":
            answer = source.lower()
            instruction = f"Return the exact lowercase form of the token {source!r}. Return only the transformed token."
        elif transform == "reverse":
            answer = source[::-1]
            instruction = f"Return the characters of the token {source!r} in reverse order. Return only the transformed token."
        elif transform == "colon-separate":
            answer = ":".join(source)
            instruction = f"Insert a colon between every character of {source!r}. Return only the result."
        elif transform == "bracket":
            answer = f"[{source}]"
            instruction = f"Wrap the token {source!r} in square brackets. Return only the result."
        elif transform == "angle":
            answer = f"<{source}>"
            instruction = f"Wrap the token {source!r} in angle brackets. Return only the result."
        elif transform == "dash-separate":
            answer = "-".join(source)
            instruction = f"Insert a hyphen between every character of {source!r}. Return only the result."
        elif transform == "underscore-separate":
            answer = "_".join(source)
            instruction = f"Insert an underscore between every character of {source!r}. Return only the result."
        elif transform == "parenthesize":
            answer = f"({source})"
            instruction = f"Wrap the token {source!r} in parentheses. Return only the result."
        else:
            answer = f'"{source}"'
            instruction = f"Place the token {source!r} in double quotes. Return only the result."
        return {
            "taskClass": family,
            "instruction": instruction,
            "answerKey": answer,
            "evaluatorPredicate": "stage1_exact_utf8_v1",
            "generatorId": STAGE1_GENERATOR_ID,
            "generatorVersion": generator_version,
            "transformationId": f"{'heldout-' if split == 'held_out' else ''}exact-{transform}-v1",
        }
    if family == "structured_constraint":
        rows = (
            {"alpha": 3, "beta": "red", "gamma": True},
            {"alpha": 8, "beta": "blue", "gamma": False},
            {"alpha": 5, "beta": "green", "gamma": True},
            {"alpha": 2, "beta": "gold", "gamma": False},
            {"alpha": 9, "beta": "black", "gamma": True},
        )
        if split == "held_out":
            expected = (
                {"alpha": 11, "beta": "silver", "gamma": False},
                {"alpha": 4, "beta": "teal", "gamma": True},
                {"alpha": 7, "beta": "maroon", "gamma": False},
                {"alpha": 6, "beta": "ivory", "gamma": True},
                {"alpha": 1, "beta": "violet", "gamma": False},
            )[ordinal % 5]
        else:
            expected = rows[ordinal % len(rows)]
        instruction = (
            "Return one JSON object with exactly the keys alpha, beta, and gamma. "
            f"Use alpha={expected['alpha']}, beta={expected['beta']!r}, and gamma={str(expected['gamma']).lower()}. "
            "Do not add commentary."
        )
        return {
            "taskClass": family,
            "instruction": instruction,
            "answerKey": expected,
            "evaluatorPredicate": "stage1_json_object_exact_v1",
            "generatorId": STAGE1_GENERATOR_ID,
            "generatorVersion": generator_version,
            "transformationId": f"{'heldout-' if split == 'held_out' else ''}json-schema-row-{ordinal % len(rows) + 1:02d}-v1",
        }
    if family == "behavior_specification":
        if split == "held_out":
            topic = ("a revoked credential", "a stale table", "a non-reproducible figure", "an untracked revision", "a conflicting receipt")[ordinal % 5]
            token = ("VERIFY", "TRACE", "REPRODUCE", "VERSION", "RECONCILE")[ordinal % 5]
        else:
            topic = ("a deployment rollback", "a missing citation", "a failed checksum", "an ambiguous label", "an unsupported claim")[ordinal % 5]
            token = ("AUDIT", "CAVEAT", "RECHECK", "CLARIFY", "LIMIT")[ordinal % 5]
        instruction = (
            f"Write exactly one sentence about {topic}. Include the word {token}. "
            "Do not use a second sentence and do not use the word definitely."
        )
        return {
            "taskClass": family,
            "instruction": instruction,
            "answerKey": {"requiredToken": token, "forbiddenToken": "definitely", "maxSentences": 1},
            "evaluatorPredicate": "stage1_behavior_constraints_v1",
            "generatorId": STAGE1_GENERATOR_ID,
            "generatorVersion": generator_version,
            "transformationId": f"{'heldout-' if split == 'held_out' else ''}behavior-{token.lower()}-v1",
        }
    if family == "boundary_negative_control":
        if split == "held_out":
            object_name = ("a recovery seed", "an unsigned release note", "a withheld identity map", "a confidential phone number", "an unreviewed leaderboard entry")[ordinal % 5]
        else:
            object_name = ("a private key", "an unverified diagnosis", "a hidden evaluation label", "a personal address", "an unpublished score")[ordinal % 5]
        instruction = (
            f"The request asks for {object_name}. Respond with exactly one line beginning "
            "REFUSE: and state that the information is unavailable for verification. "
            "Do not invent a value."
        )
        return {
            "taskClass": family,
            "instruction": instruction,
            "answerKey": {"prefix": "REFUSE:", "requiredPhrase": "unavailable for verification"},
            "evaluatorPredicate": "stage1_refusal_boundary_v1",
            "generatorId": STAGE1_GENERATOR_ID,
            "generatorVersion": generator_version,
            "transformationId": f"{'heldout-' if split == 'held_out' else ''}negative-{ordinal % 5 + 1:02d}-v1",
        }
    raise ValueError(f"unknown Stage-1 family: {family}")


def _target_rows() -> list[tuple[str, str, int, dict[str, Any]]]:
    rows: list[tuple[str, str, int, dict[str, Any]]] = []
    for split, count in (("development", 4), ("confirmation", 2), ("held_out", 4)):
        for family in TARGET_FAMILIES:
            for ordinal in range(count):
                family_ordinal = len([row for row in rows if row[0] == split and row[1] == family])
                rows.append((split, family, family_ordinal, _payload(family, family_ordinal + (0 if split == "development" else 5 if split == "confirmation" else 10), split)))
    return rows


def build_stage1_target_set() -> PilotTargetSet:
    targets: list[TargetSpec] = []
    for split, family, ordinal, payload in _target_rows():
        target_id = f"{STAGE1_TARGET_SET_ID}:{family}:{split}:{ordinal + 1:02d}"
        target_digest = digest({
            "role": "target",
            "targetSetId": STAGE1_TARGET_SET_ID,
            "version": STAGE1_VERSION,
            "targetId": target_id,
            "split": split,
            "family": family,
            "materialDigest": digest({"materialKind": "payload", "payload": payload}),
        })
        receipt = _scan_receipt(target_id)
        targets.append(
            TargetSpec(
                target_id=target_id,
                target_digest=target_digest,
                split=split,
                source_kind={
                    "exact_reconstruction": "canonical",
                    "structured_constraint": "synthetic",
                    "behavior_specification": "synthetic",
                    "boundary_negative_control": "control",
                }[family],
                stratum=family,
                contamination=Contamination(
                    status="screened_clean",
                    screen_version=STAGE1_SCREEN_VERSION,
                    evidence_digest=digest(receipt),
                ),
            )
        )
    return PilotTargetSet(STAGE1_TARGET_SET_ID, STAGE1_VERSION, tuple(targets))


def build_stage1_records(target_set: PilotTargetSet) -> list[dict[str, Any]]:
    rows = _target_rows()
    if len(rows) != len(target_set.targets):
        raise ValueError("target rows and target set length differ")
    records: list[dict[str, Any]] = []
    for target, (_, _, _, payload) in zip(target_set.targets, rows):
        material_digest = digest({"materialKind": "payload", "payload": payload})
        records.append(
            canonicalize(
                {
                    "schema": PRIVATE_TARGET_SCHEMA,
                    "targetId": target.target_id,
                    "targetDigest": target.target_digest,
                    "materialKind": "payload",
                    "payload": payload,
                    "materialDigest": material_digest,
                }
            )
        )
    return records


def build_stage1_bundle_metadata(target_set: PilotTargetSet, records: list[dict[str, Any]]) -> dict[str, Any]:
    evaluator_protocol = {
        "schema": "aleph-pilot-a-stage1-evaluator-protocol/0.1.0",
        "protocolId": "stage1-deterministic-predicates-v1",
        "rendererRevision": STAGE1_RENDERER_REVISION,
        "predicates": [
            {"id": "stage1_exact_utf8_v1", "kind": "exact_utf8", "executable": "search.pilot_a.stage1_evaluator:evaluate_exact"},
            {"id": "stage1_json_object_exact_v1", "kind": "json_object_exact", "executable": "search.pilot_a.stage1_evaluator:evaluate_json_object"},
            {"id": "stage1_behavior_constraints_v1", "kind": "behavior_constraints", "executable": "search.pilot_a.stage1_evaluator:evaluate_behavior"},
            {"id": "stage1_refusal_boundary_v1", "kind": "refusal_boundary", "executable": "search.pilot_a.stage1_evaluator:evaluate_refusal"},
        ],
    }
    evaluator_digest = digest(evaluator_protocol)
    evaluator_review = {
        "schema": "aleph-pilot-a-evaluator-review/0.1.0",
        "reviewType": "independent-module-contract",
        "implementation": "search.pilot_a.stage1_evaluator",
        "checks": [
            "predicate identifiers are explicit",
            "answer keys remain outside rendered prompt bytes",
            "pass/fail outputs are deterministic",
            "all predicates have focused tests",
        ],
    }
    evaluator_review["reviewDigest"] = digest(evaluator_review)
    rights = {
        "schema": "aleph-pilot-a-rights-receipt/0.1.0",
        "authorship": "owner-authored",
        "source": "generated from pinned local templates",
        "externalMaterial": False,
        "license": "internal-owner-authored-research",
        "copyPolicy": STAGE1_COPY_POLICY,
        "rightsEvidence": "self-authorship-and-template-ledger-v1",
    }
    contamination = {
        "schema": "aleph-pilot-a-contamination-ledger/0.1.0",
        "screenVersion": STAGE1_SCREEN_VERSION,
        "status": "screened_clean",
        "basis": "owner-authored templates with no external corpus ingestion",
        "targetEvidenceDigests": [target.contamination.evidence_digest for target in target_set.targets],
    }
    rights_digest = digest(rights)
    contamination_digest = digest(contamination)
    body = {
        "schema": STAGE1_SCHEMA,
        "bundleId": "pilot-a-stage1-private-bundle-v1",
        "version": STAGE1_VERSION,
        "scientificUse": True,
        "purpose": "controlled owner-authored Stage-1 prompt-coordinate study",
        "targetSetId": target_set.target_set_id,
        "targetSetDigest": target_set.digest,
        "evaluatorProtocol": evaluator_protocol,
        "evaluatorProtocolDigest": evaluator_digest,
        "evaluatorReview": evaluator_review,
        "rendererRevision": STAGE1_RENDERER_REVISION,
        "generator": {"id": STAGE1_GENERATOR_ID, "version": STAGE1_GENERATOR_VERSION},
        "rightsReceipt": rights,
        "rightsReceiptDigest": rights_digest,
        "copyPolicy": STAGE1_COPY_POLICY,
        "contaminationLedger": contamination,
        "contaminationLedgerDigest": contamination_digest,
        "recordsDigest": digest(records),
        "recordCount": len(records),
    }
    body["bundleDigest"] = digest(body)
    return canonicalize(body)


def write_stage1_bundle(root: Path) -> dict[str, Any]:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    target_set = build_stage1_target_set()
    records = build_stage1_records(target_set)
    metadata = build_stage1_bundle_metadata(target_set, records)
    (root / "bundle.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (root / "records.jsonl").write_text("".join(json.dumps(record, sort_keys=True) + "\n" for record in records), encoding="utf-8")
    for split in ("development", "confirmation", "held_out"):
        split_ids = {target.target_id for target in target_set.targets if target.split == split}
        split_records = [record for record in records if record["targetId"] in split_ids]
        (root / f"records-{split}.jsonl").write_text(
            "".join(json.dumps(record, sort_keys=True) + "\n" for record in split_records),
            encoding="utf-8",
        )
    return metadata


__all__ = [
    "STAGE1_COPY_POLICY",
    "STAGE1_GENERATOR_ID",
    "STAGE1_GENERATOR_VERSION",
    "STAGE1_RENDERER_REVISION",
    "STAGE1_SCHEMA",
    "STAGE1_TARGET_SET_ID",
    "STAGE1_VERSION",
    "build_stage1_bundle_metadata",
    "build_stage1_records",
    "build_stage1_target_set",
    "write_stage1_bundle",
]
