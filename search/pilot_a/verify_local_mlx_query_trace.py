"""Strict offline validator for the pinned Qwen3 synthetic query-trace receipt.

The producer's replay check validates its canonical digest and row shape. This
module adds the fixed design, full Cartesian coverage, numeric, summary, model,
runtime, and producer-source invariants used by the checked-in artifact. It
does not load MLX or regenerate model outputs.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Mapping

from search.pilot_a.local_mlx_logit_probe import DEFAULT_TARGETS
from search.pilot_a.local_mlx_query_trace import (
    QUERY_TRACE_SCHEMA,
    QUERY_TRACE_SOURCE_FILES,
    verify_receipt as verify_producer_receipt,
)
from search.pilot_a.local_mlx_target_blind_control import (
    GENERIC_CANDIDATE_PROMPTS,
    producer_source_identity,
)


EXPECTED_MODEL = "mlx-community/Qwen3-1.7B-4bit"
EXPECTED_REVISION = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
EXPECTED_WEIGHT_SHA256 = "sha256:0e86d9677e519323849eac1bc272caae88567a481ff188c431f70be543d9995f"
EXPECTED_SNAPSHOT_DIGEST = "sha256:56e652258999ec2bc54f1af527e448a5582fd16163e716d9f23694742bbeab61"
EXPECTED_RUNTIME = {"mlx": "0.31.2", "mlxLm": "0.31.3", "mode": "teacher_forced_query_trace"}


class QueryTraceAuditError(ValueError):
    """Raised when a query-trace receipt violates its frozen design."""


def _mapping(value: Any, where: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise QueryTraceAuditError(f"{where} must be an object")
    return value


def _integer(value: Any, where: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise QueryTraceAuditError(f"{where} must be an integer >= {minimum}")
    return value


def _finite(value: Any, where: str, *, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise QueryTraceAuditError(f"{where} must be finite")
    result = float(value)
    if minimum is not None and result < minimum:
        raise QueryTraceAuditError(f"{where} must be >= {minimum}")
    return result


def validate_artifact(artifact: Mapping[str, Any], *, check_source: bool = True) -> dict[str, Any]:
    """Check the exact pinned query grid and all row-derived summary fields."""
    if not isinstance(artifact, Mapping) or artifact.get("schema") != QUERY_TRACE_SCHEMA:
        raise QueryTraceAuditError("unexpected query-trace schema")
    if artifact.get("scientificUse") is not False:
        raise QueryTraceAuditError("query trace must declare scientificUse=false")
    if artifact.get("syntheticOnly") is not True:
        raise QueryTraceAuditError("query trace must declare syntheticOnly=true")
    if artifact.get("countsTowardScientificDenominator") is not False:
        raise QueryTraceAuditError("query trace must be excluded from scientific denominators")

    model = _mapping(artifact.get("model"), "model")
    if model.get("name") != EXPECTED_MODEL:
        raise QueryTraceAuditError("model name differs from the frozen Qwen3 checkpoint")
    if model.get("fileSha256") != EXPECTED_WEIGHT_SHA256:
        raise QueryTraceAuditError("model weight digest differs from the frozen checkpoint")
    if model.get("snapshotDigest") != EXPECTED_SNAPSHOT_DIGEST:
        raise QueryTraceAuditError("model snapshot digest differs from the frozen checkpoint")
    if not isinstance(model.get("path"), str) or not model["path"].endswith(EXPECTED_REVISION):
        raise QueryTraceAuditError("model path does not end in the frozen revision")
    _integer(model.get("fileBytes"), "model.fileBytes", minimum=1)

    runtime = _mapping(artifact.get("runtime"), "runtime")
    for field, expected in EXPECTED_RUNTIME.items():
        if runtime.get(field) != expected:
            raise QueryTraceAuditError(f"runtime.{field} differs from the frozen runtime")
    if runtime.get("tokenizerRevision") != EXPECTED_REVISION:
        raise QueryTraceAuditError("tokenizer revision differs from the frozen checkpoint")

    design = _mapping(artifact.get("design"), "design")
    expected_design = {
        "promptCount": len(GENERIC_CANDIDATE_PROMPTS),
        "targetCount": len(DEFAULT_TARGETS),
        "rowCount": len(GENERIC_CANDIDATE_PROMPTS) * len(DEFAULT_TARGETS),
        "topK": 5,
        "promptTargetVisibility": "target-blind",
        "targetVisible": False,
    }
    for field, expected in expected_design.items():
        if design.get(field) != expected:
            raise QueryTraceAuditError(f"design.{field} differs from the frozen query grid")

    rows = artifact.get("rows")
    if not isinstance(rows, list) or len(rows) != expected_design["rowCount"]:
        raise QueryTraceAuditError("rows do not contain the full frozen prompt-target grid")
    expected_pairs = [(prompt, target) for prompt in GENERIC_CANDIDATE_PROMPTS for target in DEFAULT_TARGETS]
    observed_pairs: list[tuple[str, str]] = []
    completed = failed = first_token_top1 = 0
    for index, raw_row in enumerate(rows):
        row = _mapping(raw_row, f"rows[{index}]")
        prompt = row.get("candidatePrompt")
        target = row.get("target")
        if not isinstance(prompt, str) or not isinstance(target, str):
            raise QueryTraceAuditError(f"rows[{index}] prompt and target must be strings")
        pair = (prompt, target)
        observed_pairs.append(pair)
        if row.get("promptTargetVisibility") != "target-blind":
            raise QueryTraceAuditError(f"rows[{index}] is not target-blind")
        if target.casefold() in prompt.casefold():
            raise QueryTraceAuditError(f"rows[{index}] prompt contains its scored target")
        status = row.get("status")
        if status == "failed":
            failure = _mapping(row.get("failure"), f"rows[{index}].failure")
            if not isinstance(failure.get("type"), str) or not failure["type"]:
                raise QueryTraceAuditError(f"rows[{index}] failure type is missing")
            if not isinstance(failure.get("message"), str):
                raise QueryTraceAuditError(f"rows[{index}] failure message is missing")
            failed += 1
            continue
        if status != "completed":
            raise QueryTraceAuditError(f"rows[{index}] has an unknown terminal status")

        _integer(row.get("promptTokens"), f"rows[{index}].promptTokens", minimum=1)
        token_ids = row.get("targetTokenIds")
        token_text = row.get("targetTokens")
        token_nll = row.get("targetNll")
        top5 = row.get("firstTokenTop5")
        if not isinstance(token_ids, list) or not token_ids:
            raise QueryTraceAuditError(f"rows[{index}].targetTokenIds must be non-empty")
        if not isinstance(token_text, list) or len(token_text) != len(token_ids):
            raise QueryTraceAuditError(f"rows[{index}].targetTokens length must match targetTokenIds")
        if not isinstance(token_nll, list) or len(token_nll) != len(token_ids):
            raise QueryTraceAuditError(f"rows[{index}].targetNll length must match targetTokenIds")
        for token_index, token_id in enumerate(token_ids):
            _integer(token_id, f"rows[{index}].targetTokenIds[{token_index}]")
            if not isinstance(token_text[token_index], str) or not token_text[token_index]:
                raise QueryTraceAuditError(f"rows[{index}].targetTokens[{token_index}] must be non-empty")
            _finite(token_nll[token_index], f"rows[{index}].targetNll[{token_index}]", minimum=0)
        mean_nll = _finite(row.get("meanTargetNll"), f"rows[{index}].meanTargetNll", minimum=0)
        if round(sum(float(value) for value in token_nll) / len(token_nll), 6) != mean_nll:
            raise QueryTraceAuditError(f"rows[{index}].meanTargetNll does not match token NLL values")
        rank = _integer(row.get("firstTokenRank"), f"rows[{index}].firstTokenRank", minimum=1)
        if not isinstance(top5, list) or len(top5) != 5:
            raise QueryTraceAuditError(f"rows[{index}].firstTokenTop5 must contain five items")
        top_scores: list[float] = []
        top_ids: set[int] = set()
        for top_index, raw_top in enumerate(top5):
            item = _mapping(raw_top, f"rows[{index}].firstTokenTop5[{top_index}]")
            token_id = _integer(item.get("tokenId"), f"rows[{index}].firstTokenTop5[{top_index}].tokenId")
            if token_id in top_ids:
                raise QueryTraceAuditError(f"rows[{index}] has duplicate top-five token ids")
            top_ids.add(token_id)
            if not isinstance(item.get("token"), str) or not item["token"]:
                raise QueryTraceAuditError(f"rows[{index}] top-five token text is missing")
            score = _finite(item.get("logProb"), f"rows[{index}].firstTokenTop5[{top_index}].logProb")
            if score > 1e-6:
                raise QueryTraceAuditError(f"rows[{index}] contains a positive log-probability")
            top_scores.append(score)
        if any(left < right for left, right in zip(top_scores, top_scores[1:])):
            raise QueryTraceAuditError(f"rows[{index}] top-five log-probabilities are not descending")
        first_token_top1 += rank == 1
        completed += 1

    if observed_pairs != expected_pairs:
        raise QueryTraceAuditError("rows are reordered, duplicated, or incomplete")
    summary = _mapping(artifact.get("summary"), "summary")
    expected_summary = {
        "rows": len(rows),
        "completed": completed,
        "failed": failed,
        "firstTokenTop1": first_token_top1,
    }
    if dict(summary) != expected_summary:
        raise QueryTraceAuditError("summary does not match the failure-inclusive rows")

    source_checked = False
    if check_source:
        expected_source = producer_source_identity(QUERY_TRACE_SOURCE_FILES)
        if artifact.get("producerSource") != expected_source:
            raise QueryTraceAuditError("producer source identity does not match current source files")
        source_checked = True
    return {
        "valid": True,
        "schema": QUERY_TRACE_SCHEMA,
        "rows": len(rows),
        "completed": completed,
        "failed": failed,
        "firstTokenTop1": first_token_top1,
        "receiptSha256": artifact.get("receiptSha256"),
        "sourceChecked": source_checked,
    }


def verify_path(path: str | Path, *, check_source: bool = True) -> dict[str, Any]:
    """Verify canonical receipt digest and the strict frozen-design contract."""
    base = verify_producer_receipt(path)
    artifact = json.loads(Path(path).read_text(encoding="utf-8"))
    audited = validate_artifact(artifact, check_source=check_source)
    if (base["rows"], base["completed"], base["failed"]) != (
        audited["rows"], audited["completed"], audited["failed"]
    ):
        raise QueryTraceAuditError("producer verifier and strict auditor disagree on row counts")
    return audited


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--no-check-source", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify_path(args.receipt, check_source=not args.no_check_source), sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_cli())
