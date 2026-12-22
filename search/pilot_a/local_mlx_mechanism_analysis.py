"""Descriptive analysis for the synthetic local-MLX mechanism receipts.

The two receipt tracks are joined only on their declared model, family, target,
and prefix coordinates.  This module verifies each artifact digest before
computing descriptive cells for exact-match behavior, teacher-forced target
NLL, first-token rank, prefix sensitivity, and the row-level relationship
between target NLL and the black-box ``matched`` flag.

The output is exploratory mechanism evidence.  It does not write Pilot-A
archive rows, benchmark scores, model rankings, or scientific denominators.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from search.engine.canonical import canonicalize, digest

ANALYSIS_SCHEMA = "aleph-local-mlx-mechanism-analysis/0.1.0"
MECHANISM_DIR = "local-mlx-mechanism-20261222"
LOGIT_DIR = "local-mlx-logit-20261222"


class MechanismAnalysisError(ValueError):
    """Raised when mechanism artifacts are missing, tampered, or misaligned."""


def _mean(values: Iterable[float]) -> float | None:
    values = list(values)
    return round(sum(values) / len(values), 6) if values else None


def _median(values: Iterable[float]) -> float | None:
    values = sorted(float(value) for value in values)
    if not values:
        return None
    midpoint = len(values) // 2
    if len(values) % 2:
        return round(values[midpoint], 6)
    return round((values[midpoint - 1] + values[midpoint]) / 2, 6)


def _range(values: Iterable[float]) -> float | None:
    values = [float(value) for value in values]
    return round(max(values) - min(values), 6) if values else None


def _key(row: Mapping[str, Any]) -> tuple[str, str, str]:
    try:
        return str(row["family"]), str(row["target"]), str(row["prefix"])
    except KeyError as error:
        raise MechanismAnalysisError(f"receipt row is missing coordinate field: {error.args[0]}") from error


def _load_artifact(path: Path) -> dict[str, Any]:
    try:
        artifact = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise MechanismAnalysisError(f"cannot read artifact {path}: {error}") from error
    if not isinstance(artifact, dict):
        raise MechanismAnalysisError(f"artifact {path} must be an object")
    declared = artifact.get("artifactSha256")
    payload = {key: value for key, value in artifact.items() if key != "artifactSha256"}
    if declared != digest(payload):
        raise MechanismAnalysisError(f"artifact digest mismatch: {path}")
    if not isinstance(artifact.get("modelName"), str) or not artifact["modelName"]:
        raise MechanismAnalysisError(f"artifact modelName is missing: {path}")
    rows = artifact.get("rows")
    if not isinstance(rows, list) or not rows:
        raise MechanismAnalysisError(f"artifact rows must be a non-empty list: {path}")
    return artifact


def _artifact_files(root: Path, directory: str) -> list[Path]:
    paths = sorted((root / directory).glob("*.json"))
    if len(paths) != 6:
        raise MechanismAnalysisError(f"expected six artifacts under {directory}, found {len(paths)}")
    return paths


def _validate_and_join(root: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    mechanism = {_load_artifact(path)["modelName"]: (_load_artifact(path), path) for path in _artifact_files(root, MECHANISM_DIR)}
    logit = {_load_artifact(path)["modelName"]: (_load_artifact(path), path) for path in _artifact_files(root, LOGIT_DIR)}
    if set(mechanism) != set(logit):
        raise MechanismAnalysisError("mechanism and logit model sets differ")
    joined: list[dict[str, Any]] = []
    source: list[dict[str, Any]] = []
    for model_name in sorted(mechanism):
        behavior, behavior_path = mechanism[model_name]
        logits, logit_path = logit[model_name]
        behavior_rows = {_key(row): row for row in behavior["rows"]}
        logit_rows = {_key(row): row for row in logits["rows"]}
        if len(behavior_rows) != len(behavior["rows"]) or len(logit_rows) != len(logits["rows"]):
            raise MechanismAnalysisError(f"duplicate coordinate row in {model_name}")
        if set(behavior_rows) != set(logit_rows):
            raise MechanismAnalysisError(f"behavior/logit coordinates differ for {model_name}")
        source.append({
            "modelName": model_name,
            "behaviorArtifact": behavior["artifactSha256"],
            "behaviorPath": str(behavior_path),
            "logitArtifact": logits["artifactSha256"],
            "logitPath": str(logit_path),
        })
        for coordinate in sorted(behavior_rows):
            row = behavior_rows[coordinate]
            logit_row = logit_rows[coordinate]
            if not isinstance(row.get("matched"), bool):
                raise MechanismAnalysisError(f"matched must be boolean for {model_name}/{coordinate}")
            for field in ("meanTargetNll", "firstTokenRank"):
                if not isinstance(logit_row.get(field), (int, float)) or isinstance(logit_row[field], bool):
                    raise MechanismAnalysisError(f"{field} must be numeric for {model_name}/{coordinate}")
            joined.append({
                "modelName": model_name,
                "family": coordinate[0],
                "target": coordinate[1],
                "prefix": coordinate[2],
                "matched": row["matched"],
                "meanTargetNll": float(logit_row["meanTargetNll"]),
                "firstTokenRank": int(logit_row["firstTokenRank"]),
            })
    return {"sourceArtifacts": source}, joined, source


def _cells(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["modelName"], row["family"], row["prefix"])].append(row)
    result = []
    for (model, family, prefix), group in sorted(groups.items()):
        result.append({
            "modelName": model,
            "family": family,
            "prefix": prefix,
            "rows": len(group),
            "exactMatches": sum(row["matched"] for row in group),
            "exactMatchRate": round(sum(row["matched"] for row in group) / len(group), 6),
            "meanTargetNll": _mean(row["meanTargetNll"] for row in group),
            "medianTargetNll": _median(row["meanTargetNll"] for row in group),
            "meanFirstTokenRank": _mean(row["firstTokenRank"] for row in group),
            "medianFirstTokenRank": _median(row["firstTokenRank"] for row in group),
        })
    return result


def _prefix_sensitivity(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["modelName"], row["family"], row["target"])].append(row)
    result = []
    for (model, family, target), group in sorted(groups.items()):
        matches = [int(row["matched"]) for row in group]
        result.append({
            "modelName": model,
            "family": family,
            "target": target,
            "prefixes": len(group),
            "exactMatchCount": sum(matches),
            "exactMatchRate": round(sum(matches) / len(matches), 6),
            "exactMatchRange": max(matches) - min(matches),
            "targetNllRange": _range(row["meanTargetNll"] for row in group),
            "firstTokenRankRange": _range(row["firstTokenRank"] for row in group),
            "targetNllMean": _mean(row["meanTargetNll"] for row in group),
            "firstTokenRankMean": _mean(row["firstTokenRank"] for row in group),
        })
    return result


def _nll_match_relation(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[row["modelName"]].append(row)
    result = []
    for model, group in sorted(groups.items()):
        matched = [row for row in group if row["matched"]]
        unmatched = [row for row in group if not row["matched"]]
        matched_nll = [row["meanTargetNll"] for row in matched]
        unmatched_nll = [row["meanTargetNll"] for row in unmatched]
        matched_rank = [row["firstTokenRank"] for row in matched]
        unmatched_rank = [row["firstTokenRank"] for row in unmatched]
        matched_mean = _mean(matched_nll)
        unmatched_mean = _mean(unmatched_nll)
        result.append({
            "modelName": model,
            "rows": len(group),
            "matchedRows": len(matched),
            "unmatchedRows": len(unmatched),
            "matchedMeanTargetNll": matched_mean,
            "unmatchedMeanTargetNll": unmatched_mean,
            "matchedMinusUnmatchedNll": round(matched_mean - unmatched_mean, 6) if matched_mean is not None and unmatched_mean is not None else None,
            "matchedMedianFirstTokenRank": _median(matched_rank),
            "unmatchedMedianFirstTokenRank": _median(unmatched_rank),
            "interpretation": "descriptive within-receipt contrast; no causal or predictive claim",
        })
    return result


def build_analysis(root: Path) -> dict[str, Any]:
    binding, rows, source = _validate_and_join(root)
    payload = canonicalize({
        "schema": ANALYSIS_SCHEMA,
        "scope": "synthetic-only exploratory local MLX mechanism analysis; no benchmark denominator",
        "sourceArtifacts": source,
        "design": {
            "models": len(source),
            "behaviorTrack": MECHANISM_DIR,
            "logitTrack": LOGIT_DIR,
            "joinedRows": len(rows),
            "promptConstruction": "prefix + target",
            "promptTargetVisibility": "target-visible",
            "targetBlind": False,
            "metrics": ["exactMatchRate", "meanTargetNll", "firstTokenRank", "prefixSensitivity", "nllMatchedRelation"],
        },
        "cells": _cells(rows),
        "prefixSensitivity": _prefix_sensitivity(rows),
        "nllMatchedRelation": _nll_match_relation(rows),
    })
    return {"analysisSha256": digest(payload), **payload}


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).parents[2])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    artifact = build_analysis(args.repo_root / "search" / "pilot_a" / "calibration")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_cli())
