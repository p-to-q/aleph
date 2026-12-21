import unittest

from search.engine.canonical import digest
from search.pilot_a.statistics import (
    ConfirmationCell,
    ConfirmationError,
    ConfirmationPolicy,
    STATISTICS_SCHEMA,
    canonical_receipt,
    evaluate_confirmation,
    receipt_from_canonical,
)


class PilotStatisticsTests(unittest.TestCase):
    def setUp(self):
        self.policy = ConfirmationPolicy(
            policy_id="confirm-v0",
            candidate_ids=("candidate-a", "candidate-b"),
            constraint_ids=("fit", "stability"),
            sample_count=100,
            threshold=0.5,
            alpha=0.05,
        )

    def cell(self, candidate, constraint, passed, samples=100):
        return ConfirmationCell(
            candidate,
            constraint,
            passed,
            samples,
            digest({"candidate": candidate, "constraint": constraint, "samples": samples}),
        )

    def test_matrix_has_simultaneous_bounds_and_candidate_states(self):
        receipt = evaluate_confirmation(
            self.policy,
            [
                self.cell("candidate-a", "fit", 100),
                self.cell("candidate-a", "stability", 100),
                self.cell("candidate-b", "fit", 0),
                self.cell("candidate-b", "stability", 50),
            ],
        )
        self.assertTrue(receipt.complete)
        self.assertEqual(receipt.confirmed_candidate_ids, ("candidate-a",))
        self.assertEqual([candidate.outcome for candidate in receipt.candidates], ["confirmed", "rejected"])
        self.assertAlmostEqual(receipt.policy.per_cell_alpha, 0.0125)
        self.assertEqual(len(receipt.cells), 4)
        self.assertEqual(receipt.cells[0].outcome, "confirmed")
        self.assertEqual(receipt.cells[2].outcome, "rejected")

    def test_incomplete_sample_is_indeterminate_and_fail_closed(self):
        receipt = evaluate_confirmation(
            self.policy,
            [
                self.cell("candidate-a", "fit", 100),
                self.cell("candidate-a", "stability", 100),
                self.cell("candidate-b", "fit", 0, samples=0),
                self.cell("candidate-b", "stability", 0, samples=0),
            ],
        )
        self.assertFalse(receipt.complete)
        self.assertEqual(receipt.candidates[1].outcome, "indeterminate")

    def test_missing_duplicate_and_unknown_cells_are_rejected(self):
        cells = [self.cell("candidate-a", "fit", 100), self.cell("candidate-a", "stability", 100)]
        with self.assertRaisesRegex(ConfirmationError, "missing matrix cell"):
            evaluate_confirmation(self.policy, cells)
        with self.assertRaisesRegex(ConfirmationError, "duplicate matrix cell"):
            evaluate_confirmation(
                self.policy,
                cells + [cells[0], self.cell("candidate-b", "fit", 0), self.cell("candidate-b", "stability", 0)],
            )
        with self.assertRaisesRegex(ConfirmationError, "unknown matrix cell"):
            evaluate_confirmation(
                self.policy,
                cells + [self.cell("candidate-b", "fit", 0), self.cell("candidate-b", "stability", 0), self.cell("other", "fit", 0)],
            )

    def test_receipt_round_trip_and_unknown_field_rejection(self):
        receipt = evaluate_confirmation(
            self.policy,
            [
                self.cell("candidate-a", "fit", 100),
                self.cell("candidate-a", "stability", 100),
                self.cell("candidate-b", "fit", 0),
                self.cell("candidate-b", "stability", 0),
            ],
        )
        value = receipt.to_canonical()
        self.assertEqual(value["schema"], STATISTICS_SCHEMA)
        self.assertEqual(receipt_from_canonical(value).digest, receipt.digest)
        self.assertEqual(canonical_receipt(value), value)
        value["unexpected"] = True
        with self.assertRaisesRegex(ConfirmationError, "unknown field"):
            canonical_receipt(value)

    def test_receipt_rejects_cell_identity_reordering(self):
        receipt = evaluate_confirmation(
            self.policy,
            [
                self.cell("candidate-a", "fit", 100),
                self.cell("candidate-a", "stability", 100),
                self.cell("candidate-b", "fit", 100),
                self.cell("candidate-b", "stability", 100),
            ],
        )
        value = receipt.to_canonical()
        value["cells"][0], value["cells"][2] = value["cells"][2], value["cells"][0]
        with self.assertRaisesRegex(ConfirmationError, "receipt.cells"):
            canonical_receipt(value)


if __name__ == "__main__":
    unittest.main()
