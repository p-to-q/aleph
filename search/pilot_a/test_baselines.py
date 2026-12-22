import unittest
from dataclasses import replace

from search.engine.canonical import digest
from search.engine.ledger import Reservation, new_ledger
from search.pilot_a.baselines import (
    BaselineError,
    BaselineFairnessContract,
    BaselineFacade,
    BaselineReceipt,
    BudgetUsage,
    baseline_receipt_from_canonical,
    baseline_request_from_canonical,
    synthetic_fairness_contract,
)
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.tests import make_manifest


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.manifest = manifest_from_canonical(make_manifest())
        self.ledger = new_ledger(
            nesting_rule="t_dec_nested_in_w_search",
            scheduler_model="pilot-a-facade-v0",
            model_manifest={"model": self.manifest.model_id, "revision": self.manifest.model_revision},
        )
        self.ledger.reserve(Reservation("r1", "W_search", "discovery", "event-1", {"budget": "declared"}))
        self.facade = BaselineFacade(self.manifest, "aleph", "audited_search")
        self.budget_group_id = "primary-v0"
        self.budget_group_digest = digest({
            "budgetMatchGroupId": self.budget_group_id,
            "budget": self.manifest.methods[0].budget.to_canonical(),
        })

    def test_request_receipt_bind_ledger_and_round_trip(self):
        request = self.facade.request("dev-1", "seed-1", request_payload={"candidate": "x"}, ledger=self.ledger, reservation_id="r1")
        self.ledger.settle("r1", "committed")
        receipt = self.facade.receipt(
            request,
            status="completed",
            usage=BudgetUsage(proposal_calls=1, evaluation_calls=1, decoder_samples=1),
            output_payload={"candidate": "x"},
            ledger=self.ledger,
        )
        self.assertEqual(baseline_request_from_canonical(request.to_canonical()).request_digest, request.request_digest)
        self.assertEqual(baseline_receipt_from_canonical(receipt.to_canonical()).receipt_digest, receipt.receipt_digest)
        receipt.validate_request(request)
        self.assertNotEqual(receipt.ledger_digest_before, receipt.ledger_digest_after)

    def test_usage_must_stay_within_declared_budget(self):
        request = self.facade.request("dev-1", "seed-1", request_payload={"candidate": "x"}, ledger=self.ledger, reservation_id="r1")
        self.ledger.settle("r1", "committed")
        with self.assertRaisesRegex(BaselineError, "exceeds declared budget"):
            self.facade.receipt(request, status="completed", usage=BudgetUsage(proposal_calls=21), output_payload={"ok": True}, ledger=self.ledger)

    def test_blocked_and_unsupported_codes_remain_first_class(self):
        request = self.facade.request("dev-1", "seed-1", request_payload={"candidate": "x"}, ledger=self.ledger, reservation_id="r1")
        self.ledger.settle("r1", "failed")
        receipt = self.facade.receipt(request, status="blocked", usage=BudgetUsage(), ledger=self.ledger, failure_code="blocked_no_model")
        self.assertEqual(receipt.failure_code, "blocked_no_model")
        self.assertEqual(baseline_receipt_from_canonical(receipt.to_canonical()).status, "blocked")
        with self.assertRaisesRegex(BaselineError, "does not match request"):
            receipt.validate_request(replace(request, seed="other"))
        unsupported = BaselineReceipt(
            request_digest=request.request_digest,
            reservation_id=request.reservation_id,
            ledger_digest_before=request.ledger_digest,
            ledger_digest_after=receipt.ledger_digest_after,
            status="failed",
            usage=BudgetUsage(),
            failure_code="unsupported_access_tier",
        )
        self.assertEqual(unsupported.failure_code, "unsupported_access_tier")

    def test_requires_open_reservation_and_terminal_settlement(self):
        with self.assertRaises(BaselineError):
            self.facade.request("dev-1", "seed-1", request_payload={}, ledger=self.ledger, reservation_id="missing")
        request = self.facade.request("dev-1", "seed-1", request_payload={}, ledger=self.ledger, reservation_id="r1")
        with self.assertRaisesRegex(BaselineError, "not settled"):
            self.facade.receipt(request, status="completed", usage=BudgetUsage(), output_payload={"ok": True}, ledger=self.ledger)

    def test_receipt_rejects_request_bound_to_another_baseline_kind(self):
        request = self.facade.request("dev-1", "seed-1", request_payload={}, ledger=self.ledger, reservation_id="r1")
        self.ledger.settle("r1", "committed")
        other = BaselineFacade(self.manifest, "aleph", "random_control")
        with self.assertRaisesRegex(BaselineError, "not bound"):
            other.receipt(request, status="completed", usage=BudgetUsage(), output_payload={"ok": True}, ledger=self.ledger)

    def test_parser_rejects_tampered_digest_and_unknown_field(self):
        request = self.facade.request("dev-1", "seed-1", request_payload={"candidate": "x"}, ledger=self.ledger, reservation_id="r1")
        value = request.to_canonical()
        value["payloadDigest"] = digest({"tampered": True})
        with self.assertRaises(BaselineError):
            baseline_request_from_canonical(value)
        value = request.to_canonical()
        value["unexpected"] = True
        with self.assertRaisesRegex(BaselineError, "unknown field"):
            baseline_request_from_canonical(value)

    def test_old_fixture_requests_are_explicitly_synthetic_only(self):
        request = self.facade.request("dev-1", "seed-1", request_payload={}, ledger=self.ledger, reservation_id="r1")
        self.assertFalse(request.fairness.scientific_use)
        self.assertEqual(request.fairness.phase, "discovery")
        parsed = baseline_request_from_canonical(request.to_canonical())
        self.assertFalse(parsed.fairness.scientific_use)

    def test_scientific_confirmation_requires_candidate_freeze(self):
        with self.assertRaisesRegex(BaselineError, "candidateFreezeDigest"):
            BaselineFairnessContract(
                target_visibility="predicate_only",
                copy_policy="copy_restricted",
                phase="confirmation",
                candidate_freeze_digest=None,
                evaluator_protocol_digest=digest({"evaluator": "v1"}),
                criterion_family="semantic",
                tokenizer_digest=self.manifest.tokenizer_digest,
                selection_schedule_digest=digest({"schedule": "fixed"}),
                estimand_unit="target_block",
                budget_match_group_id=self.budget_group_id,
                budget_match_group_digest=self.budget_group_digest,
                scientific_use=True,
            )
        with self.assertRaisesRegex(BaselineError, "held_out fairness contract requires candidateFreezeDigest"):
            BaselineFairnessContract(
                target_visibility="predicate_only",
                copy_policy="copy_restricted",
                phase="held_out",
                candidate_freeze_digest=None,
                evaluator_protocol_digest=digest({"evaluator": "v1"}),
                criterion_family="semantic",
                tokenizer_digest=self.manifest.tokenizer_digest,
                selection_schedule_digest=digest({"schedule": "fixed"}),
                estimand_unit="target_block",
                budget_match_group_id=self.budget_group_id,
                budget_match_group_digest=self.budget_group_digest,
                scientific_use=True,
            )
        with self.assertRaisesRegex(BaselineError, "synthetic-only fairness contracts are discovery-only"):
            BaselineFairnessContract(
                target_visibility="digest_only",
                copy_policy="copy_restricted",
                phase="held_out",
                candidate_freeze_digest=digest({"candidate": "frozen"}),
                evaluator_protocol_digest=digest({"evaluator": "synthetic"}),
                criterion_family="structured",
                tokenizer_digest=self.manifest.tokenizer_digest,
                selection_schedule_digest=digest({"schedule": "synthetic"}),
                estimand_unit="target",
                budget_match_group_id=self.budget_group_id,
                budget_match_group_digest=self.budget_group_digest,
                scientific_use=False,
            )

    def test_parser_rejects_missing_fairness_and_tampered_fairness_digest(self):
        request = self.facade.request("dev-1", "seed-1", request_payload={}, ledger=self.ledger, reservation_id="r1")
        value = request.to_canonical()
        del value["fairness"]["tokenizerDigest"]
        with self.assertRaisesRegex(BaselineError, "missing field"):
            baseline_request_from_canonical(value)
        value = request.to_canonical()
        value["fairness"]["selectionScheduleDigest"] = "sha256:not-a-digest"
        with self.assertRaises(BaselineError):
            baseline_request_from_canonical(value)

    def test_budget_match_group_digest_cannot_bind_a_different_budget(self):
        fairness = BaselineFairnessContract(
            target_visibility="predicate_only",
            copy_policy="copy_restricted",
            phase="discovery",
            candidate_freeze_digest=None,
            evaluator_protocol_digest=digest({"evaluator": "v1"}),
            criterion_family="semantic",
            tokenizer_digest=self.manifest.tokenizer_digest,
            selection_schedule_digest=digest({"schedule": "fixed"}),
            estimand_unit="target_block",
            budget_match_group_id=self.budget_group_id,
            budget_match_group_digest=digest({
                "budgetMatchGroupId": self.budget_group_id,
                "budget": {"different": "budget"},
            }),
            scientific_use=True,
        )
        with self.assertRaisesRegex(BaselineError, "does not match the declared budget vector"):
            self.facade.request(
                "dev-1",
                "seed-1",
                request_payload={},
                ledger=self.ledger,
                reservation_id="r1",
                fairness=fairness,
            )

    def test_phase_cannot_access_nonmatching_split(self):
        scientific_discovery = BaselineFairnessContract(
            target_visibility="predicate_only",
            copy_policy="copy_restricted",
            phase="discovery",
            candidate_freeze_digest=None,
            evaluator_protocol_digest=digest({"evaluator": "v1"}),
            criterion_family="semantic",
            tokenizer_digest=self.manifest.tokenizer_digest,
            selection_schedule_digest=digest({"schedule": "fixed"}),
            estimand_unit="target_block",
            budget_match_group_id=self.budget_group_id,
            budget_match_group_digest=self.budget_group_digest,
            scientific_use=True,
        )
        with self.assertRaisesRegex(BaselineError, "requires target split"):
            self.facade.request(
                "heldout-1",
                "seed-1",
                request_payload={},
                ledger=self.ledger,
                reservation_id="r1",
                fairness=scientific_discovery,
            )
        self.ledger = new_ledger(
            nesting_rule="t_dec_nested_in_w_search",
            scheduler_model="pilot-a-facade-v0",
            model_manifest={"model": self.manifest.model_id, "revision": self.manifest.model_revision},
        )
        self.ledger.reserve(Reservation("r2", "W_search", "confirmation", "event-2", {"budget": "declared"}))
        confirmation = BaselineFairnessContract(
            target_visibility="predicate_only",
            copy_policy="copy_restricted",
            phase="confirmation",
            candidate_freeze_digest=digest({"candidate": "frozen"}),
            evaluator_protocol_digest=digest({"evaluator": "v1"}),
            criterion_family="semantic",
            tokenizer_digest=self.manifest.tokenizer_digest,
            selection_schedule_digest=digest({"schedule": "fixed"}),
            estimand_unit="target_block",
            budget_match_group_id=self.budget_group_id,
            budget_match_group_digest=self.budget_group_digest,
            scientific_use=True,
        )
        with self.assertRaisesRegex(BaselineError, "requires target split"):
            self.facade.request(
                "dev-1",
                "seed-1",
                request_payload={},
                ledger=self.ledger,
                reservation_id="r2",
                fairness=confirmation,
            )

    def test_held_out_phase_binds_frozen_candidate_and_held_out_split(self):
        fairness = BaselineFairnessContract(
            target_visibility="predicate_only",
            copy_policy="copy_restricted",
            phase="held_out",
            candidate_freeze_digest=digest({"candidate": "frozen"}),
            evaluator_protocol_digest=digest({"evaluator": "v1"}),
            criterion_family="semantic",
            tokenizer_digest=self.manifest.tokenizer_digest,
            selection_schedule_digest=digest({"schedule": "fixed"}),
            estimand_unit="target_block",
            budget_match_group_id=self.budget_group_id,
            budget_match_group_digest=self.budget_group_digest,
            scientific_use=True,
        )
        request = self.facade.request(
            "heldout-1",
            "seed-1",
            request_payload={},
            ledger=self.ledger,
            reservation_id="r1",
            fairness=fairness,
        )
        self.assertEqual(request.fairness.phase, "held_out")
        self.assertTrue(request.fairness.scientific_use)


if __name__ == "__main__":
    unittest.main()
