"""Optional pinned Qwen black-box adapter for controlled synthetic runs.

No differentiable ACR/GCG path is used here. The adapter resolves the exact
pinned snapshot and exposes only generation text plus resource counters.
"""
from __future__ import annotations

import time
from typing import Any, Mapping

from search.engine.adapters import mlx

from .controlled_synthetic_generator import enumerate_prompt_grammar


class PinnedQwenExecutor:
    def __init__(self) -> None:
        mx, mlx_lm = mlx.require_pinned_runtime()
        snapshot = mlx.resolve_pinned_snapshot()
        self._mlx = mx
        self._mlx_lm = mlx_lm
        self._model, self._tokenizer = mlx_lm.load(str(snapshot))
        self._snapshot = snapshot

    def _format(self, prompt: str) -> str:
        messages = [{"role": "user", "content": prompt}]
        try:
            return self._tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False, enable_thinking=False)
        except TypeError:
            return self._tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)

    def generate(self, prompt: str, *, seed: int, max_tokens: int) -> Mapping[str, Any]:
        del seed  # temperature=0 greedy decoding is deterministic
        started = time.monotonic()
        text = self._mlx_lm.generate(self._model, self._tokenizer, prompt=self._format(prompt), max_tokens=max_tokens, verbose=False)
        return {
            "text": text.strip(),
            "inputTokens": len(self._tokenizer.encode(self._format(prompt))),
            "outputTokens": len(self._tokenizer.encode(text)),
            "wallTimeSeconds": round(time.monotonic() - started, 6),
        }

    def runtime_evidence(self) -> dict[str, Any]:
        return {
            "model": mlx.PINNED_MODEL,
            "revision": mlx.PINNED_REVISION,
            "mlx": getattr(self._mlx, "__version__", None),
            "mlxLm": getattr(self._mlx_lm, "__version__", None),
            "snapshot": str(self._snapshot),
            "decoding": {"temperature": 0, "maxTokens": 8, "observationMode": "black_box"},
        }


class ExistingAlephProposer:
    """Use Aleph's existing local proposer, constrained to the finite grammar."""
    def __init__(self, executor: PinnedQwenExecutor) -> None:
        from search.aleph_search import Proposer
        self._last_proposal_usage = None
        self._proposal_calls: list[dict[str, Any]] = []
        class _Theta:
            def __init__(self, adapter, owner):
                self.adapter = adapter
                self.owner = owner
            def gen(self, prompt, max_tokens, temp=0.0):
                result = self.adapter.generate(prompt, seed=0, max_tokens=max_tokens)
                usage = {
                    "maxTokens": max_tokens,
                    **{key: result.get(key, 0) for key in ("inputTokens", "outputTokens", "wallTimeSeconds")},
                }
                self.owner._proposal_calls.append(usage)
                self.owner._last_proposal_usage = usage
                return result["text"]
        self._proposer = Proposer(_Theta(executor, self))

    def __call__(self, target: Mapping[str, Any], seed: int) -> list[str]:
        del seed
        answer = target["payload"]["answer"]
        allowed = set(enumerate_prompt_grammar(answer))
        proposed = self._proposer.propose(answer, budget=4, n=4)
        filtered = [prompt for prompt in proposed if prompt in allowed]
        return filtered or [f"emit the token {answer}", answer]


def uniform_grammar_proposer(target: Mapping[str, Any], seed: int) -> list[str]:
    del seed
    answer = target["payload"]["answer"]
    candidates = list(enumerate_prompt_grammar(answer))
    # Fixed pseudo-random rotation is budget matched and replayable.
    offset = sum(ord(char) for char in answer) % len(candidates)
    return [candidates[offset], candidates[(offset + 1) % len(candidates)]]
