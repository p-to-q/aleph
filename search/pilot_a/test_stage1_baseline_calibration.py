import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from search.engine.canonical import digest
from search.pilot_a.stage1_baseline_calibration import (
    BaselineCalibrationError,
    run_stage1_baseline_calibration,
)


ROOT = Path(__file__).resolve().parents[2]
TARGET_SET = ROOT / "search/pilot_a/target_sets/pilot-a-stage1-targets-v1.json"
BUNDLE = ROOT / "search/pilot_a/bundles/pilot-a-stage1-v1"
ANALYSIS = Path("/private/tmp/aleph-pilot-a-stage1-development-001/stage1-development-analysis.json")


class Stage1BaselineCalibrationTests(unittest.TestCase):
    def _run(self, output_root: Path, *, metadata_path: Path | None = None, analysis_path: Path = ANALYSIS):
        return run_stage1_baseline_calibration(
            target_set_path=TARGET_SET,
            records_path=BUNDLE / "records-development.jsonl",
            bundle_metadata_path=metadata_path or BUNDLE / "bundle.json",
            stage1_analysis_path=analysis_path,
            output_root=output_root,
            model_id="mlx-community/Qwen3-1.7B-4bit",
            model_revision="3b1b1768f8f8cf8351c712464f906e86c2b8269e",
            tokenizer_digest="sha256:aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4",
            runtime_digest="sha256:eb53c1a98fb65fb79e7a7c898ee68fac81211adf1960ae181794fcc28282747c",
        )

    def test_calibration_rows_are_failure_inclusive_and_non_scientific(self):
        if not ANALYSIS.is_file():
            self.skipTest("canonical local Stage-1 analysis is not present")
        with TemporaryDirectory() as temporary:
            summary = self._run(Path(temporary))
        self.assertFalse(summary["scientificUse"])
        self.assertFalse(summary["countsTowardScientificDenominator"])
        self.assertEqual(len(summary["rows"]), 96)
        self.assertEqual(summary["completedRows"], 48)
        self.assertEqual(summary["blockedRows"], 48)
        self.assertTrue(all(row["scientificUse"] is False for row in summary["rows"]))
        self.assertTrue(all(row["countsTowardScientificDenominator"] is False for row in summary["rows"]))
        completed = [row for row in summary["rows"] if row["status"] == "completed"]
        blocked = [row for row in summary["rows"] if row["status"] == "blocked"]
        self.assertTrue(all(row["evaluatorStatus"] in {"pass", "fail"} for row in completed))
        self.assertTrue(all(row["evaluatorStatus"] == "unavailable" for row in blocked))
        self.assertTrue(all(row["candidateLengthCharacters"] is not None for row in completed))

    def test_conflicting_source_bundle_digest_fails_closed(self):
        if not ANALYSIS.is_file():
            self.skipTest("canonical local Stage-1 analysis is not present")
        with TemporaryDirectory() as temporary:
            source = json.loads(ANALYSIS.read_text(encoding="utf-8"))
            source["rows"][0]["bundleDigest"] = "sha256:" + "0" * 64
            source["archiveDigest"] = digest({
                "targetSetDigest": source["targetSetDigest"],
                "privateBundleDigest": source["privateBundleDigest"],
                "rows": source["rows"],
            })
            tampered = Path(temporary) / "analysis.json"
            tampered.write_text(json.dumps(source), encoding="utf-8")
            with self.assertRaisesRegex(BaselineCalibrationError, "not bound to private bundle"):
                self._run(Path(temporary) / "out", analysis_path=tampered)

    def test_tampered_metadata_digest_fails_closed(self):
        if not ANALYSIS.is_file():
            self.skipTest("canonical local Stage-1 analysis is not present")
        with TemporaryDirectory() as temporary:
            metadata = json.loads((BUNDLE / "bundle.json").read_text(encoding="utf-8"))
            metadata["purpose"] = "tampered"
            path = Path(temporary) / "bundle.json"
            path.write_text(json.dumps(metadata), encoding="utf-8")
            with self.assertRaisesRegex(BaselineCalibrationError, "bundleDigest does not match"):
                self._run(Path(temporary) / "out", metadata_path=path)


if __name__ == "__main__":
    unittest.main()
