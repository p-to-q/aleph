import copy
import json
import unittest
from pathlib import Path

from search.pilot_a.verify_local_mlx_query_trace import (
    QueryTraceAuditError,
    validate_artifact,
    verify_path,
)


RECEIPT = (
    Path(__file__).resolve().parent
    / "calibration"
    / "local-mlx-query-trace-qwen3-1p7b-20261223.json"
)


class QueryTraceAuditTests(unittest.TestCase):
    def setUp(self):
        self.artifact = json.loads(RECEIPT.read_text(encoding="utf-8"))

    def test_checked_in_receipt_passes_strict_source_bound_audit(self):
        result = verify_path(RECEIPT)
        self.assertTrue(result["valid"])
        self.assertTrue(result["sourceChecked"])
        self.assertEqual(result["rows"], 48)
        self.assertEqual(result["completed"], 48)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["firstTokenTop1"], 1)

    def test_duplicate_row_fails_even_with_recomputed_receipt_digest(self):
        artifact = copy.deepcopy(self.artifact)
        artifact["rows"][1] = dict(artifact["rows"][0])
        with self.assertRaisesRegex(QueryTraceAuditError, "reordered, duplicated, or incomplete"):
            validate_artifact(artifact, check_source=False)

    def test_summary_must_match_failure_inclusive_rows(self):
        artifact = copy.deepcopy(self.artifact)
        artifact["summary"]["failed"] = 1
        with self.assertRaisesRegex(QueryTraceAuditError, "summary"):
            validate_artifact(artifact, check_source=False)

    def test_mean_target_nll_must_match_token_values(self):
        artifact = copy.deepcopy(self.artifact)
        artifact["rows"][0]["meanTargetNll"] += 0.1
        with self.assertRaisesRegex(QueryTraceAuditError, "meanTargetNll"):
            validate_artifact(artifact, check_source=False)

    def test_producer_source_identity_is_checked(self):
        artifact = copy.deepcopy(self.artifact)
        artifact["producerSource"]["filesSha256"] = "sha256:" + "0" * 64
        with self.assertRaisesRegex(QueryTraceAuditError, "producer source identity"):
            validate_artifact(artifact)


if __name__ == "__main__":
    unittest.main()
