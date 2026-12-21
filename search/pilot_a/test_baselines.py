import unittest
from dataclasses import replace

from search.engine.canonical import digest
from search.engine.ledger import Reservation, new_ledger
from search.pilot_a.baselines import (
    BaselineError,
    BaselineFacade,
    BaselineReceipt,
    BaselineRequest,
    BudgetUsage,
    baseline_receipt_from_canonical,
    baseline_request_from_canonical,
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

    def test_phase_split_policy_is_fail_closed(self):
        request = self.facade.request(
            "dev-1", "seed-1", request_payload={}, ledger=self.ledger,
            reservation_id="r1", phase="discovery",
        )
        self.assertEqual(request.allowed_splits, ("development",))
        with self.assertRaisesRegex(BaselineError, "not in allowed_splits"):
            self.facade.request(
                "heldout-1", "seed-1", request_payload={}, ledger=self.ledger,
                reservation_id="r1", phase="discovery",
            )
        with self.assertRaisesRegex(BaselineError, "not in allowed_splits|not permitted"):
            self.facade.request(
                "confirm-1", "seed-1", request_payload={}, ledger=self.ledger,
                reservation_id="r1", phase="confirmation", allowed_splits=("held_out",),
            )

    def test_explicit_held_out_phase_is_the_only_held_out_path(self):
        request = self.facade.request(
            "heldout-1", "seed-1", request_payload={}, ledger=self.ledger,
            reservation_id="r1", phase="held_out",
        )
        self.assertEqual(request.target_split, "held_out")
        self.assertEqual(request.allowed_splits, ("held_out",))

    def test_visibility_and_copy_policy_are_bound_to_facade(self):
        facade = BaselineFacade(
            self.manifest, "aleph", "audited_search",
            target_visibility="predicate_only", copy_policy="copy_restricted",
        )
        request = facade.request(
            "dev-1", "seed-1", request_payload={}, ledger=self.ledger,
            reservation_id="r1",
        )
        self.assertEqual(request.target_visibility, "predicate_only")
        self.assertEqual(request.copy_policy, "copy_restricted")
        with self.assertRaisesRegex(BaselineError, "targetVisibility"):
            facade.request(
                "dev-1", "seed-1", request_payload={}, ledger=self.ledger,
                reservation_id="r1", target_visibility="target_text",
            )

    def test_visibility_copy_policy_rejects_contradictory_pair(self):
        with self.assertRaisesRegex(BaselineError, "target_text.*no_target_content"):
            BaselineFacade(
                self.manifest, "aleph", "audited_search",
                target_visibility="target_text", copy_policy="no_target_content",
            )

        with self.assertRaisesRegex(BaselineError, "target_text.*no_target_content"):
            BaselineRequest(
                manifest_digest=self.manifest.digest,
                method_id="aleph", baseline_kind="audited_search",
                adapter_id="adapter", code_revision="rev", config_digest=self.manifest.digest,
                target_id="dev-1", model_id=self.manifest.model_id, model_revision=self.manifest.model_revision, seed="seed-1",
                access_tier="black_box", budget=self.facade.method.budget, reservation_id="r1",
                ledger_digest=self.ledger.ledger_digest, payload_digest=self.manifest.digest,
                target_visibility="target_text", copy_policy="no_target_content",
            )

    def test_request_round_trip_preserves_phase_and_visibility(self):
        request = self.facade.request(
            "confirm-1", "seed-1", request_payload={}, ledger=self.ledger,
            reservation_id="r1", phase="confirmation",
        )
        parsed = baseline_request_from_canonical(request.to_canonical())
        self.assertEqual(parsed.phase, "confirmation")
        self.assertEqual(parsed.target_split, "confirmation")
        self.assertEqual(parsed.allowed_splits, ("confirmation",))
        self.assertEqual(parsed.target_visibility, "digest_only")

    def test_parser_rejects_tampered_phase_policy(self):
        request = self.facade.request(
            "dev-1", "seed-1", request_payload={}, ledger=self.ledger,
            reservation_id="r1",
        )
        value = request.to_canonical()
        value["allowedSplits"] = ["held_out"]
        with self.assertRaises(BaselineError):
            baseline_request_from_canonical(value)


if __name__ == "__main__":
    unittest.main()
