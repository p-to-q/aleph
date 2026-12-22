"""Bounded multi-model runner for target-blind MLX negative controls.

This runner is deliberately outside the scientific Pilot-A path.  It consumes a
local model manifest, executes the fixed target-blind prompt grid from
``local_mlx_target_blind_control``, and writes one append-only receipt per
model.  The receipts always declare ``scientificUse=false`` and are excluded
from every scientific denominator.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from search.engine.adapters import mlx
from search.engine.canonical import digest
from search.pilot_a.local_mlx_logit_probe import _model_file_identity
GRID_SCHEMA = "aleph-local-mlx-target-blind-grid/0.1.0"


class TargetBlindGridError(ValueError):
    """Raised when a local target-blind model manifest is unsafe or malformed."""


def validate_model_manifest(manifest: Sequence[Mapping[str, Any]]) -> tuple[dict[str, str], ...]:
    """Validate a model manifest without loading model code or making calls."""
    if not manifest:
        raise TargetBlindGridError("model manifest must contain at least one model")
    seen: set[str] = set()
    cleaned: list[dict[str, str]] = []
    for entry in manifest:
        if not isinstance(entry, Mapping):
            raise TargetBlindGridError("each manifest entry must be an object")
        name = entry.get("modelName")
        path = entry.get("modelPath")
        if not isinstance(name, str) or not name.strip():
            raise TargetBlindGridError("modelName must be a non-empty string")
        if name in seen:
            raise TargetBlindGridError(f"duplicate modelName: {name}")
        if not isinstance(path, str) or not path.strip():
            raise TargetBlindGridError(f"modelPath missing for {name}")
        seen.add(name)
        cleaned.append({"modelName": name, "modelPath": path})
    return tuple(cleaned)


def run_grid(
    *,
    manifest: Sequence[Mapping[str, Any]],
    output_dir: Path,
    targets: Sequence[tuple[str, str]],
    max_tokens: int = 16,
) -> dict[str, Any]:
    """Run the fixed target-blind grid and return an aggregate receipt."""
    specs = validate_model_manifest(manifest)
    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens < 1:
        raise TargetBlindGridError("max_tokens must be a positive integer")
    # Import lazily so validation and tests work without MLX.
    import mlx.core as mx
    import mlx.nn as nn
    import mlx_lm
    from search.pilot_a.local_mlx_target_blind_control import run_control

    output_dir.mkdir(parents=True, exist_ok=True)
    receipts: list[dict[str, Any]] = []
    for spec in specs:
        model_path = Path(spec["modelPath"]).expanduser()
        if not model_path.is_dir():
            raise TargetBlindGridError(f"model path does not exist: {model_path}")
        snapshot_files = mlx.snapshot_files(model_path)
        model_bytes, model_hash = _model_file_identity(model_path)
        model, tokenizer = mlx_lm.load(str(model_path))
        runtime = {
            "mlx": getattr(mx, "__version__", None),
            "mlxLm": getattr(mlx_lm, "__version__", None),
            "mode": "target_blind_negative_control_grid",
            "temperature": 0,
            "maxTokens": max_tokens,
            "snapshotFilesDigest": digest(list(snapshot_files)),
            "modelRevision": "local-path-unpinned",
            "tokenizerRevision": "local-path-unpinned",
        }
        artifact = run_control(
            model=model,
            tokenizer=tokenizer,
            mx_module=mx,
            nn_module=nn,
            mlx_lm_module=mlx_lm,
            model_name=spec["modelName"],
            model_path=str(model_path),
            model_file_sha256="sha256:" + model_hash,
            model_file_bytes=model_bytes,
            runtime=runtime,
            targets=targets,
            max_tokens=max_tokens,
        )
        out = output_dir / (spec["modelName"].replace("/", "-").replace(" ", "-") + ".json")
        out.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        receipts.append({"modelName": spec["modelName"], "output": str(out), "receiptSha256": artifact["receiptSha256"]})
    aggregate = {
        "schema": GRID_SCHEMA,
        "scientificUse": False,
        "syntheticOnly": True,
        "countsTowardScientificDenominator": False,
        "purpose": "target-blind negative-control grid; mechanism/calibration only",
        "modelCount": len(receipts),
        "receipts": receipts,
    }
    aggregate["gridSha256"] = digest(aggregate)
    return aggregate


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--max-tokens", type=int, default=16)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if isinstance(manifest, Mapping):
        manifest = manifest.get("models")
    targets = tuple(("synthetic", value) for value in ("42", "17", "red", "blue", "stop", "continue", "north", "south"))
    aggregate = run_grid(manifest=manifest, output_dir=args.output_dir, targets=targets, max_tokens=args.max_tokens)
    (args.output_dir / "grid.json").write_text(json.dumps(aggregate, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_cli())
