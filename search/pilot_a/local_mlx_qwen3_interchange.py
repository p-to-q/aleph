"""Run the synthetic Qwen3 interchange matrix against the pinned local MLX snapshot.

Importing this module does not import MLX. The runner loads only the exact
already-cached snapshot and has no model-download or generation path.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import platform
from pathlib import Path
from typing import Any

from search.engine.canonical import digest, digest_bytes
from search.pilot_a.synthetic_qwen3_interchange import (
    CONTROL_LAYER_INDEX,
    MODEL_ID,
    MODEL_REVISION,
    make_receipt,
    run_matrix,
    verify_receipt,
    write_receipt,
)


class LiveInterchangeError(RuntimeError):
    """Raised when the local pinned runtime cannot safely run the matrix."""


def run_live(snapshot: Path, output: Path) -> dict[str, Any]:
    """Run the fixed screen using an exact local Qwen3 snapshot.

    Existing output or sidecar files are preserved. The API only accepts a
    snapshot path and never resolves a model name through the network.
    """
    from search.engine.adapters import mlx as mlx_adapter

    if (mlx_adapter.PINNED_MODEL, mlx_adapter.PINNED_REVISION) != (MODEL_ID, MODEL_REVISION):
        raise LiveInterchangeError("MLX adapter and matrix model pins differ")
    snapshot = Path(snapshot).expanduser().resolve(strict=True)
    output = Path(output).expanduser()
    sidecar = output.with_suffix(output.suffix + ".sha256")
    if output.exists() or sidecar.exists():
        raise LiveInterchangeError("refusing to replace an existing receipt or raw-file sidecar")
    resolved = mlx_adapter.resolve_pinned_snapshot(snapshot.parent.parent.parent)
    if resolved.resolve() != snapshot or snapshot.name != MODEL_REVISION:
        raise LiveInterchangeError("snapshot path does not resolve to the exact pinned revision")

    mx, mlx_lm = mlx_adapter.require_pinned_runtime()
    import mlx_lm.models.qwen3 as qwen3

    from search.pilot_a.local_mlx_intervention import Qwen3InterventionBackend

    model, tokenizer = mlx_lm.load(str(snapshot))
    layer_count = len(model.model.layers)
    if CONTROL_LAYER_INDEX >= layer_count:
        raise LiveInterchangeError("the frozen control layer is outside the loaded model")
    snapshot_records = mlx_adapter.snapshot_files(snapshot)
    tokenizer_path = snapshot / "tokenizer.json"
    metadata = {
        "backendKind": "mlx_qwen3_live",
        "modelCallMade": True,
        "model": {
            "id": MODEL_ID,
            "revision": MODEL_REVISION,
            "snapshotPath": str(snapshot),
            "snapshotFilesDigest": digest(list(snapshot_records)),
            "layerCount": layer_count,
        },
        "runtime": {
            "mlx": getattr(mx, "__version__", None),
            "mlxLm": getattr(mlx_lm, "__version__", None),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "architecture": platform.machine(),
        },
        "tokenizerDigest": digest_bytes(tokenizer_path.read_bytes()),
        "runnerSourceDigest": digest_bytes(Path(__file__).read_bytes()),
        "matrixSourceDigest": digest_bytes(
            Path(__file__).with_name("synthetic_qwen3_interchange.py").read_bytes()
        ),
        "backendSourceDigest": digest_bytes(
            Path(__file__).with_name("local_mlx_intervention.py").read_bytes()
        ),
        "execution": {
            "startedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
            "generationUsed": False,
            "networkModelResolutionUsed": False,
        },
    }
    backend = Qwen3InterventionBackend(model, mx, qwen3)
    planned, rows = run_matrix(backend, tokenizer)
    receipt = make_receipt(metadata=metadata, planned_rows=planned, rows=rows)
    canonical_digest, raw_digest = write_receipt(receipt, output)
    return {
        "path": str(output),
        "receiptDigest": canonical_digest,
        "rawFileSha256": raw_digest,
        "summary": receipt["summary"],
        "failedRows": [row["rowId"] for row in rows if row["status"] == "failed"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run")
    run_parser.add_argument("--snapshot", type=Path, required=True)
    run_parser.add_argument("--output", type=Path, required=True)
    verify_parser = commands.add_parser("verify")
    verify_parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    if args.command == "verify":
        result = verify_receipt(args.receipt)
    else:
        result = run_live(args.snapshot, args.output)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised as a script
    raise SystemExit(main())
