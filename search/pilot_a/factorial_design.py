"""Declaration contract for the Pilot-A factor design.

The design is intentionally separate from target material and model results.
It freezes the planned comparison axes so that a later archive cannot silently
drop a source role, coordinate mode, or evaluator criterion.  This module does
not execute predicates, score a model, or create a scientific denominator.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest


FACTORIAL_SCHEMA = "aleph-pilot-a-factorial-design/0.1.0"
SOURCE_ROLES = ("canonical", "paraphrase", "novel", "decoy")
COORDINATE_MODES = ("raw", "readable", "shared")
CRITERION_FAMILIES = ("exact", "semantic")
SPLITS = ("development", "confirmation", "held_out")


class FactorialDesignError(ValueError):
    """Raised when a factorial declaration is malformed or incomplete."""


def _string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise FactorialDesignError(f"{where}: expected a non-empty string")
    return value


def _digest(value: Any, where: str) -> str:
    item = _string(value, where)
    if not is_digest(item):
        raise FactorialDesignError(f"{where}: expected sha256:<64 hex> digest")
    return item


def _enum(value: Any, where: str, choices: tuple[str, ...]) -> str:
    item = _string(value, where)
    if item not in choices:
        raise FactorialDesignError(f"{where}: expected one of {choices!r}")
    return item


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise FactorialDesignError(f"{where}: expected a mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise FactorialDesignError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise FactorialDesignError(f"{where}: missing field(s): {', '.join(missing)}")


@dataclass(frozen=True)
class FactorialUnit:
    """One planned observation cell, without target text or a model result."""

    unit_id: str
    tetrad_id: str
    target_id: str
    target_digest: str
    source_group: str
    source_role: str
    coordinate_mode: str
    criterion_family: str
    split: str
    evaluator_protocol_digest: str
    copy_policy: str

    def __post_init__(self) -> None:
        for name, value in (
            ("unit_id", self.unit_id),
            ("tetrad_id", self.tetrad_id),
            ("target_id", self.target_id),
            ("source_group", self.source_group),
            ("copy_policy", self.copy_policy),
        ):
            _string(value, f"unit.{name}")
        _digest(self.target_digest, "unit.targetDigest")
        _digest(self.evaluator_protocol_digest, "unit.evaluatorProtocolDigest")
        _enum(self.source_role, "unit.sourceRole", SOURCE_ROLES)
        _enum(self.coordinate_mode, "unit.coordinateMode", COORDINATE_MODES)
        _enum(self.criterion_family, "unit.criterionFamily", CRITERION_FAMILIES)
        _enum(self.split, "unit.split", SPLITS)

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "unitId": self.unit_id,
            "tetradId": self.tetrad_id,
            "targetId": self.target_id,
            "targetDigest": self.target_digest,
            "sourceGroup": self.source_group,
            "sourceRole": self.source_role,
            "coordinateMode": self.coordinate_mode,
            "criterionFamily": self.criterion_family,
            "split": self.split,
            "evaluatorProtocolDigest": self.evaluator_protocol_digest,
            "copyPolicy": self.copy_policy,
        })


@dataclass(frozen=True)
class FactorialDesign:
    """A complete declaration of the planned factorial comparison."""

    design_id: str
    version: str
    phase: str
    scientific_use: bool
    units: tuple[FactorialUnit, ...]

    def __post_init__(self) -> None:
        _string(self.design_id, "design.designId")
        _string(self.version, "design.version")
        _enum(self.phase, "design.phase", SPLITS)
        if not isinstance(self.scientific_use, bool):
            raise FactorialDesignError("design.scientificUse: expected a boolean")
        if not self.units:
            raise FactorialDesignError("design.units: expected a non-empty tuple")
        unit_ids = [unit.unit_id for unit in self.units]
        if len(unit_ids) != len(set(unit_ids)):
            raise FactorialDesignError("design.units: duplicate unitId")
        if any(unit.split != self.phase for unit in self.units):
            raise FactorialDesignError("design.units: split must match design.phase")
        cells: set[tuple[str, str, str, str]] = set()
        per_group: dict[str, set[tuple[str, str, str]]] = {}
        for unit in self.units:
            cell = (unit.source_group, unit.source_role, unit.coordinate_mode, unit.criterion_family)
            if cell in cells:
                raise FactorialDesignError("design.units: duplicate factorial cell")
            cells.add(cell)
            per_group.setdefault(unit.source_group, set()).add(
                (unit.source_role, unit.coordinate_mode, unit.criterion_family)
            )
        expected = {
            (role, mode, criterion)
            for role in SOURCE_ROLES
            for mode in COORDINATE_MODES
            for criterion in CRITERION_FAMILIES
        }
        incomplete = sorted(group for group, observed in per_group.items() if observed != expected)
        if incomplete:
            raise FactorialDesignError(
                "design.units: each sourceGroup must contain the full 4x3x2 factorial"
            )

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": FACTORIAL_SCHEMA,
            "designId": self.design_id,
            "version": self.version,
            "phase": self.phase,
            "scientificUse": self.scientific_use,
            "purpose": "factorial comparison declaration only",
            "factors": {
                "sourceRole": list(SOURCE_ROLES),
                "coordinateMode": list(COORDINATE_MODES),
                "criterionFamily": list(CRITERION_FAMILIES),
            },
            "units": [unit.to_canonical() for unit in self.units],
        }
        if include_digest:
            value["designDigest"] = self.digest
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))

    @property
    def source_groups(self) -> tuple[str, ...]:
        return tuple(sorted({unit.source_group for unit in self.units}))


def _unit_from_canonical(value: Any, index: int) -> FactorialUnit:
    where = f"units[{index}]"
    mapping = _mapping(value, where)
    required = (
        "unitId", "tetradId", "targetId", "targetDigest", "sourceGroup",
        "sourceRole", "coordinateMode", "criterionFamily", "split",
        "evaluatorProtocolDigest", "copyPolicy",
    )
    _fields(mapping, required, where)
    unit = FactorialUnit(
        unit_id=_string(mapping["unitId"], f"{where}.unitId"),
        tetrad_id=_string(mapping["tetradId"], f"{where}.tetradId"),
        target_id=_string(mapping["targetId"], f"{where}.targetId"),
        target_digest=_digest(mapping["targetDigest"], f"{where}.targetDigest"),
        source_group=_string(mapping["sourceGroup"], f"{where}.sourceGroup"),
        source_role=_enum(mapping["sourceRole"], f"{where}.sourceRole", SOURCE_ROLES),
        coordinate_mode=_enum(mapping["coordinateMode"], f"{where}.coordinateMode", COORDINATE_MODES),
        criterion_family=_enum(mapping["criterionFamily"], f"{where}.criterionFamily", CRITERION_FAMILIES),
        split=_enum(mapping["split"], f"{where}.split", SPLITS),
        evaluator_protocol_digest=_digest(mapping["evaluatorProtocolDigest"], f"{where}.evaluatorProtocolDigest"),
        copy_policy=_string(mapping["copyPolicy"], f"{where}.copyPolicy"),
    )
    if canonicalize(mapping) != unit.to_canonical():
        raise FactorialDesignError(f"{where}: not in canonical form")
    return unit


def factorial_design_from_canonical(value: Any) -> FactorialDesign:
    mapping = _mapping(value, "design")
    required = ("schema", "designId", "version", "phase", "scientificUse", "purpose", "factors", "units", "designDigest")
    _fields(mapping, required, "design")
    if mapping["schema"] != FACTORIAL_SCHEMA:
        raise FactorialDesignError(f"design.schema: expected {FACTORIAL_SCHEMA!r}")
    if mapping["purpose"] != "factorial comparison declaration only":
        raise FactorialDesignError("design.purpose: unexpected value")
    factors = _mapping(mapping["factors"], "design.factors")
    expected_factors = {
        "sourceRole": list(SOURCE_ROLES),
        "coordinateMode": list(COORDINATE_MODES),
        "criterionFamily": list(CRITERION_FAMILIES),
    }
    if factors != expected_factors:
        raise FactorialDesignError("design.factors: must declare the complete 4x3x2 factor levels")
    if not isinstance(mapping["units"], list) or not mapping["units"]:
        raise FactorialDesignError("design.units: expected a non-empty list")
    design = FactorialDesign(
        design_id=_string(mapping["designId"], "design.designId"),
        version=_string(mapping["version"], "design.version"),
        phase=_enum(mapping["phase"], "design.phase", SPLITS),
        scientific_use=mapping["scientificUse"],
        units=tuple(_unit_from_canonical(item, index) for index, item in enumerate(mapping["units"])),
    )
    if mapping["designDigest"] != design.digest:
        raise FactorialDesignError("design.designDigest: mismatch")
    if canonicalize(mapping) != design.to_canonical():
        raise FactorialDesignError("design: not in canonical form")
    return design

