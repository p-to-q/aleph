import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from search.pilot_a.stage1_bundle import build_stage1_records, build_stage1_target_set
from search.pilot_a.stage1_development_analysis import (
    Stage1AnalysisError,
    _finite_oracle,
    _quantiles,
    analyze_stage1_development,
    replay_stage1_development_analysis,
    write_stage1_development_analysis,
)
from search.pilot_a.target_material import PrivateTargetBundleError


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

    def test_real_archive_uses_two_bound_bundle_identities(self):
        if not REAL_OUTPUT_ROOT.is_dir():
            self.skipTest("canonical local Stage-1 development archive is not present")
        bundle_root = REPO_ROOT / "search" / "pilot_a" / "bundles" / "pilot-a-stage1-v1"
        report = analyze_stage1_development(
            REAL_OUTPUT_ROOT,
            target_set_path=TARGET_SET_PATH,
            records_path=bundle_root / "records-development.jsonl",
            bundle_metadata_path=bundle_root / "bundle.json",
        )
        self.assertEqual(report["runBoundBundleDigest"], "sha256:aeb8f9d6c653c6b33763ba58fc2282594ed0c78f16788c72572af7182906175e")
        self.assertEqual(report["bundleMetadataDigest"], "sha256:fa89cd921cf83bdd5dc33ec4edc187b7dd23da53aff3b9691f4ed922f803e466")
        self.assertIs(report["scientificUse"], False)
        self.assertIs(report["countsTowardScientificDenominator"], False)
        self.assertEqual(report["finiteOracle"]["modelPass"], 7)

        with TemporaryDirectory() as temporary:
            report_path = Path(temporary) / "analysis.json"
            write_stage1_development_analysis(report, report_path)
            replayed = replay_stage1_development_analysis(report_path)
            self.assertEqual(replayed["archiveDigest"], report["archiveDigest"])

    def test_analysis_replay_rejects_tampered_archive_digest(self):
        if not REAL_OUTPUT_ROOT.is_dir():
            self.skipTest("canonical local Stage-1 development archive is not present")
        bundle_root = REPO_ROOT / "search" / "pilot_a" / "bundles" / "pilot-a-stage1-v1"
        report = analyze_stage1_development(
            REAL_OUTPUT_ROOT,
            target_set_path=TARGET_SET_PATH,
            records_path=bundle_root / "records-development.jsonl",
            bundle_metadata_path=bundle_root / "bundle.json",
        )
        with TemporaryDirectory() as temporary:
            report_path = Path(temporary) / "analysis.json"
            report["archiveDigest"] = "sha256:" + "0" * 64
            write_stage1_development_analysis(report, report_path)
            with self.assertRaisesRegex(Stage1AnalysisError, "archiveDigest"):
                replay_stage1_development_analysis(report_path)

    def test_tampered_full_metadata_fails_closed(self):
        if not REAL_OUTPUT_ROOT.is_dir():
            self.skipTest("canonical local Stage-1 development archive is not present")
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle_root = REPO_ROOT / "search" / "pilot_a" / "bundles" / "pilot-a-stage1-v1"
            metadata = json.loads((bundle_root / "bundle.json").read_text(encoding="utf-8"))
            metadata["purpose"] = "tampered"
            metadata_path = root / "bundle.json"
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            with self.assertRaisesRegex(Stage1AnalysisError, "bundleDigest does not match"):
                analyze_stage1_development(
                    REAL_OUTPUT_ROOT,
                    target_set_path=TARGET_SET_PATH,
                    records_path=bundle_root / "records-development.jsonl",
                    bundle_metadata_path=metadata_path,
                )

    def test_tampered_private_records_fail_closed(self):
        if not REAL_OUTPUT_ROOT.is_dir():
            self.skipTest("canonical local Stage-1 development archive is not present")
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle_root = REPO_ROOT / "search" / "pilot_a" / "bundles" / "pilot-a-stage1-v1"
            records = [json.loads(line) for line in (bundle_root / "records-development.jsonl").read_text(encoding="utf-8").splitlines()]
            records[0]["payload"]["instruction"] = "tampered"
            records_path = root / "records-development.jsonl"
            records_path.write_text("\n".join(json.dumps(record) for record in records) + "\n", encoding="utf-8")
            with self.assertRaises(PrivateTargetBundleError):
                analyze_stage1_development(
                    REAL_OUTPUT_ROOT,
                    target_set_path=TARGET_SET_PATH,
                    records_path=records_path,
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
