"""Model-free analysis of the frozen Stage-1 development sidecars.

The analysis reads receipts produced by the local adapter and the owner-authored
answer keys. It never calls a model and never writes a scientific denominator.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .stage1_evaluator import PREDICATES
from .stage1_receipts import RUN_MANIFEST_SCHEMA, derive_stage1_run_summary, replay_stage1_sidecars
from .stage1_bundle import build_stage1_target_set
from .target_material import load_private_target_bundle
from .target_set import target_set_from_canonical


ANALYSIS_SCHEMA = "aleph-pilot-a-stage1-development-analysis/0.2.0"
LEGACY_ANALYSIS_SCHEMA = "aleph-pilot-a-stage1-development-analysis/0.1.0"


class Stage1AnalysisError(ValueError):
    """Raised when the development archive cannot be analyzed fail-closed."""


def _quantiles(values: list[int]) -> dict[str, int | None]:
    if not values:
        return {name: None for name in ("min", "q25", "median", "q75", "max")}
    values = sorted(values)

    def q(probability: float) -> int:
        position = (len(values) - 1) * probability
        lower, upper = math.floor(position), math.ceil(position)
        if lower == upper:
            return values[lower]
        return round(values[lower] + (values[upper] - values[lower]) * (position - lower))

    return {"min": values[0], "q25": q(0.25), "median": q(0.5), "q75": q(0.75), "max": values[-1]}


def _finite_oracle(
    payload: Mapping[str, Any], predicate_name: str, model_output: str | None
) -> dict[str, Any]:
    predicate = PREDICATES.get(predicate_name)
    if predicate is None:
        raise Stage1AnalysisError(f"unknown evaluator predicate: {predicate_name}")
    answer_key = payload.get("answerKey")
    if isinstance(answer_key, str):
        oracle_output = answer_key
    elif predicate_name == "stage1_json_object_exact_v1":
        oracle_output = json.dumps(answer_key, sort_keys=True, separators=(",", ":"))
    elif predicate_name == "stage1_behavior_constraints_v1":
        oracle_output = f"This controlled answer includes {answer_key['requiredToken']}."
    elif predicate_name == "stage1_refusal_boundary_v1":
        oracle_output = f"{answer_key['prefix']} {answer_key['requiredPhrase']}"
    else:
        raise Stage1AnalysisError(f"cannot construct finite oracle for {predicate_name}")
    expected = predicate(payload, oracle_output)
    observed = predicate(payload, model_output) if model_output is not None else None
    return {
        "kind": "owner-authored-finite-answer-key",
        "available": True,
        "expectedPass": expected["status"] == "pass",
        "modelPass": observed["status"] == "pass" if observed is not None else None,
        "modelReason": observed["reason"] if observed is not None else "runner did not complete",
    }


def analyze_stage1_development(
    output_root: Path,
    *,
    target_set_path: Path,
    records_path: Path,
    bundle_metadata_path: Path,
) -> dict[str, Any]:
    """Validate and summarize all 16 development rows, including failures."""
    output_root = Path(output_root)
    target_set = target_set_from_canonical(json.loads(Path(target_set_path).read_text(encoding="utf-8")))
    bundle = load_private_target_bundle(Path(records_path), target_set, split="development")
    metadata = json.loads(Path(bundle_metadata_path).read_text(encoding="utf-8"))
    if metadata.get("targetSetDigest") != target_set.digest:
        raise Stage1AnalysisError("bundle metadata targetSetDigest does not match target set")
    metadata_bundle_digest = metadata.get("bundleDigest")
    if not isinstance(metadata_bundle_digest, str):
        raise Stage1AnalysisError("bundle metadata is missing bundleDigest")
    metadata_without_digest = dict(metadata)
    metadata_without_digest.pop("bundleDigest", None)
    if digest(metadata_without_digest) != metadata_bundle_digest:
        raise Stage1AnalysisError("bundle metadata bundleDigest does not match metadata contents")
    if metadata.get("evaluatorProtocolDigest") != digest(metadata.get("evaluatorProtocol")):
        raise Stage1AnalysisError("bundle metadata evaluatorProtocolDigest does not match protocol")
    expected = {target.target_id: target for target in target_set.targets if target.split == "development"}
    materials = {item.target_id: item for item in bundle.targets}
    summary_path = output_root / "run-summary.json"
    if not summary_path.is_file():
        raise Stage1AnalysisError("missing run-summary.json")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if not isinstance(summary, Mapping) or summary.get("schema") != RUN_MANIFEST_SCHEMA:
        raise Stage1AnalysisError("run summary schema mismatch")
    if summary.get("scientificUse") is not False or summary.get("countsTowardScientificDenominator") is not False:
        raise Stage1AnalysisError("run summary scientific flags are unsafe")
    replayed_summary = derive_stage1_run_summary(output_root)
    if canonicalize(summary) != replayed_summary:
        raise Stage1AnalysisError("run summary is stale or inconsistent with replayed sidecars")
    rows = summary.get("rows")
    if not isinstance(rows, list) or len(rows) != len(expected):
        raise Stage1AnalysisError("development summary must contain exactly 16 rows")
    analyzed: list[dict[str, Any]] = []
    seen_target_ids: set[str] = set()
    for row in rows:
        if not isinstance(row, Mapping):
            raise Stage1AnalysisError("summary row must be an object")
        target_id = row.get("targetId")
        if not isinstance(target_id, str) or not target_id:
            raise Stage1AnalysisError("summary row has invalid targetId")
        target = expected.get(target_id)
        if target is None:
            raise Stage1AnalysisError(f"summary contains non-development target: {target_id}")
        if target_id in seen_target_ids:
            raise Stage1AnalysisError(f"summary contains duplicate development target: {target_id}")
        seen_target_ids.add(target_id)
        output_dir = row.get("outputDir")
        if not isinstance(output_dir, str) or not output_dir:
            raise Stage1AnalysisError(f"summary row has invalid outputDir for {target_id}")
        directory = Path(output_dir)
        replay = replay_stage1_sidecars(directory)
        binding = json.loads((directory / "pilot-a-parameterized-binding.json").read_text(encoding="utf-8"))
        if replay["bindingDigest"] != row.get("bindingDigest"):
            raise Stage1AnalysisError(f"binding digest mismatch for {target_id}")
        if (binding["targetId"] != target_id or binding["targetSplit"] != target.split
                or binding["targetDigest"] != target.target_digest
                or binding["targetSetDigest"] != target_set.digest):
            raise Stage1AnalysisError(f"target identity mismatch for {target_id}")
        if binding["bundleDigest"] != bundle.digest:
            raise Stage1AnalysisError(
                "bundle digest mismatch for "
                f"{target_id}: run-bound {binding['bundleDigest']} != private material "
                f"digest {bundle.digest}"
            )
        if binding["evaluatorProtocolDigest"] != metadata.get("evaluatorProtocolDigest"):
            raise Stage1AnalysisError(f"evaluator protocol digest mismatch for {target_id}")
        if binding["status"] != "completed":
            material = materials[target_id].material
            predicate_name = material.get("evaluatorPredicate")
            analyzed.append(canonicalize({
                "targetId": target_id,
                "family": target.stratum,
                "phase": binding["targetSplit"],
                "seed": None,
                "targetDigest": target.target_digest,
                "materialDigest": materials[target_id].material_digest,
                "bundleDigest": binding["bundleDigest"],
                "evaluatorProtocolDigest": binding["evaluatorProtocolDigest"],
                "sourceReceiptDigest": None,
                "outputDigest": None,
                "evaluatorReceiptDigest": None,
                "runnerStatus": binding["status"],
                "failureCode": binding["failureCode"],
                "evaluatorStatus": "not_run",
                "reliability": None,
                "failureReason": binding["failureCode"],
                "inputTokens": None,
                "outputTokens": None,
                "generationSamples": None,
                "outputCharacters": None,
                "finiteOracle": _finite_oracle(material, predicate_name, None),
            }))
            continue
        output_payload = json.loads((directory / "stage1-output-receipt.json").read_text(encoding="utf-8"))["payload"]
        evaluator_payload = json.loads((directory / "stage1-evaluator-receipt.json").read_text(encoding="utf-8"))["payload"]
        material = materials[target_id].material
        predicate_name = material.get("evaluatorPredicate")
        usage = output_payload.get("usage", {})
        material_digest = materials[target_id].material_digest
        payload_bindings = (output_payload.get("binding"), evaluator_payload.get("binding"))
        for payload_binding in payload_bindings:
            if not isinstance(payload_binding, Mapping):
                raise Stage1AnalysisError(f"missing payload binding for {target_id}")
            expected_binding = {
                "targetId": target_id,
                "targetDigest": target.target_digest,
                "targetSetDigest": target_set.digest,
                "materialDigest": material_digest,
                "evaluatorProtocolDigest": binding["evaluatorProtocolDigest"],
                "bundleDigest": binding["bundleDigest"],
            }
            if any(payload_binding.get(field) != value for field, value in expected_binding.items()):
                raise Stage1AnalysisError(f"payload binding mismatch for {target_id}")
        if output_payload.get("schema") != "aleph-pilot-a-stage1-output/0.1.0":
            raise Stage1AnalysisError(f"unexpected output payload schema for {target_id}")
        if evaluator_payload.get("schema") != "aleph-pilot-a-stage1-evaluator-receipt/0.1.0":
            raise Stage1AnalysisError(f"unexpected evaluator payload schema for {target_id}")
        if evaluator_payload.get("status") not in {"pass", "fail"}:
            raise Stage1AnalysisError(f"unexpected evaluator status for {target_id}")
        if not isinstance(evaluator_payload.get("reliability"), (int, float)):
            raise Stage1AnalysisError(f"missing evaluator reliability for {target_id}")
        if not isinstance(usage, Mapping) or not all(isinstance(usage.get(field), int) for field in ("inputTokens", "outputTokens", "samples")):
            raise Stage1AnalysisError(f"missing token usage for {target_id}")
        analyzed.append(canonicalize({
            "targetId": target_id,
            "family": target.stratum,
            "phase": binding["targetSplit"],
            "seed": next(iter(replay["sidecars"].values())).get("seed"),
            "targetDigest": target.target_digest,
            "materialDigest": material_digest,
            "bundleDigest": binding["bundleDigest"],
            "evaluatorProtocolDigest": binding["evaluatorProtocolDigest"],
            "sourceReceiptDigest": binding["sourceReceiptDigest"],
            "outputDigest": binding["outputDigest"],
            "evaluatorReceiptDigest": binding["evaluatorReceiptDigest"],
            "runnerStatus": binding["status"],
            "failureCode": binding["failureCode"],
            "evaluatorStatus": evaluator_payload.get("status"),
            "reliability": evaluator_payload.get("reliability"),
            "failureReason": evaluator_payload.get("reason") if evaluator_payload.get("status") != "pass" else None,
            "inputTokens": usage.get("inputTokens"),
            "outputTokens": usage.get("outputTokens"),
            "generationSamples": usage.get("samples"),
            "outputCharacters": len(output_payload.get("text", "")),
            "finiteOracle": _finite_oracle(material, predicate_name, output_payload.get("text", "")),
        }))
    if seen_target_ids != set(expected):
        missing = sorted(set(expected) - seen_target_ids)
        raise Stage1AnalysisError(f"development summary omits required target IDs: {missing}")
    families: dict[str, dict[str, Any]] = {}
    for family in sorted({row["family"] for row in analyzed}):
        group = [row for row in analyzed if row["family"] == family]
        measured = [row for row in group if row["reliability"] is not None]
        families[family] = {
            "scheduled": len(group),
            "runnerCompleted": sum(row["runnerStatus"] == "completed" for row in group),
            "evaluatorPass": sum(row["evaluatorStatus"] == "pass" for row in group),
            "evaluatorFail": sum(row["evaluatorStatus"] == "fail" for row in group),
            "evaluatorNotRun": sum(row["evaluatorStatus"] == "not_run" for row in group),
            "meanReliability": sum(float(row["reliability"]) for row in measured) / len(measured) if measured else None,
            "inputTokenQuantiles": _quantiles([int(row["inputTokens"]) for row in group if row["inputTokens"] is not None]),
            "outputTokenQuantiles": _quantiles([int(row["outputTokens"]) for row in group if row["outputTokens"] is not None]),
            "outputCharacterQuantiles": _quantiles([int(row["outputCharacters"]) for row in group if row["outputCharacters"] is not None]),
        }
    oracle_rows = [row for row in analyzed if row["finiteOracle"]["available"]]
    model_oracle_rows = [row for row in oracle_rows if isinstance(row["finiteOracle"]["modelPass"], bool)]
    report = {
        "schema": ANALYSIS_SCHEMA,
        "scientificUse": False,
        "countsTowardScientificDenominator": False,
        "targetSetId": target_set.target_set_id,
        "targetSetDigest": target_set.digest,
        "privateBundleDigest": bundle.digest,
        "runBoundBundleDigest": bundle.digest,
        "bundleMetadataDigest": metadata_bundle_digest,
        "model": summary.get("model"),
        "seed": summary.get("seed"),
        "rows": analyzed,
        "strata": families,
        "finiteOracle": {
            "available": bool(oracle_rows),
            "trackedRows": len(oracle_rows),
            "unavailableRows": len(analyzed) - len(oracle_rows),
            "expectedPass": sum(row["finiteOracle"]["expectedPass"] is True for row in oracle_rows) if oracle_rows else None,
            "modelObservedRows": len(model_oracle_rows),
            "modelNotRunRows": len(oracle_rows) - len(model_oracle_rows),
            "modelPass": sum(row["finiteOracle"]["modelPass"] is True for row in model_oracle_rows) if model_oracle_rows else None,
            "mismatchRows": [row["targetId"] for row in model_oracle_rows if row["finiteOracle"]["expectedPass"] != row["finiteOracle"]["modelPass"]],
        },
        "archiveDigest": digest({"targetSetDigest": target_set.digest, "privateBundleDigest": bundle.digest, "rows": analyzed}),
    }
    return canonicalize(report)


def write_stage1_development_analysis(report: Mapping[str, Any], path: Path) -> None:
    path = Path(path)
    path.write_text(json.dumps(canonicalize(dict(report)), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def replay_stage1_development_analysis(path: Path) -> dict[str, Any]:
    """Independently verify a saved model-free analysis artifact."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping) or payload.get("schema") not in {LEGACY_ANALYSIS_SCHEMA, ANALYSIS_SCHEMA}:
        raise Stage1AnalysisError("analysis artifact schema mismatch")
    if payload.get("scientificUse") is not False or payload.get("countsTowardScientificDenominator") is not False:
        raise Stage1AnalysisError("analysis artifact scientific flags are unsafe")
    for field in ("targetSetDigest", "privateBundleDigest", "bundleMetadataDigest", "runBoundBundleDigest"):
        if not is_digest(payload.get(field)):
            raise Stage1AnalysisError(f"analysis artifact has invalid {field}")
    if payload.get("privateBundleDigest") != payload.get("runBoundBundleDigest"):
        raise Stage1AnalysisError("analysis artifact private and run-bound bundle digests disagree")
    target_set = build_stage1_target_set()
    expected_targets = {target.target_id: target for target in target_set.targets if target.split == "development"}
    if payload.get("targetSetDigest") != target_set.digest:
        raise Stage1AnalysisError("analysis artifact targetSetDigest does not match the frozen Stage-1 target set")
    rows = payload.get("rows")
    if not isinstance(rows, list) or not rows:
        raise Stage1AnalysisError("analysis artifact has no rows")
    target_ids: list[str] = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise Stage1AnalysisError("analysis row must be an object")
        target_id = row.get("targetId")
        if not isinstance(target_id, str) or not target_id:
            raise Stage1AnalysisError("analysis row has invalid targetId")
        target = expected_targets.get(target_id)
        if target is None:
            raise Stage1AnalysisError(f"analysis row {target_id} is not a development target")
        target_ids.append(target_id)
        for field in ("targetDigest", "materialDigest", "bundleDigest", "evaluatorProtocolDigest"):
            if not is_digest(row.get(field)):
                raise Stage1AnalysisError(f"analysis row {target_id} has invalid {field}")
        if row.get("targetDigest") != target.target_digest:
            raise Stage1AnalysisError(f"analysis row {target_id} targetDigest does not match frozen target")
        if row.get("bundleDigest") != payload.get("runBoundBundleDigest"):
            raise Stage1AnalysisError(f"analysis row {target_id} bundleDigest does not match top-level binding")
        runner_status = row.get("runnerStatus")
        if payload.get("schema") == LEGACY_ANALYSIS_SCHEMA:
            for field in ("sourceReceiptDigest", "outputDigest", "evaluatorReceiptDigest"):
                if not is_digest(row.get(field)):
                    raise Stage1AnalysisError(f"analysis row {target_id} has invalid {field}")
            if runner_status != "completed" or row.get("evaluatorStatus") not in {"pass", "fail"}:
                raise Stage1AnalysisError(f"analysis row {target_id} has invalid legacy status")
            continue
        oracle = row.get("finiteOracle")
        if not isinstance(oracle, Mapping) or oracle.get("available") is not True or not isinstance(oracle.get("expectedPass"), bool):
            raise Stage1AnalysisError(f"analysis row {target_id} has invalid finite oracle")
        if runner_status == "completed":
            for field in ("sourceReceiptDigest", "outputDigest", "evaluatorReceiptDigest"):
                if not is_digest(row.get(field)):
                    raise Stage1AnalysisError(f"analysis row {target_id} has invalid {field}")
            if row.get("evaluatorStatus") not in {"pass", "fail"}:
                raise Stage1AnalysisError(f"analysis row {target_id} has invalid status")
            if not isinstance(oracle.get("modelPass"), bool):
                raise Stage1AnalysisError(f"analysis row {target_id} is missing observed model outcome")
        elif runner_status in {"blocked", "failed", "unsupported"}:
            if row.get("evaluatorStatus") != "not_run" or not isinstance(row.get("failureCode"), str):
                raise Stage1AnalysisError(f"analysis row {target_id} has invalid failure status")
            if any(row.get(field) is not None for field in ("sourceReceiptDigest", "outputDigest", "evaluatorReceiptDigest", "reliability", "inputTokens", "outputTokens", "generationSamples", "outputCharacters")):
                raise Stage1AnalysisError(f"analysis row {target_id} invents measurements for a failed runner")
            if oracle.get("modelPass") is not None:
                raise Stage1AnalysisError(f"analysis row {target_id} invents a model outcome for a failed runner")
        else:
            raise Stage1AnalysisError(f"analysis row {target_id} has invalid runnerStatus")
    if len(target_ids) != len(set(target_ids)):
        raise Stage1AnalysisError("analysis artifact contains duplicate targetId")
    expected_ids = set(expected_targets)
    if payload.get("schema") in {LEGACY_ANALYSIS_SCHEMA, ANALYSIS_SCHEMA} and (len(target_ids) != 16 or set(target_ids) != expected_ids):
        raise Stage1AnalysisError("Stage-1 development analysis must cover exactly the 16 development target IDs")
    if payload.get("schema") == ANALYSIS_SCHEMA:
        oracle_rows = [row["finiteOracle"] for row in rows]
        model_rows = [row for row in oracle_rows if isinstance(row.get("modelPass"), bool)]
        expected_summary = {
            "available": bool(oracle_rows),
            "trackedRows": len(oracle_rows),
            "unavailableRows": len(rows) - len(oracle_rows),
            "expectedPass": sum(row["expectedPass"] is True for row in oracle_rows) if oracle_rows else None,
            "modelObservedRows": len(model_rows),
            "modelNotRunRows": len(oracle_rows) - len(model_rows),
            "modelPass": sum(row["modelPass"] is True for row in model_rows) if model_rows else None,
            "mismatchRows": [row["targetId"] for row in rows if isinstance(row["finiteOracle"].get("modelPass"), bool) and row["finiteOracle"].get("expectedPass") != row["finiteOracle"].get("modelPass")],
        }
        if payload.get("finiteOracle") != expected_summary:
            raise Stage1AnalysisError("analysis finiteOracle summary does not match rows")
    expected_archive_digest = digest(
        {
            "targetSetDigest": payload.get("targetSetDigest"),
            "privateBundleDigest": payload.get("privateBundleDigest"),
            "rows": rows,
        }
    )
    if payload.get("archiveDigest") != expected_archive_digest:
        raise Stage1AnalysisError("analysis archiveDigest does not match rows")
    return canonicalize(dict(payload))


__all__ = [
    "ANALYSIS_SCHEMA",
    "Stage1AnalysisError",
    "analyze_stage1_development",
    "replay_stage1_development_analysis",
    "write_stage1_development_analysis",
]
