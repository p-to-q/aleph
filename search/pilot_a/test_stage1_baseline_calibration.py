import copy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from search.pilot_a.stage1_baseline_calibration import (
    MODEL_ID,
    MODEL_REVISION,
    RUNTIME_DIGEST,
    TOKENIZER_DIGEST,
    Stage1BaselineCalibrationError,
    build_stage1_baseline_calibration,
    write_stage1_baseline_calibration,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
TARGET_SET_PATH = REPO_ROOT / "search/pilot_a/target_sets/pilot-a-stage1-targets-v1.json"
BUNDLE_ROOT = REPO_ROOT / "search/pilot_a/bundles/pilot-a-stage1-v1"
RECORDS_PATH = BUNDLE_ROOT / "records-development.jsonl"
METADATA_PATH = BUNDLE_ROOT / "bundle.json"
ANALYSIS_PATH = Path("/private/tmp/aleph-pilot-a-stage1-development-001/stage1-development-analysis.json")


class Stage1BaselineCalibrationTests(unittest.TestCase):
    def test_existing_development_archive_emits_baselines_and_oracles(self):
        if not ANALYSIS_PATH.is_file():
            self.skipTest("canonical local Stage-1 development analysis is not present")
        report = build_stage1_baseline_calibration(
            target_set_path=TARGET_SET_PATH,
            records_path=RECORDS_PATH,
            bundle_metadata_path=METADATA_PATH,
            analysis_path=ANALYSIS_PATH,
        )
        self.assertEqual(report["model"]["id"], MODEL_ID)
        self.assertEqual(report["model"]["revision"], MODEL_REVISION)
        self.assertEqual(report["model"]["tokenizerDigest"], TOKENIZER_DIGEST)
        self.assertEqual(report["model"]["runtimeDigest"], RUNTIME_DIGEST)
        self.assertIs(report["scientificUse"], False)
        self.assertIs(report["countsTowardScientificDenominator"], False)
        self.assertEqual(len(report["e1Rows"]), 96)
        self.assertEqual(len(report["oracleRows"]), 16)
        self.assertEqual(
            {row["methodId"] for row in report["e1Rows"]},
            {"fixture-explicit", "fixture-generic", "fixture-random", "raw-coordinate", "readable-search", "aleph-mlx-canary"},
        )
        blocked = [row for row in report["e1Rows"] if row["methodId"] in {"raw-coordinate", "readable-search", "aleph-mlx-canary"}]
        self.assertEqual(len(blocked), 48)
        self.assertTrue(all(row["status"] == "blocked" for row in blocked))
        self.assertNotEqual(report["privateRecordsFileDigest"], report["bundleMetadataFullDigest"])
        self.assertEqual(len({row["targetId"] for row in report["oracleRows"]}), 16)
        self.assertFalse({"rank", "ranking", "aggregate", "comparison", "mean", "scoreDifference"} & set(report))
        for row in report["e1Rows"] + report["oracleRows"]:
            self.assertFalse({"rank", "ranking", "aggregate", "comparison", "scoreDifference"} & set(row))

    def test_output_is_append_only_and_identical_reruns_are_allowed(self):
        with TemporaryDirectory() as temporary:
            report = {"schema": "test", "scientificUse": False, "rows": []}
            path = write_stage1_baseline_calibration(report, Path(temporary))
            self.assertEqual(write_stage1_baseline_calibration(report, Path(temporary)), path)
            changed = copy.deepcopy(report)
            changed["rows"].append({"changed": True})
            with self.assertRaisesRegex(Stage1BaselineCalibrationError, "append-only"):
                write_stage1_baseline_calibration(changed, Path(temporary))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), report)


if __name__ == "__main__":
    unittest.main()
