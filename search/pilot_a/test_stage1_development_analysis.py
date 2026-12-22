import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from search.pilot_a.stage1_bundle import build_stage1_records, build_stage1_target_set, write_stage1_bundle
from search.pilot_a.stage1_development_analysis import (
    Stage1AnalysisError,
    _finite_oracle,
    _quantiles,
    analyze_stage1_development,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
TARGET_SET_PATH = REPO_ROOT / "search" / "pilot_a" / "target_sets" / "pilot-a-stage1-targets-v1.json"
REAL_OUTPUT_ROOT = Path("/private/tmp/aleph-pilot-a-stage1-development-001")


class Stage1DevelopmentAnalysisTests(unittest.TestCase):
    def test_quantiles_are_deterministic_for_even_sample(self):
        self.assertEqual(
            _quantiles([1, 4, 9, 16]),
            {"min": 1, "q25": 3, "median": 6, "q75": 11, "max": 16},
        )

    def test_finite_oracle_is_explicitly_owner_authored(self):
        target_set = build_stage1_target_set()
        record = build_stage1_records(target_set)[0]
        result = _finite_oracle(record["payload"], "stage1_exact_utf8_v1", record["payload"]["answerKey"])
        self.assertEqual(result["kind"], "owner-authored-finite-answer-key")
        self.assertTrue(result["available"])
        self.assertTrue(result["expectedPass"])
        self.assertTrue(result["modelPass"])

    def test_real_archive_rejects_unbound_current_bundle_metadata(self):
        if not REAL_OUTPUT_ROOT.is_dir():
            self.skipTest("canonical local Stage-1 development archive is not present")
        with TemporaryDirectory() as temporary:
            bundle_root = Path(temporary)
            write_stage1_bundle(bundle_root)
            with self.assertRaisesRegex(Stage1AnalysisError, "exact historical bundle metadata is required"):
                analyze_stage1_development(
                    REAL_OUTPUT_ROOT,
                    target_set_path=TARGET_SET_PATH,
                    records_path=bundle_root / "records-development.jsonl",
                    bundle_metadata_path=bundle_root / "bundle.json",
                )

    def test_run_summary_is_explicitly_non_scientific(self):
        if not REAL_OUTPUT_ROOT.is_dir():
            self.skipTest("canonical local Stage-1 development archive is not present")
        summary = json.loads((REAL_OUTPUT_ROOT / "run-summary.json").read_text(encoding="utf-8"))
        self.assertIs(summary["scientificUse"], False)
        self.assertIs(summary["countsTowardScientificDenominator"], False)
        self.assertEqual(len(summary["rows"]), 16)


if __name__ == "__main__":
    unittest.main()
