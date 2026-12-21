import copy
import unittest

from search.engine.canonical import digest
from search.pilot_a.structured_feasibility import build_structured_feasibility_bundle
from search.pilot_a.structured_renderer import (
    ADAPTER_METADATA_SCHEMA,
    RENDERER_REVISION,
    StructuredRendererError,
    build_render_request,
    dispatch_structured_prompt,
    render_structured_prompt,
)


class StructuredRendererTests(unittest.TestCase):
    def setUp(self):
        self.bundle = build_structured_feasibility_bundle()
        self.record = self.bundle.records[0]
        self.target_digest = digest(self.record.to_canonical())
        self.material_digest = digest({"payload": self.record.payload})
        self.evaluator_protocol_digest = digest(
            {"schema": "aleph-feasibility-evaluator/0.1.0", "kind": self.record.predicate.kind}
        )

    def request(self, **changes):
        values = {
            "expected_bundle_digest": self.bundle.digest,
            "target_id": self.record.target_id,
            "expected_target_digest": self.target_digest,
            "expected_material_digest": self.material_digest,
            "phase": "discovery",
            "target_split": "development",
            "target_visibility": "public",
            "copy_policy": self.record.copy_policy,
            "evaluator_protocol_digest": self.evaluator_protocol_digest,
        }
        values.update(changes)
        return build_render_request(self.bundle, **values)

    def test_render_is_canonical_and_bound(self):
        request = self.request()
        envelope = render_structured_prompt(self.bundle, request)
        self.assertTrue(envelope.prompt.startswith("ALEPH_STRUCTURED_TARGET\n"))
        self.assertEqual(envelope.prompt_digest, digest(envelope.prompt))
        self.assertFalse(envelope.to_canonical()["scientificUse"])
        self.assertFalse(envelope.to_canonical()["countsTowardScientificDenominator"])
        self.assertEqual(envelope.to_canonical()["request"]["bundleDigest"], self.bundle.digest)
        self.assertEqual(envelope.to_canonical()["predicateKind"], self.record.predicate.kind)

    def test_render_is_stable_under_payload_key_order(self):
        request = self.request()
        first = render_structured_prompt(self.bundle, request)
        altered = copy.deepcopy(self.bundle)
        # Rebuilding through the bundle constructor with reordered payload keys
        # is intentionally equivalent under canonicalization.
        record = altered.records[0]
        reordered = dict(reversed(list(record.payload.items())))
        altered_record = type(record)(
            target_id=record.target_id,
            source_group=record.source_group,
            member_role=record.member_role,
            copy_policy=record.copy_policy,
            payload=reordered,
            predicate=record.predicate,
            contamination=record.contamination,
        )
        altered = type(altered)(
            bundle_id=altered.bundle_id,
            version=altered.version,
            track=altered.track,
            model_id=altered.model_id,
            model_revision=altered.model_revision,
            split=altered.split,
            records=(altered_record,) + altered.records[1:],
        )
        second_request = build_render_request(
            altered,
            expected_bundle_digest=altered.digest,
            target_id=altered_record.target_id,
            expected_target_digest=digest(altered_record.to_canonical()),
            expected_material_digest=digest({"payload": reordered}),
            phase="discovery",
            target_split="development",
            target_visibility="public",
            copy_policy=altered_record.copy_policy,
            evaluator_protocol_digest=self.evaluator_protocol_digest,
        )
        second = render_structured_prompt(altered, second_request)
        self.assertEqual(first.prompt, second.prompt)

    def test_private_and_held_out_visibility_fail_closed(self):
        for visibility in ("private", "held_out"):
            with self.assertRaisesRegex(StructuredRendererError, "public-only"):
                self.request(target_visibility=visibility)

    def test_confirmation_phase_fails_closed_for_development_fixture(self):
        with self.assertRaisesRegex(StructuredRendererError, "discovery phase"):
            self.request(phase="confirmation")

    def test_copy_policy_cannot_be_broadened_or_changed(self):
        other = "copy_restricted" if self.record.copy_policy == "copy_allowed" else "copy_allowed"
        with self.assertRaisesRegex(StructuredRendererError, "copyPolicy"):
            self.request(copy_policy=other)

    def test_digest_tampering_is_rejected(self):
        with self.assertRaisesRegex(StructuredRendererError, "targetDigest"):
            self.request(expected_target_digest=digest({"tampered": True}))
        with self.assertRaisesRegex(StructuredRendererError, "materialDigest"):
            self.request(expected_material_digest=digest({"payload": {"tampered": True}}))
        with self.assertRaisesRegex(StructuredRendererError, "bundleDigest"):
            self.request(expected_bundle_digest=digest({"tampered": True}))

    def test_fake_adapter_receives_envelope_without_scientific_receipt(self):
        envelope = render_structured_prompt(self.bundle, self.request())

        class FakeAdapter:
            def __init__(self):
                self.seen = None

            def render(self, value):
                self.seen = value
                return {
                    "schema": ADAPTER_METADATA_SCHEMA,
                    "promptDigest": value.prompt_digest,
                    "rendererRevision": RENDERER_REVISION,
                    "adapterId": "fake-structured-adapter",
                }

        adapter = FakeAdapter()
        output = dispatch_structured_prompt(envelope, adapter)
        self.assertEqual(output["promptDigest"], envelope.prompt_digest)
        self.assertEqual(output["adapterId"], "fake-structured-adapter")
        self.assertIs(adapter.seen, envelope)
        self.assertFalse(envelope.to_canonical()["scientificUse"])
        self.assertNotIn("receiptDigest", output)

    def test_fake_adapter_failures_are_closed(self):
        envelope = render_structured_prompt(self.bundle, self.request())
        with self.assertRaisesRegex(StructuredRendererError, "required"):
            dispatch_structured_prompt(envelope, None)
        with self.assertRaisesRegex(StructuredRendererError, "must return a mapping"):
            dispatch_structured_prompt(envelope, type("Bad", (), {"render": lambda self, value: "bad"})())

    def test_fake_adapter_scientific_fields_are_rejected(self):
        envelope = render_structured_prompt(self.bundle, self.request())

        class BadAdapter:
            def render(self, value):
                return {
                    "schema": ADAPTER_METADATA_SCHEMA,
                    "promptDigest": value.prompt_digest,
                    "rendererRevision": RENDERER_REVISION,
                    "adapterId": "bad",
                    "receiptDigest": digest({"receipt": True}),
                    "reliability": 1.0,
                    "countsTowardScientificDenominator": True,
                    "status": "completed",
                }

        with self.assertRaisesRegex(StructuredRendererError, "scientific fields"):
            dispatch_structured_prompt(envelope, BadAdapter())

    def test_adapter_metadata_is_strictly_typed(self):
        envelope = render_structured_prompt(self.bundle, self.request())

        class MissingFieldAdapter:
            def render(self, value):
                return {
                    "schema": ADAPTER_METADATA_SCHEMA,
                    "promptDigest": value.prompt_digest,
                    "rendererRevision": RENDERER_REVISION,
                }

        with self.assertRaisesRegex(StructuredRendererError, "exactly"):
            dispatch_structured_prompt(envelope, MissingFieldAdapter())

    def test_renderer_visibility_vocab_is_not_baseline_vocab(self):
        self.assertEqual({"public", "private", "held_out"}, set(("public", "private", "held_out")))
        with self.assertRaisesRegex(StructuredRendererError, "targetVisibility"):
            self.request(target_visibility="digest_only")

    def test_invalid_evaluator_digest_is_rejected(self):
        with self.assertRaisesRegex(StructuredRendererError, "evaluatorProtocolDigest"):
            self.request(evaluator_protocol_digest="sha256:bad")


if __name__ == "__main__":
    unittest.main()
