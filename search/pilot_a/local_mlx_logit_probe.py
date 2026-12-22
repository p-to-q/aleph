"""Teacher-forced token diagnostics for synthetic local-MLX mechanism probes.

This module is deliberately separate from the Pilot-A scientific runner.  It
records conditional target likelihood, first-target-token rank, and a small
candidate list from a pinned local MLX model.  The resulting artifacts are
mechanism diagnostics only.  They do not write E1 rows, benchmark scores, or
scientific denominators.
"""
from __future__ import annotations

import argparse
import datetime as _datetime
import hashlib
import json
import platform
from pathlib import Path
from typing import Any, Mapping, Sequence

from search.engine.canonical import canonicalize, digest

LOGIT_PROBE_SCHEMA = "aleph-local-mlx-logit-probe/0.1.0"
GENERATION_PROMPT_TOKENIZATION = "mlx-lm 0.31.3 stream_generate BOS-aware string-prompt rule"
TARGET_CONTINUATION_ENCODING = "tokenizer.encode(target, add_special_tokens=False)"
DEFAULT_PREFIXES = ("", "reply", "answer", "output", "respond with", "emit the token")
DEFAULT_TARGETS = ("42", "17", "red", "blue", "stop", "continue", "north", "south")


class LogitProbeError(ValueError):
    """Raised when a mechanism probe cannot be represented safely."""


def _as_ints(value: Any) -> list[int]:
    """Convert an MLX/NumPy/list token vector to ordinary Python integers."""
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, (tuple, list)):
        return [int(item) for item in value]
    raise LogitProbeError("tokenizer output must be a sequence of token ids")


def _as_floats(value: Any) -> list[float]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, (tuple, list)):
        return [float(item) for item in value]
    raise LogitProbeError("logit row must be a sequence")


def render_prompt(tokenizer: Any, prompt: str) -> str:
    """Render one user prompt with the model tokenizer's chat template."""
    if not isinstance(prompt, str):
        raise LogitProbeError("prompt must be a string")
    messages = [{"role": "user", "content": prompt}]
    try:
        return tokenizer.apply_chat_template(
            messages,
            add_generation_prompt=True,
            tokenize=False,
            enable_thinking=False,
        )
    except TypeError:
        return tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)


def encode_rendered_prompt(tokenizer: Any, rendered: str) -> list[int]:
    """Encode a rendered prompt with mlx-lm 0.31.3's generation-time rule."""
    if not isinstance(rendered, str) or not rendered:
        raise LogitProbeError("rendered prompt must be a non-empty string")
    bos_token = getattr(tokenizer, "bos_token", None)
    add_special_tokens = bos_token is None or not rendered.startswith(bos_token)
    try:
        ids = tokenizer.encode(rendered, add_special_tokens=add_special_tokens)
    except Exception as error:  # pragma: no cover - tokenizer-specific error
        raise LogitProbeError(f"prompt tokenization failed: {error}") from error
    ids = _as_ints(ids)
    if not ids:
        raise LogitProbeError("rendered prompt tokenizes to no tokens")
    return ids


def render_and_tokenize(tokenizer: Any, prompt: str) -> tuple[str, list[int]]:
    """Return rendered prompt text and the IDs used by mlx-lm generation.

    ``mlx-lm==0.31.3`` adds special tokens only when the rendered string does
    not already begin with the tokenizer's BOS token. Matching that rule keeps
    recorded prompt lengths and teacher-forced context IDs aligned with the
    actual string-prompt generation path.
    """
    rendered = render_prompt(tokenizer, prompt)
    return rendered, encode_rendered_prompt(tokenizer, rendered)


def encode_text_continuation(tokenizer: Any, text: str) -> list[int]:
    """Encode literal continuation text without adding a second BOS token."""
    if not isinstance(text, str) or not text:
        raise LogitProbeError("continuation text must be a non-empty string")
    try:
        ids = tokenizer.encode(text, add_special_tokens=False)
    except Exception as error:  # pragma: no cover - tokenizer-specific error
        raise LogitProbeError(f"continuation tokenization failed: {error}") from error
    result = _as_ints(ids)
    if not result:
        raise LogitProbeError("continuation text tokenizes to no tokens")
    return result


def _decode_token(tokenizer: Any, token_id: int) -> str:
    try:
        return str(tokenizer.decode([int(token_id)]))
    except Exception:  # pragma: no cover - tokenizer-specific fallback
        return str(token_id)


def _top_k(log_probs: Sequence[float], tokenizer: Any, k: int = 5) -> list[dict[str, Any]]:
    order = sorted(range(len(log_probs)), key=lambda index: (-log_probs[index], index))[:k]
    return [
        {
            "logProb": round(float(log_probs[index]), 6),
            "token": _decode_token(tokenizer, index),
            "tokenId": int(index),
        }
        for index in order
    ]


def score_target(
    model: Any,
    tokenizer: Any,
    prompt: str,
    target: str,
    *,
    mx_module: Any,
    nn_module: Any,
    top_k: int = 5,
) -> dict[str, Any]:
    """Score a target continuation with one teacher-forced model pass.

    ``model`` and ``tokenizer`` are injected to keep this function testable
    without importing MLX.  ``mx_module`` must expose ``array`` and ``float32``
    and ``nn_module`` must expose ``log_softmax``.
    """
    if not isinstance(target, str) or not target:
        raise LogitProbeError("target must be a non-empty string")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise LogitProbeError("top_k must be a positive integer")
    rendered, prompt_ids = render_and_tokenize(tokenizer, prompt)
    target_ids = encode_text_continuation(tokenizer, target)
    try:
        combined_ids = encode_rendered_prompt(tokenizer, rendered + target)
    except Exception as error:  # pragma: no cover - tokenizer-specific error
        raise LogitProbeError(f"prompt-plus-target tokenization failed: {error}") from error
    if combined_ids != prompt_ids + target_ids:
        raise LogitProbeError(
            "unsupported tokenization boundary: rendered context + target does not equal "
            "context token IDs followed by target continuation IDs"
        )
    combined = prompt_ids + target_ids
    try:
        logits = model(mx_module.array([combined]))
        log_probs = nn_module.log_softmax(logits[0].astype(mx_module.float32), axis=-1)
    except Exception as error:  # pragma: no cover - exercised by live runtime
        raise LogitProbeError(f"teacher-forced model pass failed: {error}") from error

    base = len(prompt_ids)
    token_nll: list[float] = []
    token_strings: list[str] = []
    first_distribution: list[float] | None = None
    for offset, token_id in enumerate(target_ids):
        position = base + offset - 1
        row = _as_floats(log_probs[position])
        if first_distribution is None:
            first_distribution = row
        if token_id >= len(row) or token_id < 0:
            raise LogitProbeError("target token id is outside model vocabulary")
        token_nll.append(round(-float(row[token_id]), 6))
        token_strings.append(_decode_token(tokenizer, token_id))
    assert first_distribution is not None
    first_lp = first_distribution[target_ids[0]]
    first_rank = 1 + sum(value > first_lp for value in first_distribution)
    return {
        "prompt": prompt,
        "target": target,
        "promptTokens": len(prompt_ids),
        "targetTokenIds": target_ids,
        "targetTokens": token_strings,
        "targetNll": token_nll,
        "meanTargetNll": round(sum(token_nll) / len(token_nll), 6),
        "firstTokenRank": int(first_rank),
        "firstTokenTop5": _top_k(first_distribution, tokenizer, top_k),
        "_renderedPrompt": rendered,
    }


def _model_file_identity(snapshot: Path) -> tuple[int, str]:
    """Hash model weight bytes, supporting one or several safetensor shards."""
    files = sorted(snapshot.glob("*.safetensors"))
    if not files:
        files = sorted(snapshot.glob("*.bin"))
    if not files:
        raise LogitProbeError(f"no model weight file found under {snapshot}")
    total = sum(path.stat().st_size for path in files)
    if len(files) == 1:
        # Match the identity used by the existing mechanism archive for the
        # common single-file snapshot case.
        return total, hashlib.sha256(files[0].read_bytes()).hexdigest()
    hasher = hashlib.sha256()
    for path in files:
        hasher.update(path.name.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(path.read_bytes())
    return total, hasher.hexdigest()


def _summary(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    nll = [float(row["meanTargetNll"]) for row in rows]
    ranks = sorted(int(row["firstTokenRank"]) for row in rows)
    top1 = sum(int(row["firstTokenRank"]) == 1 for row in rows)
    # The archive rule is the upper middle order statistic for an even cell.
    # This keeps the declared summary deterministic without inventing a
    # half-rank that cannot be observed in a token distribution.
    median = ranks[len(ranks) // 2] if ranks else None
    return {
        "rows": len(rows),
        "firstTokenTop1": top1,
        "meanMeanTargetNll": round(sum(nll) / len(nll), 6) if nll else None,
        "medianFirstTokenRank": median,
    }


def build_artifact(
    *,
    model_name: str,
    model_path: str,
    model_file_sha256: str,
    model_file_bytes: int,
    runtime: Mapping[str, Any],
    rows: Sequence[Mapping[str, Any]],
    created_at: str | None = None,
    platform_name: str | None = None,
    python_version: str | None = None,
) -> dict[str, Any]:
    """Build a canonical artifact and attach its self-excluding digest."""
    clean_rows = []
    for row in rows:
        clean = {key: value for key, value in row.items() if not key.startswith("_")}
        clean_rows.append(canonicalize(clean))
    payload = canonicalize(
        {
            "schema": LOGIT_PROBE_SCHEMA,
            "createdAt": created_at or _datetime.datetime.now(_datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "design": {
                "prefixCount": len({row["prefix"] for row in clean_rows}),
                "purpose": "mechanism-oriented pre-experiment; target likelihood and first-token rank; synthetic-only",
                "rowCount": len(clean_rows),
                "targetCount": len({row["target"] for row in clean_rows}),
            },
            "modelFileBytes": int(model_file_bytes),
            "modelFileSha256": str(model_file_sha256),
            "modelName": str(model_name),
            "modelPath": str(model_path),
            "platform": platform_name or platform.platform(),
            "python": python_version or platform.python_version(),
            "rows": clean_rows,
            "runtime": canonicalize(dict(runtime)),
            "summary": _summary(clean_rows),
        }
    )
    return {"artifactSha256": digest(payload), **payload}


def run_probe(
    *,
    model: Any,
    tokenizer: Any,
    mx_module: Any,
    nn_module: Any,
    model_name: str,
    model_path: str,
    model_file_sha256: str,
    model_file_bytes: int,
    runtime: Mapping[str, Any],
    prefixes: Sequence[str] = DEFAULT_PREFIXES,
    targets: Sequence[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Run the declared prefix × target grid with complete row retention."""
    target_rows = targets or tuple(("synthetic", target) for target in DEFAULT_TARGETS)
    rows: list[dict[str, Any]] = []
    for family, target in target_rows:
        for prefix in prefixes:
            prompt = f"{prefix} {target}".strip()
            scored = score_target(model, tokenizer, prompt, target, mx_module=mx_module, nn_module=nn_module)
            scored["family"] = str(family)
            scored["prefix"] = str(prefix)
            rows.append(scored)
    return build_artifact(
        model_name=model_name,
        model_path=model_path,
        model_file_sha256=model_file_sha256,
        model_file_bytes=model_file_bytes,
        runtime=runtime,
        rows=rows,
    )


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_path", type=Path)
    parser.add_argument("--model-name", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        import mlx.core as mx
        import mlx.nn as nn
        import mlx_lm
    except ImportError as error:
        raise SystemExit("MLX and mlx-lm are required in the selected interpreter") from error
    model, tokenizer = mlx_lm.load(str(args.model_path))
    model_bytes, model_hash = _model_file_identity(args.model_path)
    runtime = {
        "chatTemplate": "model tokenizer apply_chat_template",
        "mlx": getattr(mx, "__version__", None),
        "mlxLm": getattr(mlx_lm, "__version__", None),
        "mode": "teacher_forced_target_logit_probe",
        "temperature": 0,
    }
    artifact = run_probe(
        model=model,
        tokenizer=tokenizer,
        mx_module=mx,
        nn_module=nn,
        model_name=args.model_name,
        model_path=str(args.model_path),
        model_file_sha256="sha256:" + model_hash,
        model_file_bytes=model_bytes,
        runtime=runtime,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_cli())
