import unittest
from collections.abc import Mapping

from search.engine.canonical import digest
from search.pilot_a.synthetic_calibration import build_synthetic_calibration_bundle
from search.pilot_a.synthetic_mlx_adapter import (
    SYNTHETIC_ADAPTER_PURPOSE,
    SyntheticAdapterContractError,
    run_synthetic_target_adapter,
)


class RecordingAdapter:
    def __init__(self, output=None, error=None):
        self.output = {"ok": True} if output is None else output
        self.error = error
        self.requests = []

    def run(self, request):
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return self.output


class SyntheticMLXAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = build_synthetic_calibration_bundle()
        cls.targets = {target.calibration_class: target for target in cls.bundle.targets}

    def _run(self, target_class, adapter):
        target = self.targets[target_class]
        return run_synthetic_target_adapter(
            bundle=self.bundle,
            expected_calibration_digest=self.bundle.digest,
            target_id=target.target_id,
            expected_target_digest=target.material.target_digest,
            adapter=adapter,
        )

    def test_payload_and_evaluator_predicate_are_bound_into_adapter_request(self):
        adapter = RecordingAdapter()

        result = self._run("exact", adapter)

        self.assertEqual(result.status, "completed")
        self.assertEqual(len(adapter.requests), 1)
        request = adapter.requests[0]
        self.assertEqual(request.payload, self.targets["exact"].material.material)
        self.assertEqual(request.evaluator_predicate, "exact_match_utf8_v0")
        self.assertEqual(request.material_digest, self.targets["exact"].material.material_digest)
        canonical = request.to_canonical()
        self.assertFalse(canonical["scientificUse"])
        self.assertFalse(canonical["countsTowardScientificDenominator"])
        self.assertEqual(canonical["purpose"], SYNTHETIC_ADAPTER_PURPOSE)
        self.assertFalse(result.to_canonical()["scientificUse"])
        self.assertFalse(result.to_canonical()["countsTowardScientificDenominator"])

    def test_semantic_payload_is_also_delivered_without_evaluating_predicate(self):
        adapter = RecordingAdapter()

        result = self._run("semantic", adapter)

        self.assertEqual(result.status, "completed")
        self.assertEqual(adapter.requests[0].payload, self.targets["semantic"].material.material)
        self.assertEqual(adapter.requests[0].evaluator_predicate, "semantic_stub_v0")

    def test_opaque_predicate_material_is_unsupported_and_never_dispatched(self):
        adapter = RecordingAdapter()

        result = self._run("behavior", adapter)

        self.assertEqual(result.status, "unsupported")
        self.assertEqual(result.failure_code, "unsupported_material_kind")
        self.assertEqual(adapter.requests, [])
        self.assertFalse(result.to_canonical()["scientificUse"])
        self.assertFalse(result.to_canonical()["countsTowardScientificDenominator"])

    def test_missing_adapter_is_blocked_without_dispatch(self):
        result = self._run("exact", None)

        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.failure_code, "blocked_missing_adapter")
        self.assertFalse(result.to_canonical()["scientificUse"])
        self.assertFalse(result.to_canonical()["countsTowardScientificDenominator"])

    def test_manifest_and_target_digest_mismatches_fail_before_dispatch(self):
        target = self.targets["exact"]
        adapter = RecordingAdapter()
        calls = (
            {"expected_calibration_digest": digest({"wrong": "manifest"}),
             "expected_target_digest": target.material.target_digest},
            {"expected_calibration_digest": self.bundle.digest,
             "expected_target_digest": digest({"wrong": "target"})},
        )
        for binding in calls:
            with self.subTest(binding=binding), self.assertRaises(SyntheticAdapterContractError):
                run_synthetic_target_adapter(
                    bundle=self.bundle,
                    target_id=target.target_id,
                    adapter=adapter,
                    **binding,
                )
        self.assertEqual(adapter.requests, [])

    def test_unknown_target_fails_before_dispatch(self):
        adapter = RecordingAdapter()

        with self.assertRaisesRegex(SyntheticAdapterContractError, "not declared"):
            run_synthetic_target_adapter(
                bundle=self.bundle,
                expected_calibration_digest=self.bundle.digest,
                target_id="unknown-synthetic-target",
                expected_target_digest=digest({"target": "unknown"}),
                adapter=adapter,
            )

        self.assertEqual(adapter.requests, [])

    def test_mutated_synthetic_bundle_fails_closed(self):
        bundle = build_synthetic_calibration_bundle()
        target = next(target for target in bundle.targets if target.calibration_class == "exact")
        target.material.material["text"] = "changed"
        adapter = RecordingAdapter()

        with self.assertRaisesRegex(SyntheticAdapterContractError, "manifest digest mismatch"):
            run_synthetic_target_adapter(
                bundle=bundle,
                expected_calibration_digest=self.bundle.digest,
                target_id=target.target_id,
                expected_target_digest=target.material.target_digest,
                adapter=adapter,
            )

        self.assertEqual(adapter.requests, [])

    def test_adapter_exceptions_and_non_mapping_results_are_blocked(self):
        raised = self._run("exact", RecordingAdapter(error=RuntimeError("fake failure")))
        invalid = self._run("exact", RecordingAdapter(output=["not", "a", "mapping"]))

        self.assertEqual((raised.status, raised.failure_code), ("blocked", "blocked_adapter_error"))
        self.assertEqual(
            (invalid.status, invalid.failure_code),
            ("blocked", "blocked_invalid_adapter_output"),
        )

    def test_noncanonical_adapter_output_is_blocked_as_invalid(self):
        class InvalidMapping(Mapping):
            def __getitem__(self, key):
                raise KeyError(key)

            def __iter__(self):
                return iter(["bad"])

            def __len__(self):
                return 1

        result = self._run("exact", RecordingAdapter(output=InvalidMapping()))

        self.assertEqual((result.status, result.failure_code), ("blocked", "blocked_invalid_adapter_output"))


if __name__ == "__main__":
    unittest.main()
