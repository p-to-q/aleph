"""Append-only sidecars and replay checks for one Stage-1 target run."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .live_mlx import PARAMETERIZED_LIVE_SCHEMA, ParameterizedLiveBindingReceipt
from .manifest import _budget_from_canonical
from .baselines import budget_usage_from_canonical
from .target_runner import TargetRunnerResult


SIDECAR_SCHEMA = "aleph-pilot-a-stage1-receipt-sidecar/0.1.0"
LEGACY_PARAMETERIZED_LIVE_SCHEMA = "aleph-pilot-a-parameterized-live-binding/0.1.0"
LEGACY_BINDING_FIELDS = frozenset({
    "schema", "manifestDigest", "bundleDigest", "targetSetId", "targetSetDigest",
    "targetId", "targetSplit", "targetDigest", "targetMaterialDigest", "methodId",
    "adapterId", "model", "tokenizerDigest", "runtimeDigest",
    "evaluatorProtocolDigest", "promptDigest", "sourceReceiptDigest", "outputDigest",
    "evaluatorReceiptDigest", "ledgerDigestBefore", "ledgerDigestAfter", "status",
    "scientificUse", "countsTowardScientificDenominator", "failureCode",
    "failureDetailDigest", "createdAt",
})
DEFAULT_SEED = "pilot-a-stage1-development-v1"


class Stage1ReceiptError(ValueError):
    """Raised when a Stage-1 sidecar is missing or inconsistent."""


def _write_append_only(path: Path, payload: Mapping[str, Any]) -> None:
    canonical = canonicalize(dict(payload))
    serialized = json.dumps(canonical, indent=2, sort_keys=True) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != serialized:
            raise Stage1ReceiptError(f"append-only sidecar already exists with different content: {path}")
        return
    path.write_text(serialized, encoding="utf-8")


def write_stage1_sidecars(
    output_dir: Path,
    *,
    binding: ParameterizedLiveBindingReceipt,
    result: TargetRunnerResult,
    seed: str = DEFAULT_SEED,
) -> dict[str, Path]:
    """Persist source/output/evaluator payloads without overwriting evidence."""
    if binding.status != "completed" or result.status != "completed":
        raise Stage1ReceiptError("sidecars require a completed binding and target result")
    if binding.scientific_use or binding.to_canonical()["countsTowardScientificDenominator"]:
        raise Stage1ReceiptError("Stage-1 sidecars must remain outside the scientific denominator")
    if not isinstance(seed, str) or not seed:
        raise Stage1ReceiptError("seed must be a non-empty string")
    if result.source_receipt is None or result.output_payload is None or result.evaluator_receipt is None:
        raise Stage1ReceiptError("target result does not retain receipt payloads")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    common = {
        "schema": SIDECAR_SCHEMA,
        "bindingReceiptDigest": binding.digest,
        "targetId": binding.target_id,
        "targetDigest": binding.target_digest,
        "targetMaterialDigest": binding.target_material_digest,
        "targetSetDigest": binding.target_set_digest,
        "phase": binding.target_split,
        "seed": seed,
        "status": binding.status,
        "scientificUse": False,
        "countsTowardScientificDenominator": False,
        "sourceMaterialDigest": binding.target_material_digest,
        "sourceOutputDigest": binding.output_digest,
        "evaluatorProtocolDigest": binding.evaluator_protocol_digest,
    }
    payloads = {
        "source": result.source_receipt,
        "output": result.output_payload,
        "evaluator": result.evaluator_receipt,
    }
    paths: dict[str, Path] = {}
    for kind, payload in payloads.items():
        field = {"source": "sourceReceiptDigest", "output": "outputDigest", "evaluator": "evaluatorReceiptDigest"}[kind]
        payload_digest = digest(dict(payload))
        if payload_digest != getattr(binding, {"source": "source_receipt_digest", "output": "output_digest", "evaluator": "evaluator_receipt_digest"}[kind]):
            raise Stage1ReceiptError(f"{kind} payload digest does not match binding receipt")
        envelope = dict(common)
        envelope.update({"kind": kind, field: payload_digest, "payload": canonicalize(dict(payload))})
        path = output_dir / f"stage1-{kind}-receipt.json"
        _write_append_only(path, envelope)
        paths[kind] = path
    return paths


def replay_stage1_sidecars(output_dir: Path) -> dict[str, Any]:
    """Verify binding and all three sidecars from disk."""
    output_dir = Path(output_dir)
    binding_path = output_dir / "pilot-a-parameterized-binding.json"
    if not binding_path.is_file():
        raise Stage1ReceiptError("missing parameterized binding receipt")
    try:
        binding_payload = json.loads(binding_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise Stage1ReceiptError(f"could not read parameterized binding receipt: {error}") from error
    if not isinstance(binding_payload, Mapping):
        raise Stage1ReceiptError("parameterized binding receipt must be an object")
    if binding_payload.get("schema") == LEGACY_PARAMETERIZED_LIVE_SCHEMA:
        return _replay_legacy_stage1_sidecars(output_dir, binding_payload)
    if binding_payload.get("schema") != PARAMETERIZED_LIVE_SCHEMA:
        raise Stage1ReceiptError("parameterized binding schema mismatch")
    required = ("targetId", "targetDigest", "targetMaterialDigest", "targetSetDigest", "evaluatorProtocolDigest", "outputDigest", "sourceReceiptDigest", "evaluatorReceiptDigest", "declaredBudget", "usage", "status", "scientificUse", "countsTowardScientificDenominator")
    if any(field not in binding_payload for field in required):
        raise Stage1ReceiptError("binding receipt is missing required sidecar identity fields")
    status = binding_payload["status"]
    if status not in ("completed", "blocked", "failed", "unsupported"):
        raise Stage1ReceiptError("binding receipt has unsupported runner status")
    if binding_payload["scientificUse"] or binding_payload["countsTowardScientificDenominator"]:
        raise Stage1ReceiptError("binding receipt is not a non-scientific Stage-1 run")
    try:
        declared_budget = _budget_from_canonical(binding_payload["declaredBudget"], "binding.declaredBudget")
        usage = None if binding_payload["usage"] is None else budget_usage_from_canonical(binding_payload["usage"])
    except (KeyError, ValueError, TypeError) as error:
        raise Stage1ReceiptError(f"binding budget/usage is malformed: {error}") from error
    if status == "completed" and usage is None:
        raise Stage1ReceiptError("completed binding is missing measured usage")
    if status == "completed" and usage is not None and not usage.within(declared_budget):
        raise Stage1ReceiptError("completed binding usage exceeds declared budget")
    try:
        model = binding_payload["model"]
        if not isinstance(model, Mapping):
            raise Stage1ReceiptError("binding model identity is malformed")
        binding = ParameterizedLiveBindingReceipt(
            manifest_digest=binding_payload["manifestDigest"], bundle_digest=binding_payload["bundleDigest"], target_set_id=binding_payload["targetSetId"], target_set_digest=binding_payload["targetSetDigest"], target_id=binding_payload["targetId"], target_split=binding_payload["targetSplit"], target_digest=binding_payload["targetDigest"], target_material_digest=binding_payload["targetMaterialDigest"], method_id=binding_payload["methodId"], adapter_id=binding_payload["adapterId"], model_id=model["id"], model_revision=model["revision"], tokenizer_digest=binding_payload["tokenizerDigest"], runtime_digest=binding_payload["runtimeDigest"], evaluator_protocol_digest=binding_payload["evaluatorProtocolDigest"], prompt_digest=binding_payload["promptDigest"], source_receipt_digest=binding_payload["sourceReceiptDigest"], output_digest=binding_payload["outputDigest"], evaluator_receipt_digest=binding_payload["evaluatorReceiptDigest"], declared_budget=declared_budget, usage=usage, ledger_digest_before=binding_payload["ledgerDigestBefore"], ledger_digest_after=binding_payload["ledgerDigestAfter"], status=binding_payload["status"], scientific_use=binding_payload["scientificUse"], failure_code=binding_payload["failureCode"], failure_detail_digest=binding_payload["failureDetailDigest"], created_at=binding_payload["createdAt"],
        )
    except Stage1ReceiptError:
        raise
    except (KeyError, TypeError, ValueError) as error:
        raise Stage1ReceiptError(f"parameterized binding receipt is malformed: {error}") from error
    if status != "completed":
        sidecars = [output_dir / f"stage1-{kind}-receipt.json" for kind in ("source", "output", "evaluator")]
        if any(path.exists() for path in sidecars):
            raise Stage1ReceiptError("non-completed binding must not have completed sidecars")
        return {"bindingDigest": binding.digest, "targetId": binding.target_id, "sidecars": {}}
    results = {}
    for kind in ("source", "output", "evaluator"):
        path = output_dir / f"stage1-{kind}-receipt.json"
        if not path.is_file():
            raise Stage1ReceiptError(f"missing {kind} sidecar")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise Stage1ReceiptError(f"could not read {kind} sidecar: {error}") from error
        if not isinstance(payload, Mapping):
            raise Stage1ReceiptError(f"{kind} sidecar must be an object")
        if payload.get("schema") != SIDECAR_SCHEMA or payload.get("bindingReceiptDigest") != binding.digest:
            raise Stage1ReceiptError(f"{kind} sidecar binding mismatch")
        if payload.get("targetId") != binding.target_id or payload.get("phase") != binding.target_split:
            raise Stage1ReceiptError(f"{kind} sidecar target/phase mismatch")
        expected_identities = {
            "targetSetDigest": binding.target_set_digest,
            "targetDigest": binding.target_digest,
            "targetMaterialDigest": binding.target_material_digest,
            "evaluatorProtocolDigest": binding.evaluator_protocol_digest,
            "sourceMaterialDigest": binding.target_material_digest,
        }
        for field, expected in expected_identities.items():
            if payload.get(field) != expected:
                raise Stage1ReceiptError(f"{kind} sidecar {field} mismatch")
        if payload.get("scientificUse") is not False or payload.get("countsTowardScientificDenominator") is not False:
            raise Stage1ReceiptError(f"{kind} sidecar scientific flags are unsafe")
        inner = payload.get("payload")
        digest_field = {"source": "sourceReceiptDigest", "output": "outputDigest", "evaluator": "evaluatorReceiptDigest"}[kind]
        binding_digest = {"source": binding.source_receipt_digest, "output": binding.output_digest, "evaluator": binding.evaluator_receipt_digest}[kind]
        if not isinstance(inner, Mapping) or digest(dict(inner)) != payload.get(digest_field):
            raise Stage1ReceiptError(f"{kind} sidecar payload digest mismatch")
        if payload.get(digest_field) != binding_digest:
            raise Stage1ReceiptError(f"{kind} sidecar payload digest does not match binding receipt")
        results[kind] = payload
    rows = results["output"]["payload"].get("sampleTokenRows")
    if not isinstance(rows, list) or len(rows) != usage.decoder_samples:
        raise Stage1ReceiptError("output sample token rows do not match usage decoderSamples")
    input_tokens = output_tokens = 0
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise Stage1ReceiptError(f"output sampleTokenRows[{index}] is malformed")
        in_count, out_count = row.get("inputTokens"), row.get("outputTokens")
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in (in_count, out_count)):
            raise Stage1ReceiptError(f"output sampleTokenRows[{index}] token counts are malformed")
        input_tokens += in_count
        output_tokens += out_count
    if input_tokens != usage.decoder_input_tokens or output_tokens != usage.decoder_output_tokens:
        raise Stage1ReceiptError("output sample token totals disagree with bound usage")
    nested_usage = results["output"]["payload"].get("usage")
    if nested_usage is not None:
        expected_nested = {
            "inputTokens": usage.decoder_input_tokens,
            "outputTokens": usage.decoder_output_tokens,
            "samples": usage.decoder_samples,
        }
        if not isinstance(nested_usage, Mapping) or any(
            isinstance(nested_usage.get(key), bool)
            or not isinstance(nested_usage.get(key), int)
            or nested_usage[key] < 0
            or nested_usage[key] != value
            for key, value in expected_nested.items()
        ):
            raise Stage1ReceiptError("output nested usage disagrees with bound usage")
    return {"bindingDigest": binding.digest, "targetId": binding.target_id, "sidecars": results}


def _replay_legacy_stage1_sidecars(output_dir: Path, binding: Mapping[str, Any]) -> dict[str, Any]:
    """Read completed v0.1 sidecars without applying the newer usage contract.

    This compatibility path is intentionally read-only and only accepts the
    historical completed form. New runs always use the versioned v0.2 binding.
    """
    if set(binding) != LEGACY_BINDING_FIELDS:
        missing = sorted(LEGACY_BINDING_FIELDS - set(binding))
        unknown = sorted(set(binding) - LEGACY_BINDING_FIELDS)
        raise Stage1ReceiptError(f"legacy binding fields differ from v0.1 schema (missing={missing}, unknown={unknown})")
    if binding.get("schema") != LEGACY_PARAMETERIZED_LIVE_SCHEMA:
        raise Stage1ReceiptError("legacy binding schema mismatch")
    if binding["status"] != "completed" or binding["scientificUse"] is not False or binding["countsTowardScientificDenominator"] is not False:
        raise Stage1ReceiptError("legacy binding is not a completed non-scientific Stage-1 run")
    for field in (
        "manifestDigest", "bundleDigest", "targetSetDigest", "targetDigest",
        "targetMaterialDigest", "tokenizerDigest", "runtimeDigest",
        "evaluatorProtocolDigest", "promptDigest", "ledgerDigestBefore",
        "ledgerDigestAfter", "sourceReceiptDigest", "outputDigest",
        "evaluatorReceiptDigest",
    ):
        if not is_digest(binding.get(field)):
            raise Stage1ReceiptError(f"legacy binding has invalid {field}")
    for field in ("targetSetId", "targetId", "targetSplit", "methodId", "adapterId", "createdAt"):
        if not isinstance(binding.get(field), str) or not binding[field]:
            raise Stage1ReceiptError(f"legacy binding has invalid {field}")
    model = binding.get("model")
    if not isinstance(model, Mapping) or any(not isinstance(model.get(field), str) or not model[field] for field in ("id", "revision")):
        raise Stage1ReceiptError("legacy binding model identity is malformed")
    binding_digest = digest(dict(binding))
    results: dict[str, Any] = {}
    for kind in ("source", "output", "evaluator"):
        path = Path(output_dir) / f"stage1-{kind}-receipt.json"
        if not path.is_file():
            raise Stage1ReceiptError(f"missing {kind} sidecar")
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise Stage1ReceiptError(f"could not read {kind} sidecar: {error}") from error
        if not isinstance(envelope, Mapping) or envelope.get("schema") != SIDECAR_SCHEMA or envelope.get("kind") != kind:
            raise Stage1ReceiptError(f"{kind} sidecar schema/kind mismatch")
        if envelope.get("bindingReceiptDigest") != binding_digest:
            raise Stage1ReceiptError(f"{kind} sidecar binding mismatch")
        if envelope.get("targetId") != binding.get("targetId") or envelope.get("phase") != binding.get("targetSplit"):
            raise Stage1ReceiptError(f"{kind} sidecar target/phase mismatch")
        expected_identities = {
            "targetSetDigest": binding.get("targetSetDigest"),
            "targetDigest": binding.get("targetDigest"),
            "targetMaterialDigest": binding.get("targetMaterialDigest"),
            "evaluatorProtocolDigest": binding.get("evaluatorProtocolDigest"),
            "sourceMaterialDigest": binding.get("targetMaterialDigest"),
            "sourceOutputDigest": binding.get("outputDigest"),
        }
        for field, expected in expected_identities.items():
            if envelope.get(field) != expected:
                raise Stage1ReceiptError(f"{kind} sidecar {field} mismatch")
        if envelope.get("scientificUse") is not False or envelope.get("countsTowardScientificDenominator") is not False:
            raise Stage1ReceiptError(f"{kind} sidecar scientific flags are unsafe")
        payload = envelope.get("payload")
        digest_field = {"source": "sourceReceiptDigest", "output": "outputDigest", "evaluator": "evaluatorReceiptDigest"}[kind]
        if not isinstance(payload, Mapping) or digest(dict(payload)) != envelope.get(digest_field):
            raise Stage1ReceiptError(f"{kind} sidecar payload digest mismatch")
        if envelope.get(digest_field) != binding.get(digest_field):
            raise Stage1ReceiptError(f"{kind} sidecar digest differs from legacy binding")
        results[kind] = envelope
    return {"bindingDigest": binding_digest, "targetId": binding["targetId"], "sidecars": results}


RUN_MANIFEST_SCHEMA = "aleph-pilot-a-stage1-development-run/0.2.0"
RUN_MANIFEST_SCHEMA_V1 = "aleph-pilot-a-stage1-development-run/0.1.0"


def derive_stage1_run_summary(output_root: Path) -> dict[str, Any]:
    """Derive run counts and rows from append-only sidecars on disk.

    This is deliberately independent of ``run-manifest.json`` and
    ``summary.json``.  A manifest written before the target loop completes is
    therefore detectable instead of being treated as an empty successful run.
    """
    output_root = Path(output_root).resolve()
    directories = sorted(
        path for path in output_root.iterdir()
        if path.is_dir() and (path / "pilot-a-parameterized-binding.json").is_file()
    )
    rows: list[dict[str, Any]] = []
    identities: dict[str, Any] | None = None
    counts = {"completed": 0, "blocked": 0, "failed": 0, "unsupported": 0}
    evaluator_counts = {"pass": 0, "fail": 0}
    replay_count = 0
    for directory in directories:
        replay = replay_stage1_sidecars(directory)
        replay_count += 1
        binding = json.loads((directory / "pilot-a-parameterized-binding.json").read_text(encoding="utf-8"))
        evaluator = replay["sidecars"].get("evaluator", {}).get("payload")
        status = binding.get("status")
        if status in counts:
            counts[status] += 1
        else:
            raise Stage1ReceiptError(f"unsupported runner status in {directory}: {status!r}")
        evaluator_status = evaluator.get("status") if evaluator is not None else "not_run"
        if evaluator_status in evaluator_counts:
            evaluator_counts[evaluator_status] += 1
        elif evaluator_status != "not_run":
            raise Stage1ReceiptError(f"unsupported evaluator status in {directory}: {evaluator_status!r}")
        if identities is None:
            identities = {
                "bundleDigest": binding["bundleDigest"],
                "manifestDigest": binding["manifestDigest"],
                "targetSetDigest": binding["targetSetDigest"],
                "evaluatorProtocolDigest": binding["evaluatorProtocolDigest"],
                "model": binding["model"]["id"],
                "revision": binding["model"]["revision"],
            }
        else:
            for field in ("bundleDigest", "manifestDigest", "targetSetDigest", "evaluatorProtocolDigest"):
                if binding.get(field) != identities[field]:
                    raise Stage1ReceiptError(f"inconsistent {field} across sidecars")
            if binding.get("model", {}).get("id") != identities["model"] or binding.get("model", {}).get("revision") != identities["revision"]:
                raise Stage1ReceiptError("inconsistent model identity across sidecars")
        rows.append(canonicalize({
            "bindingDigest": replay["bindingDigest"],
            "bindingPath": str((directory / "pilot-a-parameterized-binding.json").resolve()),
            "outputDir": str(directory.resolve()),
            "evaluatorReceiptDigest": binding.get("evaluatorReceiptDigest"),
            "evaluatorReliability": evaluator.get("reliability") if evaluator is not None else None,
            "evaluatorStatus": evaluator_status,
            "failureCode": binding.get("failureCode"),
            "outputDigest": binding.get("outputDigest"),
            "status": status,
            "targetId": binding.get("targetId"),
        }))
    if identities is None:
        raise Stage1ReceiptError(f"no parameterized sidecars found under {output_root}")
    return canonicalize({
        "blocked": counts["blocked"],
        "bundleDigest": identities["bundleDigest"],
        "completed": counts["completed"],
        "evaluatorFail": evaluator_counts["fail"],
        "evaluatorNotRun": sum(1 for row in rows if row["evaluatorStatus"] == "not_run"),
        "evaluatorPass": evaluator_counts["pass"],
        "evaluatorProtocolDigest": identities["evaluatorProtocolDigest"],
        "expectedTargets": len(rows),
        "failed": counts["failed"],
        "manifestDigest": identities["manifestDigest"],
        "model": identities["model"],
        "receiptRoot": str(output_root),
        "revision": identities["revision"],
        "rows": rows,
        "schema": RUN_MANIFEST_SCHEMA,
        "sidecarReplayPass": replay_count,
        "scientificUse": False,
        "countsTowardScientificDenominator": False,
        "targetIds": [row["targetId"] for row in rows],
        "targetSetDigest": identities["targetSetDigest"],
    })


def validate_stage1_run_manifest(manifest_path: Path, *, summary_path: Path | None = None) -> dict[str, Any]:
    """Reject stale or tampered run manifests by replaying every sidecar."""
    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") == RUN_MANIFEST_SCHEMA_V1:
        expected = derive_stage1_run_summary(manifest_path.parent)
        if any(row.get("status") != "completed" for row in expected["rows"]):
            raise Stage1ReceiptError("run manifest schema 0.1.0 only supports completed rows")
        expected = _legacy_run_summary(expected)
    elif manifest.get("schema") == RUN_MANIFEST_SCHEMA:
        expected = derive_stage1_run_summary(manifest_path.parent)
    else:
        raise Stage1ReceiptError("run manifest schema mismatch")
    if manifest.get("receiptRoot") != expected["receiptRoot"]:
        raise Stage1ReceiptError("run manifest receiptRoot does not match its sidecar directory")
    if canonicalize(manifest) != expected:
        raise Stage1ReceiptError("run manifest is stale or inconsistent with replayed sidecars")
    if summary_path is not None:
        summary = json.loads(Path(summary_path).read_text(encoding="utf-8"))
        summary_expected = dict(expected)
        # Historical summary.json omits the manifest-only targetIds index.
        summary_expected.pop("targetIds", None)
        if canonicalize(summary) != canonicalize(summary_expected):
            raise Stage1ReceiptError("run summary is stale or inconsistent with replayed sidecars")
    return expected


def _legacy_run_summary(summary: Mapping[str, Any]) -> dict[str, Any]:
    """Project current replayed rows onto the immutable v0.1 summary shape."""
    legacy = dict(summary)
    legacy["schema"] = RUN_MANIFEST_SCHEMA_V1
    legacy.pop("evaluatorNotRun", None)
    legacy.pop("scientificUse", None)
    legacy.pop("countsTowardScientificDenominator", None)
    legacy.pop("unsupported", None)
    legacy["rows"] = [
        {key: value for key, value in row.items() if key not in {"bindingDigest", "outputDir"}}
        for row in summary["rows"]
    ]
    return canonicalize(legacy)


__all__ = [
    "DEFAULT_SEED",
    "RUN_MANIFEST_SCHEMA",
    "RUN_MANIFEST_SCHEMA_V1",
    "SIDECAR_SCHEMA",
    "Stage1ReceiptError",
    "derive_stage1_run_summary",
    "replay_stage1_sidecars",
    "validate_stage1_run_manifest",
    "write_stage1_sidecars",
]
