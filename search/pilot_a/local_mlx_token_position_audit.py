"""Recompute the post hoc token-position contrast from pinned local-MLX receipts.

This module is model-free. It strictly replays the paired receipt grid, then
summarizes the first two teacher-forced continuation-token NLL contrasts for
the fixed five target-blind prefixes against the suffix-only reference.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

from search.engine.canonical import digest
from search.pilot_a.local_mlx_logit_probe import DEFAULT_PREFIXES, DEFAULT_TARGETS
from search.pilot_a.verify_local_mlx_paired_grid import verify_grid

ANALYSIS_SCHEMA = "aleph-local-mlx-token-position-audit/0.1.0"
POSITION_PREFIXES = DEFAULT_PREFIXES[1:]


class TokenPositionAuditError(ValueError):
    """Raised when paired receipts cannot support the frozen finite summary."""


def summarize_receipts(artifacts: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarize fixed-grid first/second-token NLL contrasts without MLX."""
    model_summaries: list[dict[str, Any]] = []
    for artifact in artifacts:
        name = artifact.get("modelName")
        rows = artifact.get("rows")
        if not isinstance(name, str) or not isinstance(rows, list):
            raise TokenPositionAuditError("model receipt identity or rows are malformed")

        indexed: dict[tuple[str, str], Mapping[str, Any]] = {}
        for row in rows:
            if not isinstance(row, Mapping):
                raise TokenPositionAuditError("paired row must be an object")
            if row.get("arm") != "target-blind-prefix" or row.get("diagnosticStatus") != "completed":
                continue
            target = row.get("target")
            prefix = row.get("prefix")
            if not isinstance(target, str) or not isinstance(prefix, str):
                raise TokenPositionAuditError("completed blind diagnostic lacks target or prefix")
            key = (target, prefix)
            if key in indexed:
                raise TokenPositionAuditError("duplicate target-prefix diagnostic row")
            indexed[key] = row

        expected_keys = {(target, prefix) for target in DEFAULT_TARGETS for prefix in DEFAULT_PREFIXES}
        if set(indexed) != expected_keys:
            raise TokenPositionAuditError("completed blind diagnostic grid is incomplete or extra")

        token_length_counts: dict[str, int] = {}
        multi_targets: list[str] = []
        for target in DEFAULT_TARGETS:
            reference = indexed[(target, "")]
            reference_ids = reference.get("diagnosticTargetTokenIds")
            reference_nll = reference.get("targetNll")
            if not isinstance(reference_ids, list) or not isinstance(reference_nll, list):
                raise TokenPositionAuditError("reference diagnostic lacks token IDs or NLL values")
            if not reference_ids or len(reference_ids) != len(reference_nll):
                raise TokenPositionAuditError("reference token IDs and NLL values are misaligned")
            if any(type(value) not in (int, float) or not math.isfinite(value) for value in reference_nll):
                raise TokenPositionAuditError("reference NLL values must be finite numbers")
            token_length_counts[str(len(reference_ids))] = token_length_counts.get(str(len(reference_ids)), 0) + 1
            if len(reference_ids) == 2:
                multi_targets.append(target)

        contrasts: list[dict[str, Any]] = []
        for target in multi_targets:
            reference = indexed[(target, "")]
            reference_ids = reference["diagnosticTargetTokenIds"]
            reference_nll = reference["targetNll"]
            for prefix in POSITION_PREFIXES:
                row = indexed[(target, prefix)]
                token_ids = row.get("diagnosticTargetTokenIds")
                nll = row.get("targetNll")
                if token_ids != reference_ids or not isinstance(nll, list) or len(nll) != 2:
                    raise TokenPositionAuditError("prefix diagnostic changes the reference token sequence")
                if any(type(value) not in (int, float) or not math.isfinite(value) for value in nll):
                    raise TokenPositionAuditError("prefix NLL values must be finite numbers")
                first_delta = round(float(nll[0]) - float(reference_nll[0]), 6)
                second_delta = round(float(nll[1]) - float(reference_nll[1]), 6)
                contrasts.append({
                    "target": target,
                    "prefix": prefix,
                    "firstTokenDeltaNll": first_delta,
                    "secondTokenDeltaNll": second_delta,
                    "firstDownSecondUp": first_delta < 0 and second_delta > 0,
                })

        model_summaries.append({
            "modelName": name,
            "tokenLengthCounts": dict(sorted(token_length_counts.items(), key=lambda item: int(item[0]))),
            "twoTokenTargets": multi_targets,
            "eligibleTargetPrefixContrasts": len(contrasts),
            "firstDownSecondUpContrasts": sum(item["firstDownSecondUp"] for item in contrasts),
            "contrasts": contrasts,
        })

    return {
        "schema": ANALYSIS_SCHEMA,
        "scientificUse": False,
        "postHoc": True,
        "estimand": "finite count of target-prefix cells where first-token NLL falls and second-token NLL rises versus the suffix-only reference",
        "referencePrefix": "",
        "prefixes": list(POSITION_PREFIXES),
        "targets": list(DEFAULT_TARGETS),
        "models": sorted(model_summaries, key=lambda item: item["modelName"]),
    }


def analyze_grid(path: str | Path, *, expected_raw_sha256: str | None = None) -> dict[str, Any]:
    """Verify the immutable paired grid and return a self-digested summary."""
    grid_path = Path(path).resolve(strict=True)
    verification = verify_grid(
        grid_path,
        expected_raw_sha256=expected_raw_sha256,
        check_source=True,
    )
    aggregate = json.loads(grid_path.read_text(encoding="utf-8"))
    artifacts = [
        json.loads((grid_path.parent / entry["path"]).read_text(encoding="utf-8"))
        for entry in aggregate["receipts"]
    ]
    result = {
        **summarize_receipts(artifacts),
        "inputGridSha256": verification["gridSha256"],
        "inputGridRawFileSha256": verification["rawFileSha256"],
        "receiptSourceChecked": verification["sourceChecked"],
    }
    result["analysisSha256"] = digest(result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", type=Path)
    parser.add_argument("--raw-sha256")
    args = parser.parse_args()
    print(json.dumps(analyze_grid(args.grid, expected_raw_sha256=args.raw_sha256), sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
