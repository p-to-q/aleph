import unittest

from search.engine.ledger import new_ledger
from search.pilot_a.baselines import BaselineFacade
from search.pilot_a.deterministic_baselines import (
    ExplicitReconstructionAdapter,
    GenericInstructionAdapter,
    RandomControlAdapter,
    deterministic_baseline_adapters,
)
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.tests import make_manifest


class DeterministicBaselineTests(unittest.TestCase):
    def setUp(self):
        self.manifest = manifest_from_canonical(make_manifest())

    def ledger(self):
        return new_ledger(
            nesting_rule="t_dec_nested_in_w_search",
            scheduler_model="pilot-a-deterministic-v0",
            model_manifest={"model": self.manifest.model_id, "revision": self.manifest.model_revision},
        )

    def test_three_adapters_are_deterministic_and_emit_bound_receipts(self):
        adapters = deterministic_baseline_adapters()
        self.assertEqual({type(adapter) for adapter in adapters}, {ExplicitReconstructionAdapter, GenericInstructionAdapter, RandomControlAdapter})
        for adapter in adapters:
            ledger = self.ledger()
            facade = BaselineFacade(self.manifest, "aleph", adapter.baseline_kind)
            first = adapter.run(facade, "dev-1", "seed-1", ledger=ledger)
            self.assertEqual(first.receipt.status, "completed")
            self.assertIsNotNone(first.candidate)
            self.assertEqual(first.receipt.reservation_id, first.request.reservation_id)
            self.assertEqual(ledger.settled_reservations[first.request.reservation_id], "committed")
            self.assertEqual(first.digest, adapter.run(facade, "dev-1", "seed-1", ledger=self.ledger()).digest)

    def test_random_control_changes_with_seed(self):
        adapter = RandomControlAdapter()
        facade = BaselineFacade(self.manifest, "aleph", adapter.baseline_kind)
        first = adapter.run(facade, "dev-1", "seed-1", ledger=self.ledger())
        second = adapter.run(facade, "dev-1", "seed-2", ledger=self.ledger())
        self.assertNotEqual(first.candidate, second.candidate)

    def test_random_control_is_target_blind_for_a_fixed_seed(self):
        adapter = RandomControlAdapter()
        facade = BaselineFacade(self.manifest, "aleph", adapter.baseline_kind)
        first = adapter.run(facade, "dev-1", "seed-1", ledger=self.ledger())
        second = adapter.run(facade, "confirm-1", "seed-1", ledger=self.ledger())
        self.assertEqual(first.candidate, second.candidate)

    def test_unavailable_fixture_keeps_blocked_receipt_and_failed_settlement(self):
        adapter = ExplicitReconstructionAdapter()
        ledger = self.ledger()
        facade = BaselineFacade(self.manifest, "aleph", adapter.baseline_kind)
        result = adapter.run(facade, "dev-1", "seed-1", ledger=ledger, available=False)
        self.assertIsNone(result.candidate)
        self.assertEqual(result.receipt.status, "blocked")
        self.assertEqual(result.receipt.failure_code, "blocked_no_model")
        self.assertEqual(ledger.settled_reservations[result.request.reservation_id], "failed")

    def test_kind_mismatch_and_duplicate_reservation_fail_closed(self):
        adapter = ExplicitReconstructionAdapter()
        facade = BaselineFacade(self.manifest, "aleph", "generic_instruction")
        with self.assertRaisesRegex(Exception, "baseline kind"):
            adapter.run(facade, "dev-1", "seed-1", ledger=self.ledger())
        ledger = self.ledger()
        facade = BaselineFacade(self.manifest, "aleph", adapter.baseline_kind)
        reservation_id = "fixed-reservation"
        adapter.run(facade, "dev-1", "seed-1", ledger=ledger, reservation_id=reservation_id)
        with self.assertRaises(Exception):
            adapter.run(facade, "dev-1", "seed-1", ledger=ledger, reservation_id=reservation_id)


if __name__ == "__main__":
    unittest.main()
