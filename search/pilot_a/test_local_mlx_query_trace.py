import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.local_mlx_query_trace import QUERY_TRACE_SCHEMA, run_query_trace, verify_receipt
from search.pilot_a.test_local_mlx_logit_probe import _FakeMX, _FakeNN, _FakeModel, _FakeTokenizer


class QueryTraceTests(unittest.TestCase):
    def test_trace_retains_completed_rows_and_topk(self):
        artifact = run_query_trace(
            model=_FakeModel(), tokenizer=_FakeTokenizer(), mx_module=_FakeMX, nn_module=_FakeNN,
            model_name="fake", model_path="/tmp/fake", model_file_sha256="sha256:" + "a" * 64,
            model_file_bytes=1, snapshot_digest="sha256:" + "b" * 64, runtime={"mode": "fake"},
            prompts=("Please answer one token.", "Return one short token.", "Give one label.", "Output one item.", "Respond concisely.", "Provide the result."),
            targets=("42", "red"), producer_source={"schema": "fake", "files": []},
        )
        self.assertEqual(artifact["schema"], QUERY_TRACE_SCHEMA)
        self.assertEqual(len(artifact["rows"]), 12)
        self.assertTrue(all(row["status"] == "completed" for row in artifact["rows"]))
        self.assertTrue(all(len(row["firstTokenTop5"]) == 5 for row in artifact["rows"]))
        self.assertEqual(artifact["receiptSha256"], digest({k: v for k, v in artifact.items() if k != "receiptSha256"}))

    def test_verifier_is_mlx_free_and_rejects_tampering(self):
        artifact = run_query_trace(
            model=_FakeModel(), tokenizer=_FakeTokenizer(), mx_module=_FakeMX, nn_module=_FakeNN,
            model_name="fake", model_path="/tmp/fake", model_file_sha256="sha256:" + "a" * 64,
            model_file_bytes=1, snapshot_digest=None, runtime={"mode": "fake"},
            prompts=("Please answer one token.", "Return one short token.", "Give one label.", "Output one item.", "Respond concisely.", "Provide the result."),
            targets=("42",), producer_source={"schema": "fake", "files": []},
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.json"
            path.write_text(json.dumps(artifact), encoding="utf-8")
            self.assertTrue(verify_receipt(path)["valid"])
            artifact["rows"][0]["target"] = "tampered"
            path.write_text(json.dumps(artifact), encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_receipt(path)


if __name__ == "__main__":
    unittest.main()
