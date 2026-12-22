import json
import unittest
from pathlib import Path

from search.engine.canonical import digest


class LocalMlxTargetBlindReceiptTests(unittest.TestCase):
    RECEIPT = Path(__file__).parent / "calibration" / "local-mlx-target-blind-control-20261222" / "qwen3-1p7b.json"
    TARGETS = ("42", "17", "red", "blue", "stop", "continue", "north", "south")

    def test_checked_in_receipt_is_self_excluding_and_target_blind(self):
        artifact = json.loads(self.RECEIPT.read_text(encoding="utf-8"))
        self.assertEqual(
            artifact["receiptSha256"],
            digest({key: value for key, value in artifact.items() if key != "receiptSha256"}),
        )
        self.assertFalse(artifact["design"]["targetVisible"])
        self.assertEqual(artifact["design"]["promptTargetVisibility"], "target-blind")
        self.assertEqual(len(artifact["rows"]), 48)
        self.assertTrue(all(row["status"] == "completed" for row in artifact["rows"]))
        for row in artifact["rows"]:
            lower = row["candidatePrompt"].lower()
            self.assertFalse(any(target in lower for target in self.TARGETS))

    def test_control_has_no_exact_generated_target(self):
        artifact = json.loads(self.RECEIPT.read_text(encoding="utf-8"))
        exact = [row for row in artifact["rows"] if row["generatedText"].strip() == row["target"]]
        self.assertEqual(exact, [])


if __name__ == "__main__":
    unittest.main()
