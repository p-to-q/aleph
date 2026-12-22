import json
import unittest
from pathlib import Path

from search.engine.canonical import digest


class LocalMlxTargetBlindGridReceiptTests(unittest.TestCase):
    BASE = Path(__file__).parent / "calibration" / "local-mlx-target-blind-grid-20261222"
    TARGETS = ("42", "17", "red", "blue", "stop", "continue", "north", "south")

    def test_checked_in_grid_receipts_are_complete_and_bound(self):
        manifest = json.loads((self.BASE / "model-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["models"]), 6)
        aggregate = json.loads(
            (self.BASE / "receipts" / "grid.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            aggregate["gridSha256"],
            digest({key: value for key, value in aggregate.items() if key != "gridSha256"}),
        )
        receipts = sorted(self.BASE.joinpath("receipts").glob("*.json"))
        receipts = [path for path in receipts if path.name != "grid.json"]
        self.assertEqual(len(receipts), 6)
        self.assertEqual(aggregate["modelCount"], len(receipts))
        self.assertEqual(sum(len(json.loads(path.read_text())["rows"]) for path in receipts), 288)
        for path in receipts:
            artifact = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                artifact["receiptSha256"],
                digest({key: value for key, value in artifact.items() if key != "receiptSha256"}),
                path.name,
            )
            self.assertFalse(artifact["scientificUse"])
            self.assertTrue(artifact["syntheticOnly"])
            self.assertFalse(artifact["countsTowardScientificDenominator"])
            self.assertEqual(len(artifact["rows"]), 48)
            for row in artifact["rows"]:
                self.assertEqual(row["status"], "completed")
                self.assertEqual(row["promptTargetVisibility"], "target-blind")
                self.assertNotIn(row["target"].lower(), row["candidatePrompt"].lower())
                self.assertIn(row["target"], self.TARGETS)


if __name__ == "__main__":
    unittest.main()
