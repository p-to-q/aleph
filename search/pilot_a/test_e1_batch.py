import json
import tempfile
import unittest
from pathlib import Path

from search.engine.adapters.mlx import PINNED_MLX_LM_VERSION, PINNED_MLX_VERSION, PINNED_MODEL, PINNED_REVISION
from search.engine.canonical import digest, digest_bytes
from search.pilot_a.e1_batch import run_e1_batch


class E1BatchTests(unittest.TestCase):
    def test_batch_is_failure_inclusive_and_reuses_source_confirmation(self):
        root = Path(__file__).with_name("target_sets")
        source = Path(tempfile.mkdtemp()) / "source.json"
        source.write_text(
            json.dumps(
                {
                    "schema": "aleph-pilot-a-live-mlx-binding/0.1.0",
                    "status": "completed",
                    "confirmationOutcome": "confirmed",
                    "engineRunId": "canary-1",
                    "engineStreamDigest": "sha256:" + "a" * 64,
                    "targetId": "canary-dev-42",
                    "model": {"id": PINNED_MODEL, "revision": PINNED_REVISION},
                }
            ),
            encoding="utf-8",
        )
        output = source.parent / "batch.json"
        tokenizer_digest = digest({"tokenizer": "fixture"})
        runtime_digest = digest({"mlx": PINNED_MLX_VERSION, "mlxLm": PINNED_MLX_LM_VERSION})
        receipt = run_e1_batch(
            target_set_path=root / "pilot-a-targets-v0.json",
            output_path=output,
            model_id=PINNED_MODEL,
            model_revision=PINNED_REVISION,
            tokenizer_digest=tokenizer_digest,
            runtime_digest=runtime_digest,
            source_receipt_path=source,
        )
        self.assertEqual(receipt.archive.replay()["records"], 96)
        self.assertEqual(receipt.archive.replay()["byStatus"]["completed"], 48)
        self.assertEqual(receipt.archive.replay()["byStatus"]["blocked"], 48)
        self.assertEqual(receipt.source_confirmation["status"], "confirmed")
        self.assertTrue(output.is_file())


if __name__ == "__main__":
    unittest.main()
