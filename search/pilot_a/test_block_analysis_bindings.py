import copy
import unittest

from search.engine.canonical import digest
from search.pilot_a.block_analysis_bindings import (
    BlockAnalysisBindingError,
    validate_archive_aware_block_analysis,
)
from search.pilot_a.calibration_observations import (
    SYNTHETIC_PROMPT_LENGTH_METRIC_ID,
)
from search.pilot_a import test_cross_module_rehearsal as rehearsal


class BlockAnalysisBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rehearsal.CrossModuleRehearsalTests.setUpClass()
        helper = rehearsal.CrossModuleRehearsalTests(
            "test_block_analysis_replays_included_and_excluded_pairs_and_rejects_tamper"
        )
        cls.archive, cls.observation_artifact, cls.parsed = helper._build_archive_and_observations()
        cls.analysis = helper._block_artifact(cls.archive, cls.parsed)

    @staticmethod
    def _analysis_digest(value):
        without = {key: item for key, item in value.items() if key != "analysisDigest"}
        return digest(without)

    def test_object_and_canonical_paths_round_trip(self):
        validated = validate_archive_aware_block_analysis(
            self.analysis,
            self.archive,
            self.parsed,
        )
        self.assertEqual(validated, self.analysis)
        validated_from_canonical = validate_archive_aware_block_analysis(
            self.analysis.to_canonical(),
            self.archive,
            self.observation_artifact.to_canonical(),
        )
        self.assertEqual(validated_from_canonical, self.analysis)

    def test_rejects_wrong_manifest_or_archive_digest(self):
        for field, expected in (
            ("manifestDigest", "manifestDigest"),
            ("archiveDigest", "archiveDigest"),
        ):
            with self.subTest(field=field):
                value = self.analysis.to_canonical()
                value[field] = digest({"wrong": field})
                value["analysisDigest"] = self._analysis_digest(value)
                with self.assertRaisesRegex(BlockAnalysisBindingError, expected):
                    validate_archive_aware_block_analysis(value, self.archive, self.parsed)

    def test_rejects_unknown_source_record_after_digest_recomputation(self):
        value = self.analysis.to_canonical()
        value["pairs"][0]["sourceRecordDigestA"] = digest({"unknown": "record"})
        value["analysisDigest"] = self._analysis_digest(value)
        with self.assertRaisesRegex(BlockAnalysisBindingError, "not in archive"):
            validate_archive_aware_block_analysis(value, self.archive, self.parsed)

    def test_rejects_method_status_and_block_mismatches(self):
        cases = []

        method = self.analysis.to_canonical()
        method["methodA"] = "readable-search"
        for pair in method["pairs"]:
            pair["methodA"] = "readable-search"
        method["analysisDigest"] = self._analysis_digest(method)
        cases.append((method, "methodA.*archive record"))

        status = self.analysis.to_canonical()
        status["pairs"][1]["statusA"] = "failed"
        status["pairs"][1]["outcomeA"] = None
        status["pairs"][1]["sourceOutputDigestA"] = None
        status["pairs"][1]["sourceReceiptDigestA"] = None
        status["analysisDigest"] = self._analysis_digest(status)
        cases.append((status, "statusA.*archive record"))

        block = self.analysis.to_canonical()
        block["pairs"][0]["blockId"] = "wrong-block"
        block["analysisDigest"] = self._analysis_digest(block)
        cases.append((block, "blockId.*targetBlock"))

        for value, expected in cases:
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(BlockAnalysisBindingError, expected):
                    validate_archive_aware_block_analysis(value, self.archive, self.parsed)

    def test_rejects_source_and_evaluator_provenance_mismatches(self):
        cases = []
        source_receipt = self.analysis.to_canonical()
        source_receipt["pairs"][0]["sourceReceiptDigestA"] = digest({"wrong": "receipt"})
        source_receipt["analysisDigest"] = self._analysis_digest(source_receipt)
        cases.append((source_receipt, "sourceReceiptDigestA"))

        source_output = self.analysis.to_canonical()
        source_output["pairs"][0]["sourceOutputDigestA"] = digest({"wrong": "output"})
        source_output["analysisDigest"] = self._analysis_digest(source_output)
        cases.append((source_output, "sourceOutputDigestA"))

        evaluator_receipt = self.analysis.to_canonical()
        evaluator_receipt["pairs"][0]["evaluatorReceiptDigestA"] = digest({"wrong": "evaluator"})
        evaluator_receipt["analysisDigest"] = self._analysis_digest(evaluator_receipt)
        cases.append((evaluator_receipt, "evaluatorReceiptDigestA"))

        evaluator_protocol = self.analysis.to_canonical()
        evaluator_protocol["pairs"][0]["evaluatorProtocolDigestA"] = digest({"wrong": "protocol"})
        evaluator_protocol["analysisDigest"] = self._analysis_digest(evaluator_protocol)
        cases.append((evaluator_protocol, "evaluatorProtocolDigestA"))

        for value, expected in cases:
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(BlockAnalysisBindingError, expected):
                    validate_archive_aware_block_analysis(value, self.archive, self.parsed)

    def test_rejects_recomputed_outcome_tamper_against_evaluator_metric(self):
        value = self.analysis.to_canonical()
        value["pairs"][0]["outcomeA"] = 0.0
        value["analysisDigest"] = self._analysis_digest(value)
        with self.assertRaisesRegex(BlockAnalysisBindingError, "outcomeA disagrees with evaluator receipt metric"):
            validate_archive_aware_block_analysis(value, self.archive, self.parsed)

    def test_prompt_length_metric_is_bound_to_receipt_value(self):
        value = self.analysis.to_canonical()
        value["metricId"] = SYNTHETIC_PROMPT_LENGTH_METRIC_ID
        value["pairs"][0]["outcomeA"] = 7.0
        value["pairs"][0]["outcomeB"] = 5.0
        value["pairs"][1]["outcomeA"] = 7.0
        value["analysisDigest"] = self._analysis_digest(value)
        bound = validate_archive_aware_block_analysis(value, self.archive, self.parsed)
        self.assertEqual(bound.metric_id, SYNTHETIC_PROMPT_LENGTH_METRIC_ID)

        value["pairs"][0]["outcomeB"] = 6.0
        value["analysisDigest"] = self._analysis_digest(value)
        with self.assertRaisesRegex(BlockAnalysisBindingError, "outcomeB disagrees with evaluator receipt metric"):
            validate_archive_aware_block_analysis(value, self.archive, self.parsed)

    def test_rejects_unregistered_metric_id(self):
        value = self.analysis.to_canonical()
        value["metricId"] = "caller-defined-unbound-metric"
        value["analysisDigest"] = self._analysis_digest(value)
        with self.assertRaisesRegex(BlockAnalysisBindingError, "no registered evaluator-receipt binding"):
            validate_archive_aware_block_analysis(value, self.archive, self.parsed)

    def test_rejects_reusing_one_archive_record_in_two_pairs(self):
        value = self.analysis.to_canonical()
        value["pairs"][1]["sourceRecordDigestA"] = value["pairs"][0]["sourceRecordDigestA"]
        value["analysisDigest"] = self._analysis_digest(value)
        with self.assertRaisesRegex(BlockAnalysisBindingError, "reused across"):
            validate_archive_aware_block_analysis(value, self.archive, self.parsed)

    def test_rejects_pairing_different_target_or_seed(self):
        value = self.analysis.to_canonical()
        value["pairs"][0]["sourceRecordDigestB"] = value["pairs"][1]["sourceRecordDigestB"]
        value["pairs"][0]["sourceReceiptDigestB"] = value["pairs"][1]["sourceReceiptDigestB"]
        value["pairs"][0]["sourceOutputDigestB"] = value["pairs"][1]["sourceOutputDigestB"]
        value["pairs"][0]["evaluatorReceiptDigestB"] = value["pairs"][1]["evaluatorReceiptDigestB"]
        value["pairs"][0]["evaluatorProtocolDigestB"] = value["pairs"][1]["evaluatorProtocolDigestB"]
        value["pairs"][0]["statusB"] = value["pairs"][1]["statusB"]
        value["pairs"][0]["outcomeB"] = value["pairs"][1]["outcomeB"]
        value["pairs"][0]["included"] = False
        value["pairs"][0]["exclusionReason"] = "fixture mismatch"
        value["analysisDigest"] = self._analysis_digest(value)
        with self.assertRaisesRegex(BlockAnalysisBindingError, "not paired on the same target|blockId.*targetBlock"):
            validate_archive_aware_block_analysis(value, self.archive, self.parsed)


if __name__ == "__main__":
    unittest.main()
