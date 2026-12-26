import copy
import json
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.local_mlx_token_position_audit import (
    TokenPositionAuditError,
    analyze_grid,
    summarize_receipts,
)


_GRID = Path(__file__).resolve().parent / "calibration" / "local-mlx-paired-mechanism-20261223-v040" / "grid.json"
_GRID_RAW_SHA256 = "sha256:9d2d956bf2a81cd207b872ae2c6a483a5f648ac1972673425580db2cdcc47f55"


class LocalMlxTokenPositionAuditTests(unittest.TestCase):
    def test_current_receipts_reproduce_finite_post_hoc_counts(self):
        result = analyze_grid(_GRID, expected_raw_sha256=_GRID_RAW_SHA256)
        self.assertTrue(result["receiptSourceChecked"])
        self.assertEqual(
            result["analysisSha256"],
            digest({key: value for key, value in result.items() if key != "analysisSha256"}),
        )
        by_name = {item["modelName"]: item for item in result["models"]}
        self.assertEqual(10, by_name["mlx-community/Qwen3-1.7B-4bit"]["eligibleTargetPrefixContrasts"])
        self.assertEqual(10, by_name["mlx-community/Qwen3-1.7B-4bit"]["firstDownSecondUpContrasts"])
        self.assertEqual(0, by_name["mlx-community/Qwen3-4B-4bit"]["firstDownSecondUpContrasts"])
        self.assertEqual(0, by_name["mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-4bit"]["firstDownSecondUpContrasts"])
        self.assertEqual(1, by_name["mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-8bit"]["firstDownSecondUpContrasts"])
        self.assertEqual([], by_name["mlx-community/Llama-3.2-1B-Instruct-4bit"]["twoTokenTargets"])
        self.assertEqual([], by_name["mlx-community/Llama-3.2-3B-Instruct-4bit"]["twoTokenTargets"])

    def test_missing_cell_is_rejected(self):
        root = _GRID.parent
        aggregate = json.loads(_GRID.read_text(encoding="utf-8"))
        artifact = json.loads((root / aggregate["receipts"][0]["path"]).read_text(encoding="utf-8"))
        altered = copy.deepcopy(artifact)
        altered["rows"] = [
            row for row in altered["rows"]
            if not (
                row.get("arm") == "target-blind-prefix"
                and row.get("diagnosticStatus") == "completed"
                and row.get("target") == "42"
                and row.get("prefix") == "output"
            )
        ]
        with self.assertRaisesRegex(TokenPositionAuditError, "incomplete or extra"):
            summarize_receipts([altered])

    def test_target_token_alignment_is_required(self):
        aggregate = json.loads(_GRID.read_text(encoding="utf-8"))
        artifact = json.loads((_GRID.parent / aggregate["receipts"][0]["path"]).read_text(encoding="utf-8"))
        altered = copy.deepcopy(artifact)
        row = next(
            row for row in altered["rows"]
            if row.get("arm") == "target-blind-prefix"
            and row.get("diagnosticStatus") == "completed"
            and row.get("target") == "42"
            and row.get("prefix") == "output"
        )
        row["diagnosticTargetTokenIds"] = list(reversed(row["diagnosticTargetTokenIds"]))
        with self.assertRaisesRegex(TokenPositionAuditError, "changes the reference token sequence"):
            summarize_receipts([altered])


if __name__ == "__main__":
    unittest.main()
