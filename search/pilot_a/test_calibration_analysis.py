import unittest

from search.pilot_a.calibration_analysis import (
    CalibrationAnalysisError,
    CalibrationRow,
    analyze_calibration_rows,
)
from search.pilot_a.synthetic_calibration import build_synthetic_calibration_bundle


TARGET_IDS = {
    target.calibration_class: target.target_id
    for target in build_synthetic_calibration_bundle().targets
}


def _row(target_class, phase, seed, method, *, status="completed", reliable=None, length=None, block=None):
    return CalibrationRow(
        target_id=TARGET_IDS[target_class],
        target_class=target_class,
        method_id=method,
        phase=phase,
        seed=seed,
        length_stratum="short",
        status=status,
        reliable=reliable,
        length_tokens=length,
        target_block=block,
    )


class CalibrationAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        # Discovery favors raw-coordinate on reliability, while readable-search
        # is shorter. Confirmation reverses the reliability ordering.
        exact_discovery = (
            ("seed-a", True, True),
            ("seed-b", True, False),
            ("seed-c", False, False),
        )
        for seed, raw_pass, readable_pass in exact_discovery:
            self.rows.extend((
                _row("exact", "discovery", seed, "raw-coordinate", reliable=raw_pass, length=5),
                _row("exact", "discovery", seed, "readable-search", reliable=readable_pass, length=3),
            ))
        self.rows.extend((
            _row("exact", "confirmation", "seed-d", "raw-coordinate", reliable=False, length=4),
            _row("exact", "confirmation", "seed-d", "readable-search", reliable=True, length=6),
            _row("semantic", "discovery", "seed-e", "raw-coordinate", status="blocked"),
            _row("semantic", "discovery", "seed-e", "readable-search", reliable=True, length=2),
            _row("semantic", "confirmation", "seed-f", "raw-coordinate", status="failed"),
            _row("semantic", "confirmation", "seed-f", "readable-search", reliable=False, length=4),
        ))

    def test_separate_class_frontiers_contrasts_and_rank_reversal(self):
        result = analyze_calibration_rows(self.rows)
        self.assertFalse(result["scientificUse"])
        self.assertEqual(result["purpose"], "synthetic calibration smoke only")

        exact_discovery = next(
            item for item in result["frontiers"]
            if item["targetClass"] == "exact" and item["phase"] == "discovery"
        )
        semantic_discovery = next(
            item for item in result["frontiers"]
            if item["targetClass"] == "semantic" and item["phase"] == "discovery"
        )
        self.assertEqual(
            {point["methodId"] for point in exact_discovery["points"]},
            {"raw-coordinate", "readable-search"},
        )
        raw_point = next(point for point in exact_discovery["points"] if point["methodId"] == "raw-coordinate")
        self.assertAlmostEqual(raw_point["reliability"], 2 / 3)
        self.assertEqual([point["methodId"] for point in semantic_discovery["points"]], ["readable-search"])
        self.assertEqual(semantic_discovery["points"][0]["reliability"], 1.0)

        reversal = result["discoveryToConfirmationRankReversals"]
        self.assertEqual(len(reversal), 1)
        self.assertEqual(reversal[0]["targetClass"], "exact")
        self.assertEqual(reversal[0]["discoveryRanks"], [1, 2])
        self.assertEqual(reversal[0]["confirmationRanks"], [2, 1])

        exact_contrast = next(
            item for item in result["rawReadableContrasts"]
            if item["targetClass"] == "exact" and item["phase"] == "confirmation"
        )
        self.assertEqual(exact_contrast["readableMinusRawReliability"], 1.0)
        self.assertEqual(exact_contrast["readableMinusRawLengthTokens"], 2.0)

    def test_coverage_keeps_failed_and_blocked_rows_visible(self):
        result = analyze_calibration_rows(self.rows)
        blocked = next(
            item for item in result["coverage"]
            if item["targetClass"] == "semantic"
            and item["phase"] == "discovery"
            and item["methodId"] == "raw-coordinate"
        )
        failed = next(
            item for item in result["coverage"]
            if item["targetClass"] == "semantic"
            and item["phase"] == "confirmation"
            and item["methodId"] == "raw-coordinate"
        )
        self.assertEqual((blocked["scheduled"], blocked["blocked"], blocked["unavailable"]), (1, 1, 1))
        self.assertEqual((failed["scheduled"], failed["failed"], failed["unavailable"]), (1, 1, 0))
        semantic_null = next(
            item for item in result["randomIntersectionNulls"]
            if item["targetClass"] == "semantic" and item["phase"] == "discovery"
        )
        self.assertEqual(semantic_null["pairedCompleteTargets"], 0)
        self.assertEqual(semantic_null["unavailableTargets"], 1)
        self.assertIsNone(semantic_null["observedSharedCount"])

    def test_random_intersection_null_is_reproducible_and_block_restricted(self):
        rows = []
        passes = (("seed-a", True, True), ("seed-b", True, False), ("seed-c", False, False))
        for seed, raw_pass, readable_pass in passes:
            rows.extend((
                _row("exact", "discovery", seed, "raw-coordinate", reliable=raw_pass, length=5),
                _row("exact", "discovery", seed, "readable-search", reliable=readable_pass, length=3),
            ))
        unblocked = analyze_calibration_rows(rows, null_replicates=200, permutation_seed=9)
        same = analyze_calibration_rows(rows, null_replicates=200, permutation_seed=9)
        null = unblocked["randomIntersectionNulls"][0]
        self.assertEqual(null, same["randomIntersectionNulls"][0])
        self.assertEqual((null["rawPassCount"], null["readablePassCount"], null["observedSharedCount"]), (2, 1, 1))
        self.assertFalse(null["blockRestricted"])
        self.assertGreater(null["nullEmptyIntersectionRate"], 0.0)
        self.assertLess(null["nullEmptyIntersectionRate"], 1.0)
        self.assertLessEqual(null["nullInterval95"]["lower"], null["nullInterval95"]["upper"])

        blocked_rows = []
        for seed, raw_pass, readable_pass in passes:
            blocked_rows.extend((
                _row("exact", "discovery", seed, "raw-coordinate", reliable=raw_pass, length=5, block="exact-target-block"),
                _row("exact", "discovery", seed, "readable-search", reliable=readable_pass, length=3, block="exact-target-block"),
            ))
        restricted = analyze_calibration_rows(blocked_rows, null_replicates=200)["randomIntersectionNulls"][0]
        self.assertTrue(restricted["blockRestricted"])
        self.assertEqual((restricted["rawPassCount"], restricted["readablePassCount"]), (2, 1))
        self.assertGreater(restricted["nullEmptyIntersectionRate"], 0.0)
        self.assertLess(restricted["nullEmptyIntersectionRate"], 1.0)
        self.assertEqual(restricted["nullInterval95"], {"lower": 0.0, "upper": 1.0})
        self.assertTrue(restricted["nullIdentified"])
        self.assertIsNone(restricted["degenerateReason"])

    def test_random_intersection_null_marks_singleton_block_degenerate(self):
        rows = [
            _row("exact", "confirmation", "singleton", "raw-coordinate", reliable=True, length=5, block="one"),
            _row("exact", "confirmation", "singleton", "readable-search", reliable=False, length=3, block="one"),
        ]
        result = analyze_calibration_rows(rows, null_replicates=100)
        null = next(
            item for item in result["randomIntersectionNulls"]
            if item["targetClass"] == "exact" and item["phase"] == "confirmation"
        )
        self.assertFalse(null["nullIdentified"])
        self.assertEqual(null["degenerateReason"], "singleton_exchangeability_block")
        self.assertIsNone(null["nullInterval95"])
        self.assertIsNone(null["nullEmptyIntersectionRate"])

    def test_rejects_unpaired_or_non_synthetic_rows(self):
        with self.assertRaisesRegex(CalibrationAnalysisError, "must belong to the synthetic"):
            CalibrationRow(
                target_id="scientific-target-1",
                target_class="exact",
                method_id="raw-coordinate",
                phase="discovery",
                seed="s1",
                length_stratum="short",
                status="completed",
                reliable=True,
                length_tokens=3,
            )
        with self.assertRaisesRegex(CalibrationAnalysisError, "every target/phase/seed"):
            analyze_calibration_rows(self.rows[:-1])


if __name__ == "__main__":
    unittest.main()
