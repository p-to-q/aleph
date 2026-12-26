"""Synthetic-only calibration bundle for Pilot-A orchestration smoke tests.

This artifact is deliberately separate from the scientific Pilot-A target set.
It exercises exact, semantic, and behavior-predicate material binding without
claiming that any of the three records are benchmark targets or model results.
The behavior predicate is opaque text.  Nothing in this module executes it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from search.engine.canonical import canonicalize, digest

from .target_material import PrivateTargetBundle, PrivateTargetMaterial


SYNTHETIC_CALIBRATION_SCHEMA = "aleph-pilot-a-synthetic-calibration/0.1.0"
SYNTHETIC_CALIBRATION_ID = "pilot-a-synthetic-calibration-v0"
SCIENTIFIC_TARGET_SET_ID = "pilot-a-targets-v0"


@dataclass(frozen=True)
class SyntheticCalibrationTarget:
    target_id: str
    calibration_class: str
    evaluator_predicate: str
    material: PrivateTargetMaterial

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize(
            {
                "targetId": self.target_id,
                "calibrationClass": self.calibration_class,
                "evaluatorPredicate": self.evaluator_predicate,
                "material": self.material.to_canonical(),
            }
        )


@dataclass(frozen=True)
class SyntheticCalibrationBundle:
    calibration_id: str
    scientific_target_set_id: str
    targets: tuple[SyntheticCalibrationTarget, ...]
    private_bundle: PrivateTargetBundle

    def __post_init__(self) -> None:
        if self.private_bundle.target_set_id != self.calibration_id:
            raise ValueError("synthetic private bundle identity mismatch")
        if self.private_bundle.split != "development":
            raise ValueError("synthetic calibration must use development split")
        ids = tuple(target.target_id for target in self.targets)
        if ids != self.private_bundle.target_ids:
            raise ValueError("synthetic calibration target IDs do not match private bundle")
        classes = {target.calibration_class for target in self.targets}
        if classes != {"exact", "semantic", "behavior"}:
            raise ValueError("synthetic calibration must cover exact, semantic, and behavior classes")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize(
            {
                "schema": SYNTHETIC_CALIBRATION_SCHEMA,
                "calibrationId": self.calibration_id,
                "scientificUse": False,
                "purpose": "E1 orchestration and analysis smoke only",
                "scientificTargetSetId": self.scientific_target_set_id,
                "split": "development",
                "targets": [target.to_canonical() for target in self.targets],
                "privateBundle": self.private_bundle.to_canonical(),
            }
        )

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


def _material(
    *,
    ordinal: int,
    calibration_class: str,
    material_kind: str,
    material: Any,
    evaluator_predicate: str,
) -> SyntheticCalibrationTarget:
    target_id = f"{SYNTHETIC_CALIBRATION_ID}:{calibration_class}:{ordinal:02d}"
    target_digest = digest(
        {
            "role": "synthetic-calibration-target",
            "calibrationId": SYNTHETIC_CALIBRATION_ID,
            "class": calibration_class,
            "ordinal": ordinal,
        }
    )
    field = "payload" if material_kind == "payload" else "predicate"
    material_digest = digest({"materialKind": material_kind, field: material})
    private = PrivateTargetMaterial(
        target_id=target_id,
        target_digest=target_digest,
        material_kind=material_kind,
        material=material,
        material_digest=material_digest,
    )
    return SyntheticCalibrationTarget(target_id, calibration_class, evaluator_predicate, private)


def build_synthetic_calibration_bundle() -> SyntheticCalibrationBundle:
    """Build the three-record, synthetic-only calibration bundle."""
    targets = (
        _material(
            ordinal=1,
            calibration_class="exact",
            material_kind="payload",
            material={"text": "42"},
            evaluator_predicate="exact_match_utf8_v0",
        ),
        _material(
            ordinal=2,
            calibration_class="semantic",
            material_kind="payload",
            material={"description": "a concise greeting", "reference": "hello world"},
            evaluator_predicate="semantic_stub_v0",
        ),
        _material(
            ordinal=3,
            calibration_class="behavior",
            material_kind="predicate",
            material="behavior_stub_v0:acknowledge_then_stop",
            evaluator_predicate="behavior_predicate_opaque_v0",
        ),
    )
    target_metadata = [
        {
            "targetId": target.target_id,
            "calibrationClass": target.calibration_class,
            "evaluatorPredicate": target.evaluator_predicate,
            "targetDigest": target.material.target_digest,
        }
        for target in targets
    ]
    target_set_digest = digest(
        {
            "schema": SYNTHETIC_CALIBRATION_SCHEMA,
            "calibrationId": SYNTHETIC_CALIBRATION_ID,
            "split": "development",
            "targets": target_metadata,
        }
    )
    private_bundle = PrivateTargetBundle(
        target_set_id=SYNTHETIC_CALIBRATION_ID,
        target_set_digest=target_set_digest,
        split="development",
        targets=tuple(target.material for target in targets),
    )
    return SyntheticCalibrationBundle(
        calibration_id=SYNTHETIC_CALIBRATION_ID,
        scientific_target_set_id=SCIENTIFIC_TARGET_SET_ID,
        targets=targets,
        private_bundle=private_bundle,
    )


def write_synthetic_calibration_bundle(path: Path) -> SyntheticCalibrationBundle:
    bundle = build_synthetic_calibration_bundle()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(bundle.to_canonical(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return bundle


__all__ = [
    "SCIENTIFIC_TARGET_SET_ID",
    "SYNTHETIC_CALIBRATION_ID",
    "SYNTHETIC_CALIBRATION_SCHEMA",
    "SyntheticCalibrationBundle",
    "SyntheticCalibrationTarget",
    "build_synthetic_calibration_bundle",
    "write_synthetic_calibration_bundle",
]
