from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from search.engine.canonical import digest
from search.pilot_a.local_mlx_association_probe import design_rows
from search.pilot_a.local_mlx_output_audit import (
    SCHEMA,
    OutputAuditError,
    _source_identity,
    build_receipt,
    make_row,
    verify_artifact,
    write_receipt,
)


class _Tokenizer:
    def apply_chat_template(self, messages, **kwargs):
        return "<user>" + messages[0]["content"] + "<assistant>"

    def encode(self, value, add_special_tokens=True):
        return [ord(character) for character in value]


class _Part:
    def __init__(self, text, finish_reason="stop"):
        self.text = text
        self.finish_reason = finish_reason


class _MlxLm:
    def __init__(self, response):
        self.response = response

    def stream_generate(self, model, tokenizer, **kwargs):
        return iter([_Part(self.response)])


class LocalMlxOutputAuditTests(unittest.TestCase):
    def _row(self, spec, response="42", reference_digest=None):
        return make_row(
            spec=spec,
            tokenizer=_Tokenizer(),
            model=object(),
            mlx_lm=_MlxLm(response),
            sampler=object(),
            reference_row={"rawOutputDigest": reference_digest or digest({"rawOutput": response})},
        )

    def test_retains_visible_completion_and_removes_tagged_think_text(self):
        row = self._row(design_rows()[0], response="<think>discard this</think>42")
        self.assertEqual(row["visibleOutput"], "42")
        self.assertTrue(row["thinkTagRedacted"])
        self.assertTrue(row["evaluatorReceipt"]["matched"])
        self.assertNotIn("discard this", str(row))

    def test_records_terminal_nonmatch_and_prior_digest_comparison(self):
        spec = design_rows()[3]
        row = self._row(spec, response="25 - 8 = 17\n\nAnswer: 17")
        self.assertEqual(row["status"], "completed")
        self.assertFalse(row["evaluatorReceipt"]["matched"])
        self.assertEqual(row["visibleOutput"], "25 - 8 = 17\n\nAnswer: 17")
        self.assertTrue(row["reproducesPriorRawOutput"])

    def test_receipt_replays_and_summary_is_failure_inclusive(self):
        plan = design_rows()
        rows = [self._row(spec, response=spec["target"]) for spec in plan]
        rows[5] = {
            **rows[5],
            "status": "failed",
            "failure": {"type": "TestFailure", "messageDigest": digest({"message": "bounded test failure"})},
            "generationCallCount": 0,
        }
        rows[5].pop("visibleOutput", None)
        rows[5].pop("visibleOutputDigest", None)
        rows[5].pop("rawOutputDigest", None)
        rows[5].pop("evaluatorReceipt", None)
        rows[5].pop("priorReceiptRawOutputDigest", None)
        rows[5].pop("reproducesPriorRawOutput", None)
        receipt = build_receipt(
            rows=rows,
            weights_sha256="sha256:" + "a" * 64,
            snapshot_files=[{"path": "model.safetensors", "bytes": 1, "sha256": "sha256:" + "a" * 64}],
            model_manifest_digest="sha256:" + "b" * 64,
            reference={"path": "reference.json", "receiptDigest": "sha256:" + "c" * 64, "rawFileSha256": "sha256:" + "d" * 64},
            source_commit="e" * 40,
            source_identity={"filesSha256": digest([]), "files": []},
            runtime={"mlx": "0.31.2", "mlxLm": "0.31.3"},
            started_at="2026-12-23T00:00:00+00:00",
        )
        self.assertEqual(receipt["schema"], SCHEMA)
        report = verify_artifact(receipt, check_source=False)
        self.assertEqual(report["completedRows"], 23)
        self.assertEqual(report["failedRows"], 1)
        self.assertEqual(report["generationCalls"], 23)

    def test_rejects_visible_output_mutation_even_with_old_evaluator_receipt(self):
        plan = design_rows()
        rows = [self._row(spec, response=spec["target"]) for spec in plan]
        receipt = build_receipt(
            rows=rows,
            weights_sha256="sha256:" + "a" * 64,
            snapshot_files=[{"path": "model.safetensors", "bytes": 1, "sha256": "sha256:" + "a" * 64}],
            model_manifest_digest="sha256:" + "b" * 64,
            reference={"path": "reference.json", "receiptDigest": "sha256:" + "c" * 64, "rawFileSha256": "sha256:" + "d" * 64},
            source_commit="e" * 40,
            source_identity={"filesSha256": digest([]), "files": []},
            runtime={"mlx": "0.31.2", "mlxLm": "0.31.3"},
            started_at="2026-12-23T00:00:00+00:00",
        )
        receipt["rows"][0]["visibleOutput"] = "different"
        payload = {key: value for key, value in receipt.items() if key != "receiptDigest"}
        receipt["receiptDigest"] = digest(payload)
        with self.assertRaises(OutputAuditError):
            verify_artifact(receipt, check_source=False)

    def test_rejects_plan_row_identity_drift(self):
        plan = design_rows()
        rows = [self._row(spec, response=spec["target"]) for spec in plan]
        rows[0]["target"] = "changed"
        with self.assertRaises(OutputAuditError):
            build_receipt(
                rows=rows,
                weights_sha256="sha256:" + "a" * 64,
                snapshot_files=[{"path": "model.safetensors", "bytes": 1, "sha256": "sha256:" + "a" * 64}],
                model_manifest_digest="sha256:" + "b" * 64,
                reference={"path": "reference.json", "receiptDigest": "sha256:" + "c" * 64, "rawFileSha256": "sha256:" + "d" * 64},
                source_commit="e" * 40,
                source_identity={"filesSha256": digest([]), "files": []},
                runtime={"mlx": "0.31.2", "mlxLm": "0.31.3"},
                started_at="2026-12-23T00:00:00+00:00",
            )

    def test_rejects_design_policy_tampering_even_with_recomputed_digest(self):
        plan = design_rows()
        rows = [self._row(spec, response=spec["target"]) for spec in plan]
        receipt = build_receipt(
            rows=rows,
            weights_sha256="sha256:" + "a" * 64,
            snapshot_files=[{"path": "model.safetensors", "bytes": 1, "sha256": "sha256:" + "a" * 64}],
            model_manifest_digest="sha256:" + "b" * 64,
            reference={"path": "reference.json", "receiptDigest": "sha256:" + "c" * 64, "rawFileSha256": "sha256:" + "d" * 64},
            source_commit="e" * 40,
            source_identity={"filesSha256": digest([]), "files": []},
            runtime={"mlx": "0.31.2", "mlxLm": "0.31.3"},
            started_at="2026-12-23T00:00:00+00:00",
        )
        receipt["design"]["maxTokens"] = 1024
        receipt["receiptDigest"] = digest({key: value for key, value in receipt.items() if key != "receiptDigest"})
        with self.assertRaises(OutputAuditError):
            verify_artifact(receipt, check_source=False)

    def test_write_receipt_creates_matching_raw_sidecar_without_overwrite(self):
        plan = design_rows()
        rows = [self._row(spec, response=spec["target"]) for spec in plan]
        receipt = build_receipt(
            rows=rows,
            weights_sha256="sha256:" + "a" * 64,
            snapshot_files=[{"path": "model.safetensors", "bytes": 1, "sha256": "sha256:" + "a" * 64}],
            model_manifest_digest="sha256:" + "b" * 64,
            reference={"path": "reference.json", "receiptDigest": "sha256:" + "c" * 64, "rawFileSha256": "sha256:" + "d" * 64},
            source_commit="e" * 40,
            source_identity=_source_identity(Path(__file__).resolve().parents[2]),
            runtime={"mlx": "0.31.2", "mlxLm": "0.31.3"},
            started_at="2026-12-23T00:00:00+00:00",
        )
        with TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            canonical_sha, raw_sha = write_receipt(receipt, path)
            self.assertEqual(canonical_sha, receipt["receiptDigest"])
            self.assertEqual(path.with_suffix(".json.sha256").read_text().strip(), raw_sha)
            with self.assertRaises(OutputAuditError):
                write_receipt(receipt, path)


if __name__ == "__main__":
    unittest.main()
