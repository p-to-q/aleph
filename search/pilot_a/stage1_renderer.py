"""Prompt renderer for the owner-authored Stage-1 bundle."""

from __future__ import annotations

import json
from typing import Any, Mapping

from search.engine.canonical import canonicalize

from .stage1_bundle import STAGE1_RENDERER_REVISION


class Stage1PromptRenderer:
    revision = STAGE1_RENDERER_REVISION

    def render(self, request: Mapping[str, Any]) -> str:
        payload = request.get("payload")
        if not isinstance(payload, Mapping):
            raise ValueError("Stage-1 payload must be an object")
        instruction = payload.get("instruction")
        if not isinstance(instruction, str) or not instruction:
            raise ValueError("Stage-1 payload must contain instruction")
        public_payload = {
            "taskClass": payload.get("taskClass"),
            "instruction": instruction,
            "generatorId": payload.get("generatorId"),
            "generatorVersion": payload.get("generatorVersion"),
            "transformationId": payload.get("transformationId"),
        }
        return "ALEPH_STAGE1_TARGET\n" + json.dumps(canonicalize(public_payload), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


__all__ = ["Stage1PromptRenderer"]
