import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest, digest_bytes
from search.engine.adapters import mlx
from search.pilot_a.controlled_synthetic_evaluator import evaluate_receipt
from search.pilot_a.local_mlx_association_probe import (
    CASES,
    SCHEMA,
    design_rows,
    frozen_design,
    producer_source_identity,
    validate_model_manifest,
    verify_artifact,
    verify_path,
    write_receipt,
    _visible_answer,
)


class LocalMlxAssociationProbeTests(unittest.TestCase):
    def _artifact(self):
        plan = design_rows()
        rows = []
        for item in plan:
            output = item["target"] if item["arm"] != "neutral" else "unknown"
            evaluation = evaluate_receipt(expected=item["target"], observed=output, target_id=item["targetId"])
            rows.append({
                **item,
                "status": "completed",
                "generationStatus": "completed",
                "diagnosticStatus": "completed",
                "generationCallCount": 1,
                "teacherForcedCallCount": 1,
                "adapterPromptTokenCounts": [8],
                "renderedPromptDigest": digest({"rendered": item["prompt"]}),
                "promptTokens": 8,
                "generationTokenCount": 1,
                "visibleOutput": output,
                "rawOutputDigest": digest({"rawOutput": output}),
                "evaluatedOutputDigest": digest({"observed": output}),
                "thinkTagRedacted": False,
                "outputRedacted": not evaluation["matched"],
                "finishReason": "stop",
                "matched": evaluation["matched"],
                "evaluatorReceipt": evaluation,
                "targetNll": [0.5],
                "targetTokenIds": [1],
                "meanTargetNll": 0.5,
                "firstTokenRank": 1,
                "firstTokenTop5": [{"logProb": -0.5, "token": output, "tokenId": 1}],
                "diagnosticPromptTokens": 8,
                "generationWallSeconds": 0.005,
                "diagnosticWallSeconds": 0.005,
                "wallSeconds": 0.01,
            })
            if evaluation["matched"]:
                rows[-1]["visibleOutputTokenIds"] = [1]
            else:
                rows[-1].pop("visibleOutput")
                rows[-1]["redactedOutputStatus"] = "terminal-nonmatch-output-digest-only"
        summary = {
            "plannedRows": len(plan),
            "completedRows": len(rows),
            "failedRows": 0,
            "associationExactMatches": sum(row["matched"] for row in rows if row["arm"] == "association-cue"),
            "copyExactMatches": sum(row["matched"] for row in rows if row["arm"] == "literal-copy"),
            "neutralExactMatches": sum(row["matched"] for row in rows if row["arm"] == "neutral"),
            "generationCalls": len(rows),
            "teacherForcedCalls": len(rows),
            "thinkTagRedactedRows": 0,
            "scientificUse": False,
        }
        payload = {
            "schema": SCHEMA,
            "scientificUse": False,
            "syntheticOnly": True,
            "countsTowardScientificDenominator": False,
            "purpose": "local semantic-association cue feasibility probe; finite descriptive grid only",
            "model": {"name": "mlx-community/Qwen3-1.7B-4bit", "revision": "local-snapshot-digest-bound", "snapshotFiles": [{"path": "config.json", "bytes": 1, "sha256": digest({"config": 1})}], "snapshotFilesDigest": digest([{"path": "config.json", "bytes": 1, "sha256": digest({"config": 1})}]), "weightsSha256": None},
            "runtime": {"mlx": mlx.PINNED_MLX_VERSION, "mlxLm": mlx.PINNED_MLX_LM_VERSION},
            "design": frozen_design(),
            "designRows": plan,
            "designDigest": digest(plan),
            "modelManifestDigest": digest({"manifest": "test"}),
            "sourceCommit": "0" * 40,
            "producerSource": producer_source_identity(),
            "rows": rows,
            "summary": summary,
        }
        return {"receiptDigest": digest(payload), **payload}

    def test_design_is_complete_and_association_prompts_do_not_copy_targets(self):
        plan = design_rows()
        self.assertEqual(len(CASES), 8)
        self.assertEqual(len(plan), 24)
        self.assertEqual({row["arm"] for row in plan}, {"association-cue", "literal-copy", "neutral"})
        for row in plan:
            if row["arm"] == "association-cue":
                self.assertNotIn(row["target"].casefold(), row["prompt"].casefold())

    def test_model_manifest_fails_before_path_access_when_digest_is_tampered(self):
        from search.pilot_a.local_mlx_association_probe import EXPECTED_MODEL_NAMES
        with self.assertRaisesRegex(ValueError, "manifest digest mismatch"):
            validate_model_manifest({
                "schema": "aleph-local-mlx-target-blind-grid-manifest/0.1.0",
                "scientificUse": False,
                "syntheticOnly": True,
                "models": [{"modelName": name} for name in EXPECTED_MODEL_NAMES],
                "manifestSha256": "sha256:" + "0" * 64,
            })

    def test_reasoning_block_is_removed_in_memory(self):
        visible, redacted = _visible_answer("<think>private rationale</think>42")
        self.assertEqual(visible, "42")
        self.assertTrue(redacted)

    def test_receipt_replays_and_preserves_failure_inclusive_grid(self):
        artifact = self._artifact()
        summary = verify_artifact(artifact)
        self.assertTrue(summary["valid"])
        self.assertEqual(summary["plannedRows"], 24)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "receipt.json"
            canonical_sha, raw_sha = write_receipt(artifact, path)
            self.assertEqual(canonical_sha, artifact["receiptDigest"])
            self.assertEqual(raw_sha, digest_bytes(path.read_bytes()))
            self.assertTrue(verify_path(path)["valid"])

    def test_replay_rejects_target_or_prompt_tampering(self):
        for key in ("target", "prompt"):
            artifact = self._artifact()
            artifact["rows"][0][key] = "changed"
            with self.assertRaisesRegex(ValueError, "row identity differs"):
                verify_artifact(artifact)

    def test_replay_rejects_reasoning_text_after_redaction(self):
        artifact = self._artifact()
        artifact["rows"][0]["thinkTagRedacted"] = True
        artifact["rows"][0]["visibleOutput"] = "<think>private text</think>42"
        artifact["rows"][0]["visibleOutputTokenIds"] = [1, 2]
        with self.assertRaisesRegex(ValueError, "reasoning tags remain"):
            verify_artifact(artifact)

    def test_replay_rejects_incorrect_call_summary(self):
        artifact = self._artifact()
        artifact["summary"]["generationCalls"] -= 1
        with self.assertRaisesRegex(ValueError, "summary differs"):
            verify_artifact(artifact)


if __name__ == "__main__":
    unittest.main()
