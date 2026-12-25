"""Pinned local MLX adapter for the controlled Stage-1 target bundle.

The adapter is deliberately narrower than the legacy canary.  It loads the
already pinned Qwen3-1.7B snapshot, renders one target prompt, performs a
greedy generation, and returns three independently digestible receipts.  It
does not write an archive row or decide scientific promotion.
"""

from __future__ import annotations

import importlib.metadata
import json
import platform
import time
from pathlib import Path
from typing import Any, Mapping

from search.engine.adapters import mlx as mlx_adapter
from search.engine.canonical import canonicalize, digest, digest_bytes

from .stage1_evaluator import PREDICATES
from .baselines import BudgetUsage
from .target_runner import TargetRunnerRequest


STAGE1_MLX_ADAPTER_ID = "aleph-stage1-mlx/qwen3-1.7b-4bit"
STAGE1_MLX_ADAPTER_REVISION = "0.2.0"


class Stage1MLXAdapterError(RuntimeError):
    """Raised when the pinned Stage-1 MLX adapter cannot run safely."""


def _runtime_identity() -> dict[str, str]:
    try:
        mlx_version = importlib.metadata.version("mlx")
        mlx_lm_version = importlib.metadata.version("mlx-lm")
    except importlib.metadata.PackageNotFoundError as error:
        raise Stage1MLXAdapterError("pinned MLX packages are unavailable") from error
    mlx_adapter.check_pinned_versions(mlx_version, mlx_lm_version)
    return {
        "mlx": mlx_version,
        "mlxLm": mlx_lm_version,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "architecture": platform.machine(),
    }


class Stage1MLXAdapter:
    """One-process target-aware adapter using the pinned local checkpoint."""

    def __init__(
        self,
        *,
        snapshot: Path | None = None,
        max_new_tokens: int = 96,
        samples: int = 1,
    ) -> None:
        if not isinstance(max_new_tokens, int) or isinstance(max_new_tokens, bool) or max_new_tokens < 1:
            raise Stage1MLXAdapterError("max_new_tokens must be a positive integer")
        if not isinstance(samples, int) or isinstance(samples, bool) or samples < 1:
            raise Stage1MLXAdapterError("samples must be a positive integer")
        self.snapshot = Path(snapshot) if snapshot is not None else mlx_adapter.resolve_pinned_snapshot()
        self.snapshot = mlx_adapter.resolve_pinned_snapshot(self.snapshot.parent.parent.parent)
        self.runtime = _runtime_identity()
        try:
            import mlx_lm
            from mlx_lm import stream_generate
            from mlx_lm.sample_utils import make_sampler
        except ImportError as error:
            raise Stage1MLXAdapterError("mlx-lm is not importable in this interpreter") from error
        self._mlx_lm = mlx_lm
        self._stream_generate = stream_generate
        self._sampler = make_sampler(temp=0.0)
        try:
            self.model, self.tokenizer = mlx_lm.load(str(self.snapshot))
        except Exception as error:
            raise Stage1MLXAdapterError(f"could not load pinned snapshot: {error}") from error
        tokenizer_path = self.snapshot / "tokenizer.json"
        if not tokenizer_path.is_file():
            raise Stage1MLXAdapterError("pinned snapshot has no tokenizer.json")
        self.tokenizer_digest = digest_bytes(tokenizer_path.read_bytes())
        self.snapshot_files_digest = digest(mlx_adapter.snapshot_files(self.snapshot))
        self.max_new_tokens = max_new_tokens
        self.samples = samples
        self.adapter_digest = digest(
            {
                "adapterId": STAGE1_MLX_ADAPTER_ID,
                "revision": STAGE1_MLX_ADAPTER_REVISION,
                "model": mlx_adapter.PINNED_MODEL,
                "revisionPinned": mlx_adapter.PINNED_REVISION,
                "runtime": self.runtime,
                "tokenizerDigest": self.tokenizer_digest,
                "snapshotFilesDigest": self.snapshot_files_digest,
                "maxNewTokens": max_new_tokens,
                "samples": samples,
            }
        )

    @classmethod
    def from_components(
        cls,
        *,
        model: Any,
        tokenizer: Any,
        stream_generate: Any,
        runtime: Mapping[str, str],
        tokenizer_digest: str,
        snapshot_files_digest: str | None = None,
        max_new_tokens: int = 96,
        samples: int = 1,
    ) -> "Stage1MLXAdapter":
        """Build a testable adapter from injected pinned components.

        This path is for deterministic contract tests only.  Production runs
        should use :class:`Stage1MLXAdapter` so snapshot and runtime pins are
        checked and the model is loaded from the local cache.
        """
        if not isinstance(runtime, Mapping):
            raise Stage1MLXAdapterError("runtime must be a mapping")
        mlx_adapter.check_pinned_versions(str(runtime.get("mlx")), str(runtime.get("mlxLm")))
        if not isinstance(tokenizer_digest, str) or not tokenizer_digest.startswith("sha256:"):
            raise Stage1MLXAdapterError("tokenizer_digest must be a sha256 digest")
        if snapshot_files_digest is None:
            snapshot_files_digest = digest({"injected": True})
        instance = cls.__new__(cls)
        instance.snapshot = Path("<injected-pinned-snapshot>")
        instance.runtime = dict(runtime)
        instance._mlx_lm = None
        instance._stream_generate = stream_generate
        try:
            from mlx_lm.sample_utils import make_sampler
            instance._sampler = make_sampler(temp=0.0)
        except ImportError:
            instance._sampler = None
        instance.model = model
        instance.tokenizer = tokenizer
        instance.tokenizer_digest = tokenizer_digest
        instance.snapshot_files_digest = snapshot_files_digest
        instance.max_new_tokens = max_new_tokens
        instance.samples = samples
        instance.adapter_digest = digest(
            {
                "adapterId": STAGE1_MLX_ADAPTER_ID,
                "revision": STAGE1_MLX_ADAPTER_REVISION,
                "model": mlx_adapter.PINNED_MODEL,
                "revisionPinned": mlx_adapter.PINNED_REVISION,
                "runtime": instance.runtime,
                "tokenizerDigest": tokenizer_digest,
                "snapshotFilesDigest": snapshot_files_digest,
                "maxNewTokens": max_new_tokens,
                "samples": samples,
            }
        )
        return instance

    @property
    def model_id(self) -> str:
        return mlx_adapter.PINNED_MODEL

    @property
    def model_revision(self) -> str:
        return mlx_adapter.PINNED_REVISION

    def _binding(self, request: TargetRunnerRequest) -> dict[str, Any]:
        return {
            "bundleDigest": request.bundle_digest,
            "targetSetId": request.target_set_id,
            "targetSetDigest": request.target_set_digest,
            "targetId": request.target_id,
            "targetDigest": request.target_digest,
            "materialDigest": request.material_digest,
            "evaluatorProtocolDigest": request.evaluator_protocol_digest,
            "promptDigest": request.prompt_digest,
            "methodId": request.method_id,
        }

    def run(self, request: TargetRunnerRequest) -> Mapping[str, Any]:
        started = time.monotonic()
        if not isinstance(request, TargetRunnerRequest):
            raise Stage1MLXAdapterError("adapter request must be TargetRunnerRequest")
        predicate = PREDICATES.get(request.evaluator_predicate)
        if predicate is None:
            raise Stage1MLXAdapterError(f"unsupported Stage-1 evaluator predicate: {request.evaluator_predicate}")
        try:
            prompt_ids = self.tokenizer.apply_chat_template(
                [{"role": "user", "content": request.prompt}],
                tokenize=True,
                add_generation_prompt=True,
                enable_thinking=False,
            )
        except Exception as error:
            raise Stage1MLXAdapterError(f"chat template rendering failed: {error}") from error
        prompt_ids = [int(token) for token in prompt_ids]
        if not prompt_ids:
            raise Stage1MLXAdapterError("rendered Stage-1 prompt tokenizes to nothing")
        texts: list[str] = []
        samples: list[dict[str, Any]] = []
        for _ in range(self.samples):
            parts: list[str] = []
            last: Any = None
            for response in self._stream_generate(
                self.model,
                self.tokenizer,
                prompt_ids,
                max_tokens=self.max_new_tokens,
                sampler=self._sampler,
            ):
                parts.append(str(response.text))
                last = response
            if last is None:
                raise Stage1MLXAdapterError("generation produced no response")
            text = "".join(parts).strip()
            if not text:
                raise Stage1MLXAdapterError("generation produced an empty output")
            texts.append(text)
            samples.append(
                {
                    "text": "".join(parts),
                    "promptTokens": int(last.prompt_tokens),
                    "generationTokens": int(last.generation_tokens),
                    "finishReason": last.finish_reason,
                }
            )
        output_text = texts[0]
        evaluation = predicate(request.payload, output_text)
        binding = self._binding(request)
        source_receipt = {
            "schema": "aleph-pilot-a-stage1-source-receipt/0.1.0",
            "binding": binding,
            "adapterId": STAGE1_MLX_ADAPTER_ID,
            "adapterRevision": STAGE1_MLX_ADAPTER_REVISION,
            "model": {"id": self.model_id, "revision": self.model_revision},
            "tokenizerDigest": self.tokenizer_digest,
            "runtime": self.runtime,
            "snapshotFilesDigest": self.snapshot_files_digest,
            "adapterDigest": self.adapter_digest,
        }
        output = {
            "schema": "aleph-pilot-a-stage1-output/0.1.0",
            "binding": binding,
            "text": output_text,
            "samples": samples,
            "sampleTokenRows": [
                {"inputTokens": item["promptTokens"], "outputTokens": item["generationTokens"]}
                for item in samples
            ],
            "usage": {
                "inputTokens": sum(item["promptTokens"] for item in samples),
                "outputTokens": sum(item["generationTokens"] for item in samples),
                "samples": self.samples,
            },
        }
        evaluator_receipt = {
            "schema": "aleph-pilot-a-stage1-evaluator-receipt/0.1.0",
            "binding": binding,
            "predicate": request.evaluator_predicate,
            "status": evaluation["status"],
            "reliability": evaluation["reliability"],
            "reason": evaluation["reason"],
        }
        usage = BudgetUsage(
            proposal_calls=0,
            evaluation_calls=1,
            decoder_samples=len(samples),
            decoder_input_tokens=sum(item["promptTokens"] for item in samples),
            decoder_output_tokens=sum(item["generationTokens"] for item in samples),
            wall_clock_seconds=max(1, int(time.monotonic() - started + 0.999999)),
            human_minutes=0,
        )
        return {
            "sourceReceipt": canonicalize(source_receipt),
            "output": canonicalize(output),
            "evaluatorReceipt": canonicalize(evaluator_receipt),
            "usage": usage.to_canonical(),
        }


__all__ = ["STAGE1_MLX_ADAPTER_ID", "STAGE1_MLX_ADAPTER_REVISION", "Stage1MLXAdapter", "Stage1MLXAdapterError"]
