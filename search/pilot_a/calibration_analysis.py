"""Analysis-only summaries for the explicitly synthetic Pilot-A calibration slice.

Rows are paired, per-method observations exported for local smoke analysis. This
module does not call a model, verify receipt provenance, or produce scientific
claims. Incomplete runs remain visible in coverage and are excluded from
conditional reliability, length, and random-intersection calculations.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import math
import random
from typing import Any, Iterable, Mapping

from search.engine.canonical import canonicalize

from .synthetic_calibration import build_synthetic_calibration_bundle


ANALYSIS_SCHEMA = "aleph-pilot-a-synthetic-calibration-analysis/0.1.0"
ROW_SCHEMA = "aleph-pilot-a-synthetic-calibration-row/0.1.0"
TARGET_CLASSES = ("exact", "semantic")
METHODS = ("raw-coordinate", "readable-search")
PHASES = ("discovery", "confirmation")
STATUSES = ("completed", "failed", "indeterminate", "blocked")
SYNTHETIC_TARGETS = frozenset(
    target.target_id for target in build_synthetic_calibration_bundle().targets
)


class CalibrationAnalysisError(ValueError):
    """Raised when calibration observations cannot be analyzed safely."""


@dataclass(frozen=True)
class CalibrationRow:
    """One synthetic target × phase × seed × method observation."""

    target_id: str
    target_class: str
    method_id: str
    phase: str
    seed: str
    length_stratum: str
    status: str
    reliable: bool | None
    length_tokens: int | None
    target_block: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.target_id, str) or self.target_id not in SYNTHETIC_TARGETS:
            raise CalibrationAnalysisError("target_id must belong to the synthetic calibration bundle")
        target_parts = self.target_id.split(":")
        if len(target_parts) != 3 or target_parts[1] != self.target_class:
            raise CalibrationAnalysisError("target_id class must match target_class")
        if self.target_class not in TARGET_CLASSES:
            raise CalibrationAnalysisError("target_class must be exact or semantic")
        if self.method_id not in METHODS:
            raise CalibrationAnalysisError(f"method_id must be one of {METHODS!r}")
        if self.phase not in PHASES:
            raise CalibrationAnalysisError(f"phase must be one of {PHASES!r}")
        for name in ("seed", "length_stratum"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise CalibrationAnalysisError(f"{name} must be a non-empty string")
        if self.status not in STATUSES:
            raise CalibrationAnalysisError(f"status must be one of {STATUSES!r}")
        if self.status == "completed":
            if not isinstance(self.reliable, bool):
                raise CalibrationAnalysisError("completed rows require a boolean reliable value")
            if isinstance(self.length_tokens, bool) or not isinstance(self.length_tokens, int) or self.length_tokens < 0:
                raise CalibrationAnalysisError("completed rows require non-negative integer length_tokens")
        elif self.reliable is not None or self.length_tokens is not None:
            raise CalibrationAnalysisError("incomplete rows must not carry reliability or length values")
        if self.target_block is not None and (not isinstance(self.target_block, str) or not self.target_block):
            raise CalibrationAnalysisError("target_block must be null or a non-empty string")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": ROW_SCHEMA,
            "targetId": self.target_id,
            "targetClass": self.target_class,
            "methodId": self.method_id,
            "phase": self.phase,
            "seed": self.seed,
            "lengthStratum": self.length_stratum,
            "status": self.status,
            "reliable": self.reliable,
            "lengthTokens": self.length_tokens,
            "targetBlock": self.target_block,
        })


def row_from_canonical(value: Mapping[str, Any]) -> CalibrationRow:
    """Parse a closed, synthetic calibration row mapping."""
    if not isinstance(value, Mapping):
        raise CalibrationAnalysisError("row must be a mapping")
    fields = {
        "schema", "targetId", "targetClass", "methodId", "phase", "seed",
        "lengthStratum", "status", "reliable", "lengthTokens", "targetBlock",
    }
    if set(value) != fields:
        unknown = sorted(set(value) - fields)
        missing = sorted(fields - set(value))
        if unknown:
            raise CalibrationAnalysisError(f"row has unknown field(s): {', '.join(unknown)}")
        raise CalibrationAnalysisError(f"row is missing field(s): {', '.join(missing)}")
    if value["schema"] != ROW_SCHEMA:
        raise CalibrationAnalysisError(f"row.schema must be {ROW_SCHEMA!r}")
    return CalibrationRow(
        target_id=value["targetId"],
        target_class=value["targetClass"],
        method_id=value["methodId"],
        phase=value["phase"],
        seed=value["seed"],
        length_stratum=value["lengthStratum"],
        status=value["status"],
        reliable=value["reliable"],
        length_tokens=value["lengthTokens"],
        target_block=value["targetBlock"],
    )


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _summary(rows: list[CalibrationRow]) -> dict[str, Any]:
    completed = [row for row in rows if row.status == "completed"]
    return {
        "scheduled": len(rows),
        "completed": len(completed),
        "failed": sum(row.status == "failed" for row in rows),
        "indeterminate": sum(row.status == "indeterminate" for row in rows),
        "blocked": sum(row.status == "blocked" for row in rows),
        "unavailable": sum(row.status in ("indeterminate", "blocked") for row in rows),
        "completedCoverage": len(completed) / len(rows) if rows else None,
        "reliableCount": sum(row.reliable is True for row in completed),
        "reliability": _mean([float(row.reliable) for row in completed]),
        "meanLengthTokens": _mean([float(row.length_tokens) for row in completed]),
    }


def _frontier(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    usable = [point for point in points if point["reliability"] is not None]
    result = []
    for point in usable:
        dominated = any(
            other is not point
            and other["reliability"] >= point["reliability"]
            and other["meanLengthTokens"] <= point["meanLengthTokens"]
            and (
                other["reliability"] > point["reliability"]
                or other["meanLengthTokens"] < point["meanLengthTokens"]
            )
            for other in usable
        )
        if not dominated:
            result.append(point)
    return sorted(result, key=lambda point: (point["meanLengthTokens"], -point["reliability"], point["methodId"]))


def _ranked(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    usable = [point for point in points if point["reliability"] is not None]
    usable.sort(key=lambda point: (-point["reliability"], point["meanLengthTokens"], point["methodId"]))
    ranking = []
    prior = None
    rank = 0
    for index, point in enumerate(usable, start=1):
        metric = (point["reliability"], point["meanLengthTokens"])
        if metric != prior:
            rank = index
            prior = metric
        ranking.append({**point, "rank": rank})
    return ranking


def _quantile(sorted_values: list[int], probability: float) -> float:
    """Linear-interpolation empirical quantile, with endpoints included."""
    position = (len(sorted_values) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(sorted_values[lower])
    weight = position - lower
    return sorted_values[lower] * (1.0 - weight) + sorted_values[upper] * weight


def _intersection_null(
    pairs: list[tuple[CalibrationRow, CalibrationRow]],
    *,
    replicates: int,
    seed: int,
) -> dict[str, Any]:
    complete = [(raw, readable) for raw, readable in pairs if raw.status == readable.status == "completed"]
    if not complete:
        return {
            "pairedCompleteTargets": 0,
            "incompleteTargets": len(pairs),
            "failedTargets": sum(any(row.status == "failed" for row in pair) for pair in pairs),
            "unavailableTargets": sum(any(row.status in ("indeterminate", "blocked") for row in pair) for pair in pairs),
            "rawPassCount": None,
            "readablePassCount": None,
            "observedSharedCount": None,
            "observedEmptyIntersection": None,
            "nullEmptyIntersectionRate": None,
            "nullInterval95": None,
            "nullIdentified": False,
            "degenerateReason": "no_complete_pairs",
            "replicates": replicates,
            "blockRestricted": False,
        }
    block_values = [raw.target_block for raw, _ in complete]
    if any(value is None for value in block_values) and any(value is not None for value in block_values):
        raise CalibrationAnalysisError("target_block must be set for every complete pair in a null stratum or for none")
    block_restricted = bool(block_values and block_values[0] is not None)
    raw_passes = [bool(raw.reliable) for raw, _ in complete]
    readable_passes = [bool(readable.reliable) for _, readable in complete]
    observed = sum(raw and readable for raw, readable in zip(raw_passes, readable_passes))
    blocks: dict[str | None, list[int]] = defaultdict(list)
    if block_restricted:
        for index, block in enumerate(block_values):
            blocks[block].append(index)
    else:
        blocks[None] = list(range(len(complete)))

    block_sizes = [len(indices) for indices in blocks.values()]
    if any(size < 2 for size in block_sizes):
        reason = (
            "singleton_exchangeability_block"
            if block_restricted
            else "fewer_than_two_exchangeable_units"
        )
        return {
            "pairedCompleteTargets": len(complete),
            "incompleteTargets": len(pairs) - len(complete),
            "failedTargets": sum(any(row.status == "failed" for row in pair) for pair in pairs),
            "unavailableTargets": sum(any(row.status in ("indeterminate", "blocked") for row in pair) for pair in pairs),
            "rawPassCount": sum(bool(raw.reliable) for raw, _ in complete),
            "readablePassCount": sum(bool(readable.reliable) for _, readable in complete),
            "observedSharedCount": sum(bool(raw.reliable) and bool(readable.reliable) for raw, readable in complete),
            "observedEmptyIntersection": sum(bool(raw.reliable) and bool(readable.reliable) for raw, readable in complete) == 0,
            "nullEmptyIntersectionRate": None,
            "nullInterval95": None,
            "nullIdentified": False,
            "degenerateReason": reason,
            "replicates": replicates,
            "blockRestricted": block_restricted,
        }

    rng = random.Random(seed)
    intersections: list[int] = []
    for _ in range(replicates):
        permuted = list(readable_passes)
        for indices in blocks.values():
            values = [readable_passes[index] for index in indices]
            rng.shuffle(values)
            for index, value in zip(indices, values):
                permuted[index] = value
        intersections.append(sum(raw and readable for raw, readable in zip(raw_passes, permuted)))
    intersections.sort()
    return {
        "pairedCompleteTargets": len(complete),
        "incompleteTargets": len(pairs) - len(complete),
        "failedTargets": sum(any(row.status == "failed" for row in pair) for pair in pairs),
        "unavailableTargets": sum(any(row.status in ("indeterminate", "blocked") for row in pair) for pair in pairs),
        "rawPassCount": sum(raw_passes),
        "readablePassCount": sum(readable_passes),
        "observedSharedCount": observed,
        "observedEmptyIntersection": observed == 0,
        "nullEmptyIntersectionRate": sum(value == 0 for value in intersections) / replicates,
        "nullInterval95": {"lower": _quantile(intersections, 0.025), "upper": _quantile(intersections, 0.975)},
        "nullIdentified": True,
        "degenerateReason": None,
        "replicates": replicates,
        "blockRestricted": block_restricted,
    }


def analyze_calibration_rows(
    rows: Iterable[CalibrationRow | Mapping[str, Any]],
    *,
    null_replicates: int = 1000,
    permutation_seed: int = 0,
) -> dict[str, Any]:
    """Compute synthetic frontiers, paired contrasts, ranks, coverage, and nulls."""
    if isinstance(null_replicates, bool) or not isinstance(null_replicates, int) or null_replicates < 1:
        raise CalibrationAnalysisError("null_replicates must be an integer >= 1")
    if isinstance(permutation_seed, bool) or not isinstance(permutation_seed, int) or permutation_seed < 0:
        raise CalibrationAnalysisError("permutation_seed must be an integer >= 0")
    parsed = [row if isinstance(row, CalibrationRow) else row_from_canonical(row) for row in rows]
    if not parsed:
        raise CalibrationAnalysisError("rows must not be empty")
    keys = [(row.target_id, row.phase, row.seed, row.method_id) for row in parsed]
    if len(keys) != len(set(keys)):
        raise CalibrationAnalysisError("duplicate targetId/phase/seed/methodId row")
    by_pair: dict[tuple[str, str, str], dict[str, CalibrationRow]] = defaultdict(dict)
    for row in parsed:
        key = (row.target_id, row.phase, row.seed)
        by_pair[key][row.method_id] = row
    if any(set(pair) != set(METHODS) for pair in by_pair.values()):
        raise CalibrationAnalysisError("every target/phase/seed must have raw-coordinate and readable-search rows")
    pairs: list[tuple[CalibrationRow, CalibrationRow]] = []
    target_blocks: dict[str, str | None] = {}
    for methods in by_pair.values():
        raw, readable = methods["raw-coordinate"], methods["readable-search"]
        if raw.target_class != readable.target_class or raw.length_stratum != readable.length_stratum:
            raise CalibrationAnalysisError("paired rows disagree on target class or length stratum")
        if raw.target_block != readable.target_block:
            raise CalibrationAnalysisError("paired rows disagree on target block")
        if raw.target_id in target_blocks and target_blocks[raw.target_id] != raw.target_block:
            raise CalibrationAnalysisError("target_block must be stable across rows for a target")
        target_blocks[raw.target_id] = raw.target_block
        pairs.append((raw, readable))

    grouped: dict[tuple[str, str, str], list[CalibrationRow]] = defaultdict(list)
    for row in parsed:
        grouped[(row.target_class, row.phase, row.method_id)].append(row)
    points_by_class_phase: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for (target_class, phase, method_id), group in sorted(grouped.items()):
        summary = _summary(group)
        point = {"methodId": method_id, "reliability": summary["reliability"], "meanLengthTokens": summary["meanLengthTokens"], "completed": summary["completed"]}
        points_by_class_phase[(target_class, phase)].append(point)

    frontiers = []
    rankings = []
    for target_class in TARGET_CLASSES:
        for phase in PHASES:
            points = points_by_class_phase.get((target_class, phase), [])
            frontiers.append({"targetClass": target_class, "phase": phase, "points": _frontier(points)})
            rankings.append({"targetClass": target_class, "phase": phase, "methods": _ranked(points)})

    contrasts = []
    for target_class in TARGET_CLASSES:
        for phase in PHASES:
            selected = [(raw, readable) for raw, readable in pairs if raw.target_class == target_class and raw.phase == phase]
            complete = [(raw, readable) for raw, readable in selected if raw.status == readable.status == "completed"]
            reliability_deltas = [float(readable.reliable) - float(raw.reliable) for raw, readable in complete]
            length_deltas = [readable.length_tokens - raw.length_tokens for raw, readable in complete]
            contrasts.append({
                "targetClass": target_class,
                "phase": phase,
                "pairedTargets": len(selected),
                "pairedCompleted": len(complete),
                "pairedIncomplete": len(selected) - len(complete),
                "readableMinusRawReliability": _mean(reliability_deltas),
                "readableMinusRawLengthTokens": _mean([float(value) for value in length_deltas]),
            })

    rank_reversals = []
    ranking_lookup = {(item["targetClass"], item["phase"]): {m["methodId"]: m for m in item["methods"]} for item in rankings}
    for target_class in TARGET_CLASSES:
        discovery = ranking_lookup[(target_class, "discovery")]
        confirmation = ranking_lookup[(target_class, "confirmation")]
        methods = sorted(set(discovery) & set(confirmation))
        for index, first in enumerate(methods):
            for second in methods[index + 1:]:
                discovery_delta = discovery[first]["rank"] - discovery[second]["rank"]
                confirmation_delta = confirmation[first]["rank"] - confirmation[second]["rank"]
                if discovery_delta * confirmation_delta < 0:
                    rank_reversals.append({
                        "targetClass": target_class,
                        "methodA": first,
                        "methodB": second,
                        "discoveryRanks": [discovery[first]["rank"], discovery[second]["rank"]],
                        "confirmationRanks": [confirmation[first]["rank"], confirmation[second]["rank"]],
                    })

    coverage = []
    for key, group in sorted(grouped.items()):
        target_class, phase, method_id = key
        coverage.append({"targetClass": target_class, "phase": phase, "methodId": method_id, **_summary(group)})

    null_groups: dict[tuple[str, str, str], list[tuple[CalibrationRow, CalibrationRow]]] = defaultdict(list)
    for pair in pairs:
        raw, _ = pair
        null_groups[(raw.target_class, raw.phase, raw.length_stratum)].append(pair)
    random_intersection_nulls = []
    for index, (key, group) in enumerate(sorted(null_groups.items())):
        target_class, phase, length_stratum = key
        null = _intersection_null(group, replicates=null_replicates, seed=permutation_seed + index)
        random_intersection_nulls.append({
            "targetClass": target_class,
            "phase": phase,
            "lengthStratum": length_stratum,
            **null,
        })

    return canonicalize({
        "schema": ANALYSIS_SCHEMA,
        "scientificUse": False,
        "purpose": "synthetic calibration smoke only",
        "analysisRules": {
            "reliability": "completed rows passing divided by completed rows; status coverage is reported separately",
            "length": "mean token length over completed rows",
            "stratification": "caller-supplied prompt-length bucket shared by each raw/readable pair",
            "ranking": "reliability descending, then mean token length ascending; exact metric ties share rank",
            "randomIntersectionNull": "hold raw indicators fixed and permute readable indicators, preserving per-method margins within each stratum and target blocks when supplied",
            "nullInterval": "empirical 2.5th and 97.5th percentiles with linear interpolation",
        },
        "inputRows": len(parsed),
        "frontiers": frontiers,
        "rawReadableContrasts": contrasts,
        "rankings": rankings,
        "discoveryToConfirmationRankReversals": rank_reversals,
        "coverage": coverage,
        "randomIntersectionNulls": random_intersection_nulls,
    })


__all__ = [
    "ANALYSIS_SCHEMA",
    "ROW_SCHEMA",
    "CalibrationAnalysisError",
    "CalibrationRow",
    "analyze_calibration_rows",
    "row_from_canonical",
]
