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
GRID_SCHEMA = "aleph-local-mlx-target-blind-grid/0.3.0"
LEGACY_GRID_SCHEMA_V1 = "aleph-local-mlx-target-blind-grid/0.1.0"
LEGACY_GRID_SCHEMA_V2 = "aleph-local-mlx-target-blind-grid/0.2.0"
GRID_PRODUCER_SOURCE_FILES = (
    "search/pilot_a/local_mlx_target_blind_grid.py",
    "search/pilot_a/local_mlx_target_blind_control.py",
    "search/pilot_a/local_mlx_logit_probe.py",
    "search/engine/adapters/mlx.py",
    "search/engine/canonical.py",
)


class TargetBlindGridError(ValueError):
    """Raised when a local target-blind model manifest is unsafe or malformed."""


def verify_grid_receipts(
    aggregate: Mapping[str, Any],
    *,
    receipts_dir: Path,
    repository_root: Path,
    expected_model_names: Sequence[str],
    expected_prompts: Sequence[str],
    expected_targets: Sequence[str],
) -> tuple[dict[str, Any], ...]:
    """Verify aggregate-to-file bindings and the complete target/prompt grid.

    Schema 0.1 artifacts are accepted as immutable historical receipts. New
    schema 0.2 receipts must also bind the current producer source files.
    """
    if not isinstance(aggregate, Mapping):
        raise TargetBlindGridError("grid aggregate must be an object")
    grid_schema = aggregate.get("schema")
    if grid_schema not in {LEGACY_GRID_SCHEMA_V1, LEGACY_GRID_SCHEMA_V2, GRID_SCHEMA}:
        raise TargetBlindGridError("unsupported grid aggregate schema")
    if aggregate.get("gridSha256") != digest(
        {key: value for key, value in aggregate.items() if key != "gridSha256"}
    ):
        raise TargetBlindGridError("grid aggregate digest mismatch")
    if aggregate.get("scientificUse") is not False:
        raise TargetBlindGridError("grid aggregate must declare scientificUse=false")
    if aggregate.get("syntheticOnly") is not True:
        raise TargetBlindGridError("grid aggregate must declare syntheticOnly=true")
    if aggregate.get("countsTowardScientificDenominator") is not False:
        raise TargetBlindGridError("grid aggregate must be excluded from scientific denominator")

    expected_names = tuple(expected_model_names)
    prompts = tuple(expected_prompts)
    targets = tuple(expected_targets)
    if not expected_names or len(set(expected_names)) != len(expected_names):
        raise TargetBlindGridError("expected model names must be non-empty and unique")
    if not prompts or len(set(prompts)) != len(prompts):
        raise TargetBlindGridError("expected prompts must be non-empty and unique")
    if not targets or len(set(targets)) != len(targets):
        raise TargetBlindGridError("expected targets must be non-empty and unique")
    entries = aggregate.get("receipts")
    model_count = aggregate.get("modelCount")
    if not isinstance(entries, list) or type(model_count) is not int:
        raise TargetBlindGridError("grid aggregate receipts and modelCount are malformed")
    if model_count != len(expected_names) or len(entries) != model_count:
        raise TargetBlindGridError("grid aggregate does not contain the exact model set")

    root = Path(repository_root).resolve(strict=True)
    receipt_root = Path(receipts_dir).resolve(strict=True)
    if not receipt_root.is_dir():
        raise TargetBlindGridError("receipt directory is not a directory")
    seen_names: set[str] = set()
    seen_paths: set[Path] = set()
    verified: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise TargetBlindGridError("each aggregate receipt entry must be an object")
        model_name = entry.get("modelName")
        output = entry.get("output")
        if not isinstance(model_name, str) or model_name not in expected_names:
            raise TargetBlindGridError("aggregate entry has an unexpected modelName")
        if model_name in seen_names:
            raise TargetBlindGridError(f"duplicate aggregate modelName: {model_name}")
        if not isinstance(output, str) or not output:
            raise TargetBlindGridError(f"aggregate receipt path missing for {model_name}")
        path = Path(output)
        if not path.is_absolute():
            path = root / path
        try:
            resolved_path = path.resolve(strict=True)
        except OSError as error:
            raise TargetBlindGridError(f"receipt file is missing for {model_name}: {output}") from error
        if not resolved_path.is_file() or not resolved_path.is_relative_to(receipt_root):
            raise TargetBlindGridError(f"receipt path is outside the declared receipt directory for {model_name}")
        if resolved_path in seen_paths:
            raise TargetBlindGridError("aggregate entries point to the same receipt file")
        try:
            artifact = json.loads(resolved_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise TargetBlindGridError(f"receipt file cannot be read for {model_name}") from error
        if not isinstance(artifact, Mapping):
            raise TargetBlindGridError(f"receipt must be an object for {model_name}")
        artifact_schema = artifact.get("schema")
        expected_receipt_schema = {
            LEGACY_GRID_SCHEMA_V1: "aleph-local-mlx-target-blind-control/0.1.0",
            LEGACY_GRID_SCHEMA_V2: "aleph-local-mlx-target-blind-control/0.2.0",
            GRID_SCHEMA: "aleph-local-mlx-target-blind-control/0.3.0",
        }[grid_schema]
        if artifact_schema != expected_receipt_schema:
            raise TargetBlindGridError(f"receipt schema mismatch for {model_name}")
        receipt_digest = artifact.get("receiptSha256")
        if receipt_digest != digest(
            {key: value for key, value in artifact.items() if key != "receiptSha256"}
        ):
            raise TargetBlindGridError(f"receipt self-digest mismatch for {model_name}")
        if entry.get("receiptSha256") != receipt_digest:
            raise TargetBlindGridError(f"aggregate receipt digest mismatch for {model_name}")
        if artifact.get("modelName") != model_name:
            raise TargetBlindGridError(f"receipt modelName mismatch for {model_name}")
        if artifact.get("scientificUse") is not False or artifact.get("syntheticOnly") is not True:
            raise TargetBlindGridError(f"receipt scientific-use boundary mismatch for {model_name}")
        if artifact.get("countsTowardScientificDenominator") is not False:
            raise TargetBlindGridError(f"receipt denominator boundary mismatch for {model_name}")

        design = artifact.get("design")
        rows = artifact.get("rows")
        if not isinstance(design, Mapping) or not isinstance(rows, list):
            raise TargetBlindGridError(f"receipt design or rows are malformed for {model_name}")
        if design.get("candidatePrompts") != list(prompts):
            raise TargetBlindGridError(f"receipt prompt set mismatch for {model_name}")
        if (
            design.get("candidatePromptCount") != len(prompts)
            or design.get("targetCount") != len(targets)
            or design.get("rowCount") != len(prompts) * len(targets)
            or len(rows) != len(prompts) * len(targets)
        ):
            raise TargetBlindGridError(f"receipt row counts do not match the declared grid for {model_name}")
        pairs: set[tuple[str, str]] = set()
        generation_invocation_count = 0
        for row in rows:
            if not isinstance(row, Mapping):
                raise TargetBlindGridError(f"receipt row is malformed for {model_name}")
            target = row.get("target")
            prompt = row.get("candidatePrompt")
            if not isinstance(target, str) or not isinstance(prompt, str):
                raise TargetBlindGridError(f"receipt row target/prompt is malformed for {model_name}")
            pair = (target, prompt)
            if pair in pairs:
                raise TargetBlindGridError(f"duplicate target/prompt pair for {model_name}")
            if target not in targets or prompt not in prompts:
                raise TargetBlindGridError(f"unexpected target/prompt pair for {model_name}")
            if row.get("promptTargetVisibility") != "target-blind":
                raise TargetBlindGridError(f"receipt row is not declared target-blind for {model_name}")
            if any(value.lower() in prompt.lower() for value in targets):
                raise TargetBlindGridError(f"receipt prompt contains a declared target for {model_name}")
            if row.get("status") not in {"completed", "failed"}:
                raise TargetBlindGridError(f"receipt row has an unsupported status for {model_name}")
            if grid_schema in {LEGACY_GRID_SCHEMA_V2, GRID_SCHEMA}:
                attempted = row.get("generationAttempted")
                if type(attempted) is not bool:
                    raise TargetBlindGridError(f"receipt row generationAttempted is malformed for {model_name}")
                generation_invocation_count += int(attempted)
                if row["status"] == "completed" and (
                    attempted is not True or not isinstance(row.get("generatedText"), str)
                ):
                    raise TargetBlindGridError(f"completed receipt row lacks generation output for {model_name}")
                if row["status"] == "failed" and not isinstance(row.get("failure"), Mapping):
                    raise TargetBlindGridError(f"failed receipt row lacks typed failure for {model_name}")
            pairs.add(pair)
        expected_pairs = {(target, prompt) for target in targets for prompt in prompts}
        if pairs != expected_pairs:
            raise TargetBlindGridError(f"receipt does not cover the exact target/prompt grid for {model_name}")

        if grid_schema == GRID_SCHEMA:
            if (
                design.get("uniqueGenerationInputCount") != len(prompts)
                or design.get("generationInvocationCount") != generation_invocation_count
                or design.get("rowUnit") != "target-prompt scoring pair; generation is invoked once per row"
            ):
                raise TargetBlindGridError(f"receipt generation-unit metadata mismatch for {model_name}")
            from search.pilot_a.local_mlx_target_blind_control import producer_source_identity

            expected_source = producer_source_identity(GRID_PRODUCER_SOURCE_FILES)
            if artifact.get("producerSource") != expected_source:
                raise TargetBlindGridError(f"producer source identity mismatch for {model_name}")
        if grid_schema == GRID_SCHEMA:
            from search.pilot_a.local_mlx_logit_probe import (
                GENERATION_PROMPT_TOKENIZATION, TARGET_CONTINUATION_ENCODING,
            )
            if design.get("promptTokenization") != GENERATION_PROMPT_TOKENIZATION:
                raise TargetBlindGridError(f"prompt tokenization policy mismatch for {model_name}")
            if design.get("targetContinuationEncoding") != TARGET_CONTINUATION_ENCODING:
                raise TargetBlindGridError(f"target continuation policy mismatch for {model_name}")
            if design.get("outputTextTokenization") != "tokenizer.encode(generatedText, add_special_tokens=False)":
                raise TargetBlindGridError(f"generated-text tokenization policy mismatch for {model_name}")
        seen_names.add(model_name)
        seen_paths.add(resolved_path)
        verified.append(dict(artifact))

    if seen_names != set(expected_names):
        raise TargetBlindGridError("grid aggregate is missing an expected model receipt")
    return tuple(verified)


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
    from search.pilot_a.local_mlx_target_blind_control import (
        GENERIC_CANDIDATE_PROMPTS,
        producer_source_identity,
        run_control,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    source_identity = producer_source_identity(GRID_PRODUCER_SOURCE_FILES)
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
            producer_source=source_identity,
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
    verify_grid_receipts(
        aggregate,
        receipts_dir=output_dir,
        repository_root=Path.cwd(),
        expected_model_names=[spec["modelName"] for spec in specs],
        expected_prompts=GENERIC_CANDIDATE_PROMPTS,
        expected_targets=[target for _, target in targets],
    )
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
