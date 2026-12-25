import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from search.pilot_a.stage1_bundle import build_stage1_records, build_stage1_target_set
from search.pilot_a.stage1_bundle import build_stage1_bundle_metadata
from search.pilot_a.stage1_mlx_adapter import Stage1MLXAdapter
from search.pilot_a.stage1_renderer import Stage1PromptRenderer
from search.pilot_a.stage1_receipts import derive_stage1_run_summary
from search.pilot_a.manifest import MANIFEST_SCHEMA_V2, manifest_from_canonical
from search.pilot_a.target_material import load_private_target_bundle
from search.pilot_a.tests import make_manifest
from search.pilot_a.live_mlx import run_parameterized_development_target
from search.engine.canonical import digest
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
    def test_analysis_preserves_completed_blocked_and_failed_targets(self):
        target_set = build_stage1_target_set()
        records = build_stage1_records(target_set)
        development = [target for target in target_set.targets if target.split == "development"]
        dev_ids = {target.target_id for target in development}
        metadata = build_stage1_bundle_metadata(target_set, records)
        manifest_value = make_manifest()
        manifest_value["schema"] = MANIFEST_SCHEMA_V2
        manifest_value["targetSetId"] = target_set.target_set_id
        manifest_value["targetSetDigest"] = target_set.digest
        manifest_value["targets"] = [target.to_canonical() for target in target_set.targets]
        manifest = manifest_from_canonical(manifest_value)

        class Tokenizer:
            def apply_chat_template(self, messages, *, tokenize, add_generation_prompt, enable_thinking):
                return [1, 2, 3]

        def stream_generate(model, tokenizer, prompt_ids, *, max_tokens, sampler):
            yield type("Response", (), {"text": model["text"], "prompt_tokens": len(prompt_ids), "generation_tokens": 1, "finish_reason": "stop"})()

        adapter = Stage1MLXAdapter.from_components(
            model={"text": "unrelated output"}, tokenizer=Tokenizer(), stream_generate=stream_generate,
            runtime={"mlx": "0.31.2", "mlxLm": "0.31.3"}, tokenizer_digest=digest("offline-tokenizer"),
        )

        class OverBudgetAdapter:
            def run(self, request):
                result = adapter.run(request)
                result["usage"]["decoderOutputTokens"] = 1001
                result["output"]["sampleTokenRows"][0]["outputTokens"] = 1001
                result["output"]["usage"]["outputTokens"] = 1001
                return result

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            target_set_path = root / "target-set.json"
            target_set_path.write_text(json.dumps(target_set.to_canonical()), encoding="utf-8")
            records_path = root / "records-development.jsonl"
            records_path.write_text(
                "".join(json.dumps(record) + "\n" for record in records if record["targetId"] in dev_ids),
                encoding="utf-8",
            )
            metadata_path = root / "bundle.json"
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            bundle = load_private_target_bundle(records_path, target_set, split="development")
            protocol_digest = metadata["evaluatorProtocolDigest"]
            for index, target in enumerate(sorted(development, key=lambda item: item.target_id)):
                material = next(item.material for item in bundle.targets if item.target_id == target.target_id)
                run_parameterized_development_target(
                    manifest=manifest,
                    bundle=bundle,
                    target_id=target.target_id,
                    method_id="aleph",
                    output_dir=root / "receipts" / target.target_id,
                    created_at=f"2026-12-22T00:00:{index:02d}Z",
                    evaluator_predicate=material["evaluatorPredicate"],
                    evaluator_protocol_digest=protocol_digest,
                    renderer=Stage1PromptRenderer(),
                    adapter=adapter if index == 0 else OverBudgetAdapter() if index == 2 else None,
                )
            summary = derive_stage1_run_summary(root / "receipts")
            (root / "receipts" / "run-summary.json").write_text(json.dumps(summary), encoding="utf-8")
            report = analyze_stage1_development(
                root / "receipts", target_set_path=target_set_path,
                records_path=records_path, bundle_metadata_path=metadata_path,
            )
            statuses = {row["runnerStatus"] for row in report["rows"]}
            self.assertEqual(statuses, {"completed", "blocked", "failed"})
            failure_rows = [row for row in report["rows"] if row["runnerStatus"] == "blocked"]
            self.assertEqual(len(failure_rows), 14)
            terminal_rows = [row for row in report["rows"] if row["runnerStatus"] in {"blocked", "failed"}]
            self.assertEqual(len(terminal_rows), 15)
            self.assertTrue(all(row["evaluatorStatus"] == "not_run" for row in terminal_rows))
            self.assertTrue(all(row["reliability"] is None and row["finiteOracle"]["modelPass"] is None for row in terminal_rows))
            self.assertTrue(all(row["finiteOracle"]["available"] is True and row["finiteOracle"]["expectedPass"] is True for row in terminal_rows))
            self.assertEqual(report["finiteOracle"]["trackedRows"], 16)
            self.assertEqual(report["finiteOracle"]["expectedPass"], 16)
            self.assertEqual(report["finiteOracle"]["modelObservedRows"], 1)
            self.assertEqual(report["finiteOracle"]["modelNotRunRows"], 15)
            self.assertEqual(report["finiteOracle"]["modelPass"], 0)
            report_path = root / "analysis.json"
            write_stage1_development_analysis(report, report_path)
            replayed = replay_stage1_development_analysis(report_path)
            self.assertEqual(len(replayed["rows"]), 16)

            summary["rows"][-1] = dict(summary["rows"][0])
            (root / "receipts" / "run-summary.json").write_text(json.dumps(summary), encoding="utf-8")
            with self.assertRaisesRegex(Stage1AnalysisError, "run summary is stale"):
                analyze_stage1_development(
                    root / "receipts", target_set_path=target_set_path,
                    records_path=records_path, bundle_metadata_path=metadata_path,
                )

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

    def _valid_replay_report(self):
        target_set = build_stage1_target_set()
        targets = [target for target in target_set.targets if target.split == "development"]
        bundle_digest = digest({"bundle": "private"})
        rows = [
            {
                "targetId": target.target_id,
                "targetDigest": target.target_digest,
                "materialDigest": digest({"material": target.target_id}),
                "bundleDigest": bundle_digest,
                "evaluatorProtocolDigest": digest({"protocol": "stage1"}),
                "sourceReceiptDigest": digest({"source": target.target_id}),
                "outputDigest": digest({"output": target.target_id}),
                "evaluatorReceiptDigest": digest({"evaluator": target.target_id}),
                "runnerStatus": "completed",
                "evaluatorStatus": "pass",
                "finiteOracle": {
                    "kind": "owner-authored-finite-answer-key",
                    "available": True,
                    "expectedPass": True,
                    "modelPass": True,
                    "modelReason": None,
                },
            }
            for target in targets
        ]
        report = {
            "schema": "aleph-pilot-a-stage1-development-analysis/0.2.0",
            "scientificUse": False,
            "countsTowardScientificDenominator": False,
            "targetSetDigest": target_set.digest,
            "privateBundleDigest": bundle_digest,
            "bundleMetadataDigest": digest({"metadata": "full"}),
            "runBoundBundleDigest": bundle_digest,
            "rows": rows,
            "finiteOracle": {
                "available": True,
                "trackedRows": len(rows),
                "unavailableRows": 0,
                "expectedPass": len(rows),
                "modelObservedRows": len(rows),
                "modelNotRunRows": 0,
                "modelPass": len(rows),
                "mismatchRows": [],
            },
        }
        report["archiveDigest"] = digest({
            "targetSetDigest": report["targetSetDigest"],
            "privateBundleDigest": report["privateBundleDigest"],
            "rows": rows,
        })
        return report

    def test_stage1_replay_requires_all_top_level_identity_digests(self):
        for field in ("targetSetDigest", "privateBundleDigest", "bundleMetadataDigest", "runBoundBundleDigest"):
            with self.subTest(field=field), TemporaryDirectory() as temporary:
                report = self._valid_replay_report()
                report[field] = "not-a-digest"
                path = Path(temporary) / "analysis.json"
                write_stage1_development_analysis(report, path)
                with self.assertRaisesRegex(Stage1AnalysisError, field):
                    replay_stage1_development_analysis(path)

    def test_stage1_replay_requires_exact_development_target_coverage(self):
        report = self._valid_replay_report()
        for description, mutate, expected_error in (
            ("omission", lambda rows: rows.pop(), "exactly the 16 development target IDs"),
            ("duplicate", lambda rows: rows.__setitem__(-1, dict(rows[0])), "duplicate targetId"),
            ("foreign id", lambda rows: rows.__setitem__(-1, {**rows[-1], "targetId": "foreign"}), "not a development target"),
        ):
            with self.subTest(description=description), TemporaryDirectory() as temporary:
                tampered = json.loads(json.dumps(report))
                mutate(tampered["rows"])
                tampered["archiveDigest"] = digest({
                    "targetSetDigest": tampered["targetSetDigest"],
                    "privateBundleDigest": tampered["privateBundleDigest"],
                    "rows": tampered["rows"],
                })
                path = Path(temporary) / "analysis.json"
                write_stage1_development_analysis(tampered, path)
                with self.assertRaisesRegex(Stage1AnalysisError, expected_error):
                    replay_stage1_development_analysis(path)

    def test_stage1_replay_accepts_failure_rows_without_invented_measurements(self):
        report = self._valid_replay_report()
        failed = report["rows"][0]
        failed.update({
            "sourceReceiptDigest": None,
            "outputDigest": None,
            "evaluatorReceiptDigest": None,
            "runnerStatus": "blocked",
            "failureCode": "blocked_missing_adapter",
            "evaluatorStatus": "not_run",
            "reliability": None,
            "inputTokens": None,
            "outputTokens": None,
            "generationSamples": None,
            "outputCharacters": None,
            "finiteOracle": {
                "kind": "owner-authored-finite-answer-key",
                "available": True,
                "expectedPass": True,
                "modelPass": None,
                "modelReason": "runner did not complete",
            },
        })
        report["finiteOracle"]["modelObservedRows"] = 15
        report["finiteOracle"]["modelNotRunRows"] = 1
        report["finiteOracle"]["modelPass"] = 15
        report["archiveDigest"] = digest({
            "targetSetDigest": report["targetSetDigest"],
            "privateBundleDigest": report["privateBundleDigest"],
            "rows": report["rows"],
        })
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "analysis.json"
            write_stage1_development_analysis(report, path)
            replayed = replay_stage1_development_analysis(path)
            self.assertEqual(replayed["rows"][0]["runnerStatus"], "blocked")
            self.assertEqual(replayed["rows"][0]["evaluatorStatus"], "not_run")
            self.assertIsNone(replayed["rows"][0]["finiteOracle"]["modelPass"])

    def test_stage1_replay_preserves_completed_v01_analysis(self):
        report = self._valid_replay_report()
        report["schema"] = "aleph-pilot-a-stage1-development-analysis/0.1.0"
        report.pop("finiteOracle")
        for row in report["rows"]:
            row.pop("finiteOracle")
            row.pop("failureCode", None)
        report["archiveDigest"] = digest({
            "targetSetDigest": report["targetSetDigest"],
            "privateBundleDigest": report["privateBundleDigest"],
            "rows": report["rows"],
        })
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "analysis-v01.json"
            write_stage1_development_analysis(report, path)
            replayed = replay_stage1_development_analysis(path)
            self.assertEqual(replayed["schema"], "aleph-pilot-a-stage1-development-analysis/0.1.0")

    def test_stage1_replay_rejects_inconsistent_finite_oracle_summary(self):
        report = self._valid_replay_report()
        report["finiteOracle"]["modelPass"] -= 1
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "analysis.json"
            write_stage1_development_analysis(report, path)
            with self.assertRaisesRegex(Stage1AnalysisError, "finiteOracle summary"):
                replay_stage1_development_analysis(path)

    def test_stage1_replay_rejects_rehashed_target_and_bundle_identity_changes(self):
        original = self._valid_replay_report()
        mutations = (
            ("target digest", lambda value: value["rows"][0].__setitem__("targetDigest", digest("other-target")), "targetDigest does not match frozen target"),
            ("bundle digest", lambda value: value["rows"][0].__setitem__("bundleDigest", digest("other-bundle")), "bundleDigest does not match top-level binding"),
            ("target-set digest", lambda value: value.__setitem__("targetSetDigest", digest("other-target-set")), "targetSetDigest does not match the frozen Stage-1 target set"),
        )
        for description, mutate, error in mutations:
            with self.subTest(description=description), TemporaryDirectory() as temporary:
                report = json.loads(json.dumps(original))
                mutate(report)
                report["archiveDigest"] = digest({
                    "targetSetDigest": report["targetSetDigest"],
                    "privateBundleDigest": report["privateBundleDigest"],
                    "rows": report["rows"],
                })
                path = Path(temporary) / "analysis.json"
                write_stage1_development_analysis(report, path)
                with self.assertRaisesRegex(Stage1AnalysisError, error):
                    replay_stage1_development_analysis(path)


if __name__ == "__main__":
    unittest.main()
