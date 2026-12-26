import hashlib
import json
import unittest
from pathlib import Path

from search.engine.canonical import digest


BASE = Path(__file__).parent / "calibration"
OLD_DIR = BASE / "local-mlx-target-blind-grid-20261222" / "receipts"
NEW_DIR = BASE / "local-mlx-target-blind-grid-refresh-20261223" / "receipts"
MODEL = "mlx-community-Llama-3.2-1B-Instruct-4bit.json"
TARGETS = {"42", "17", "red", "blue", "stop", "continue", "north", "south"}


class LocalMlxTargetBlindRefreshTests(unittest.TestCase):
    def test_old_and_refresh_receipts_are_intact_and_target_blind(self):
        old_path = OLD_DIR / MODEL
        new_path = NEW_DIR / MODEL
        old = json.loads(old_path.read_text(encoding="utf-8"))
        new = json.loads(new_path.read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256(old_path.read_bytes()).hexdigest(), "a014b781442e677c3ac2afe94da0f67caa76b79a1e7cde649a55d0cc0536b223")
        for artifact in (old, new):
            self.assertEqual(artifact["receiptSha256"], digest({k: v for k, v in artifact.items() if k != "receiptSha256"}))
            self.assertFalse(artifact["scientificUse"])
            self.assertTrue(artifact["syntheticOnly"])
            self.assertFalse(artifact["countsTowardScientificDenominator"])
            self.assertEqual(len(artifact["rows"]), 48)
            self.assertTrue(all(row["status"] == "completed" for row in artifact["rows"]))
            self.assertTrue(all(row["promptTargetVisibility"] == "target-blind" for row in artifact["rows"]))
            self.assertTrue(all(row["target"] in TARGETS for row in artifact["rows"]))
            self.assertTrue(all(row["target"].lower() not in row["candidatePrompt"].lower() for row in artifact["rows"]))
            self.assertEqual(sum(row["generatedText"] == row["target"] for row in artifact["rows"]), 0)

    def test_source_and_normalized_aggregate_grids_bind_refresh_receipt(self):
        receipt = json.loads((NEW_DIR / MODEL).read_text(encoding="utf-8"))
        source = json.loads((NEW_DIR / "grid-source.json").read_text(encoding="utf-8"))
        normalized = json.loads((NEW_DIR / "grid.json").read_text(encoding="utf-8"))
        self.assertEqual(source["gridSha256"], digest({k: v for k, v in source.items() if k != "gridSha256"}))
        self.assertEqual(source["modelCount"], 1)
        self.assertEqual(source["receipts"][0]["receiptSha256"], receipt["receiptSha256"])
        self.assertEqual(normalized["gridSha256"], digest({k: v for k, v in normalized.items() if k != "gridSha256"}))
        self.assertEqual(normalized["receipts"][0]["receiptSha256"], receipt["receiptSha256"])
        self.assertEqual(
            Path(normalized["receipts"][0]["output"]).resolve(),
            (NEW_DIR / MODEL).resolve(),
        )

    def test_row_comparison_is_bound_and_reports_unexplained_changes(self):
        comparison = json.loads((NEW_DIR / "old-new-comparison.json").read_text(encoding="utf-8"))
        self.assertEqual(comparison["comparisonSha256"], digest({k: v for k, v in comparison.items() if k != "comparisonSha256"}))
        self.assertFalse(comparison["scientificUse"])
        self.assertFalse(comparison["countsTowardScientificDenominator"])
        self.assertTrue(comparison["rowKeysAndOrderEqual"])
        self.assertEqual(comparison["oldSummary"]["exactMatchSuccessCount"], 0)
        self.assertEqual(comparison["newSummary"]["exactMatchSuccessCount"], 0)
        self.assertEqual(comparison["generatedTextChangedRows"], 8)
        self.assertEqual(comparison["runtimeDiff"]["snapshotFilesDigest"]["old"], "sha256:e106dc3b08ac5269b8844e284d22e1f98a3fb068b0b6b49153232c7d69f2919c")
        self.assertEqual(comparison["runtimeDiff"]["snapshotFilesDigest"]["new"], "sha256:ae060c8253213c541157e53ad3d0d14481042fde41f405bc525b541a3aa7bfb7")
        self.assertIn("unexplained", comparison["interpretation"])


if __name__ == "__main__":
    unittest.main()
