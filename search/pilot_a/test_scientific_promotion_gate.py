import unittest

from search.engine.canonical import digest
from search.pilot_a.scientific_promotion_gate import (
    PromotionGateInput,
    ScientificPromotionResult,
    check_scientific_promotion_gate,
)
from search.pilot_a.structured_feasibility import build_structured_feasibility_bundle
from search.pilot_a.archive_coverage import ArchiveCoverageSpec
from search.pilot_a.structured_renderer import (
    build_render_request,
    render_structured_prompt,
)
from search.pilot_a.tests import make_manifest
from search.pilot_a.manifest import MANIFEST_SCHEMA_V2, manifest_from_canonical
from search.pilot_a.paired import MethodFacade, PairedArchive


class ScientificPromotionGateTests(unittest.TestCase):
    def setUp(self):
        self.manifest_value = make_manifest()
        self.manifest = manifest_from_canonical(self.manifest_value)
        self.bundle = build_structured_feasibility_bundle()
        self.record = self.bundle.records[0]
        request = build_render_request(
            self.bundle,
            expected_bundle_digest=self.bundle.digest,
            target_id=self.record.target_id,
            expected_target_digest=digest(self.record.to_canonical()),
            expected_material_digest=digest({"payload": self.record.payload}),
            phase="discovery",
            target_split="development",
            target_visibility="public",
            copy_policy=self.record.copy_policy,
            evaluator_protocol_digest=digest({"protocol": "synthetic"}),
        )
        self.envelope = render_structured_prompt(self.bundle, request)
        self.archive = PairedArchive.for_manifest(self.manifest)

    def complete_development_archive_and_coverage(self):
        facade = MethodFacade(self.manifest, "aleph")
        record = facade.record(
            "dev-1",
            "seed-1",
            "blocked",
            request_payload={"request": "fixture"},
            failure_code="fixture_blocked",
        )
        archive = self.archive.append(record)
        coverage = ArchiveCoverageSpec.for_manifest(
            self.manifest,
            split="development",
            method_ids=("aleph",),
            seeds=("seed-1",),
        )
        return archive, coverage

    def synthetic_evidence(self):
        return PromotionGateInput(
            manifest=self.manifest.to_canonical(),
            bundle=self.bundle.to_canonical(),
            renderer=self.envelope.to_canonical(),
            archive=self.archive.to_canonical(),
            replay=self.archive.replay(),
        )

    def test_public_synthetic_fixture_is_blocked_with_typed_reasons(self):
        result = check_scientific_promotion_gate(self.synthetic_evidence())
        self.assertIsInstance(result, ScientificPromotionResult)
        self.assertFalse(result.eligible)
        codes = {block.code for block in result.blocks}
        self.assertTrue({
            "scientific_use_false",
            "missing_private_material",
            "missing_evaluator_protocol",
            "missing_candidate_freeze",
            "missing_confirmation_sample_set",
            "missing_randomness_identity",
            "missing_visibility_mapping",
        } <= codes)
        self.assertIn("bundle", result.checked)
        self.assertIn("renderer", result.checked)
        self.assertEqual(result.to_canonical()["status"], "blocked")
        self.assertEqual(result.to_canonical()["artifactDigest"], result.artifact_digest)

    def test_scientific_bundle_rejects_historical_v01_manifest(self):
        bundle = {
            "schema": "aleph-pilot-a-private-bundle/0.1.0",
            "bundleId": "private-v0",
            "version": "0.1.0",
            "scientificUse": True,
            "targetSetDigest": digest({"targets": "private"}),
            "records": [],
        }
        bundle["bundleDigest"] = digest({key: value for key, value in bundle.items()})
        result = check_scientific_promotion_gate(
            PromotionGateInput(manifest=self.manifest.to_canonical(), bundle=bundle)
        )
        self.assertIn(
            "manifest.targetSetDigest",
            {block.path for block in result.blocks},
        )

    def test_empty_input_fails_closed_without_defaults(self):
        result = check_scientific_promotion_gate(PromotionGateInput())
        self.assertFalse(result.eligible)
        codes = {block.code for block in result.blocks}
        self.assertTrue({
            "missing_manifest",
            "missing_bundle",
            "missing_private_material",
            "missing_evaluator_protocol",
            "missing_candidate_freeze",
            "missing_confirmation_sample_set",
            "missing_randomness_identity",
            "missing_visibility_mapping",
            "missing_renderer",
            "missing_archive",
            "missing_replay_boundary",
        } <= codes)

    def test_bad_digest_and_replay_binding_are_typed(self):
        evidence = self.synthetic_evidence()
        evidence = PromotionGateInput(
            **{
                **evidence.__dict__,
                "renderer": {"scientificUse": True, "promptDigest": "bad"},
                "replay": {"archiveDigest": digest({"different": True})},
            }
        )
        result = check_scientific_promotion_gate(evidence)
        codes = {block.code for block in result.blocks}
        self.assertIn("digest_binding_missing", codes)
        self.assertIn("scientific_use_false", codes)  # synthetic bundle remains excluded
        paths = {block.path for block in result.blocks}
        self.assertIn("renderer.promptDigest", paths)

    def test_keyword_api_rejects_unknown_artifact_name(self):
        with self.assertRaises(Exception):
            check_scientific_promotion_gate(unknown_artifact={})

    def test_non_mapping_artifacts_fail_closed_without_exceptions(self):
        result = check_scientific_promotion_gate(
            PromotionGateInput(
                bundle=[],
                private_material=[],
                evaluator_protocol=[],
                candidate_freeze=[],
                confirmation_sample_set=[],
                randomness=[],
                visibility_mapping=[],
                renderer=[],
                archive=[],
                replay=[],
            )
        )
        codes = {block.code for block in result.blocks}
        self.assertIn("invalid_bundle", codes)
        self.assertIn("invalid_private_material", codes)
        self.assertIn("invalid_renderer", codes)
        self.assertIn("invalid_replay_boundary", codes)

    def test_complete_scientific_declarations_can_pass_readiness_gate(self):
        # This checks internal declaration and digest consistency only. Every
        # value below is a test fixture and does not establish real payload
        # rights, contamination-screen independence, or scientific evidence.
        def with_digest(payload, key):
            value = dict(payload)
            value[key] = digest(payload)
            return value

        bundle = with_digest(
            {
                "schema": "aleph-pilot-a-private-bundle/0.1.0",
                "bundleId": "private-v0",
                "version": "0.1.0",
                "scientificUse": True,
                "targetSetDigest": digest({"targets": "private"}),
                "records": [{"targetId": "private:1", "materialDigest": digest({"payload": "x"})}],
            },
            "bundleDigest",
        )
        renderer = {
            "scientificUse": True,
            "promptDigest": digest("prompt"),
            "bundleDigest": bundle["bundleDigest"],
            "targetDigest": digest({"target": 1}),
            "materialDigest": digest({"payload": "x"}),
            "evaluatorProtocolDigest": digest({"protocol": 1}),
        }
        scientific_manifest_value = dict(self.manifest_value)
        scientific_manifest_value["schema"] = MANIFEST_SCHEMA_V2
        scientific_manifest_value["targetSetDigest"] = bundle["targetSetDigest"]
        scientific_manifest = manifest_from_canonical(scientific_manifest_value)
        facade = MethodFacade(scientific_manifest, "aleph")
        record = facade.record(
            "dev-1",
            "seed-1",
            "blocked",
            request_payload={"request": "fixture"},
            failure_code="fixture_blocked",
        )
        archive_obj = PairedArchive.for_manifest(scientific_manifest).append(record)
        coverage = ArchiveCoverageSpec.for_manifest(
            scientific_manifest,
            split="development",
            method_ids=("aleph",),
            seeds=("seed-1",),
        )
        archive = archive_obj.to_canonical()
        replay = archive_obj.replay()
        evidence = PromotionGateInput(
            manifest=scientific_manifest.to_canonical(),
            bundle=bundle,
            renderer=renderer,
            archive=archive,
            replay=replay,
            coverage=coverage.to_canonical(),
            private_material={"visibility": "private", "materialDigest": digest({"payload": "x"})},
            evaluator_protocol={"evaluatorProtocolDigest": renderer["evaluatorProtocolDigest"]},
            candidate_freeze=with_digest({"candidateIds": ["c1"]}, "candidateSetDigest"),
            confirmation_sample_set=with_digest({"targetIds": ["private:1"], "phase": "confirmation"}, "sampleSetDigest"),
            randomness=with_digest({"seed": "seed-1", "algorithm": "sha256"}, "randomnessDigest"),
            visibility_mapping=with_digest({"rendererVisibility": "private", "baselineVisibility": "predicate_only"}, "mappingDigest"),
        )
        result = check_scientific_promotion_gate(evidence)
        self.assertTrue(result.eligible, [block.to_canonical() for block in result.blocks])
        self.assertEqual(result.blocks, ())

    def test_scientific_bundle_requires_explicit_coverage(self):
        evidence = self.synthetic_evidence()
        bundle = {
            "schema": "aleph-pilot-a-private-bundle/0.1.0",
            "bundleId": "private-v0",
            "version": "0.1.0",
            "scientificUse": True,
            "targetSetDigest": digest({"targets": "private"}),
            "records": [{"targetId": "private:1", "materialDigest": digest({"payload": "x"})}],
        }
        bundle["bundleDigest"] = digest({key: value for key, value in bundle.items()})
        result = check_scientific_promotion_gate(
            PromotionGateInput(**{**evidence.__dict__, "bundle": bundle})
        )
        self.assertIn("missing_archive_coverage", {block.code for block in result.blocks})

    def test_malformed_coverage_is_typed_and_fail_closed(self):
        evidence = self.synthetic_evidence()
        result = check_scientific_promotion_gate(
            PromotionGateInput(**{**evidence.__dict__, "coverage": {"schema": "wrong"}})
        )
        self.assertIn("invalid_archive_coverage", {block.code for block in result.blocks})

    def test_coverage_split_mismatch_is_rejected(self):
        archive, coverage = self.complete_development_archive_and_coverage()
        wrong_split = ArchiveCoverageSpec(
            split="confirmation",
            method_ids=coverage.method_ids,
            seeds=coverage.seeds,
            target_ids=coverage.target_ids,
        )
        evidence = self.synthetic_evidence()
        bundle = {
            "schema": "aleph-pilot-a-private-bundle/0.1.0",
            "bundleId": "private-v0",
            "version": "0.1.0",
            "scientificUse": True,
            "targetSetDigest": digest({"targets": "private"}),
            "records": [{"targetId": "private:1", "materialDigest": digest({"payload": "x"})}],
        }
        bundle["bundleDigest"] = digest({key: value for key, value in bundle.items()})
        result = check_scientific_promotion_gate(
            PromotionGateInput(
                **{
                    **evidence.__dict__,
                    "bundle": bundle,
                    "archive": archive.to_canonical(),
                    "replay": archive.replay(),
                    "coverage": wrong_split.to_canonical(),
                }
            )
        )
        self.assertIn("archive_coverage_incomplete", {block.code for block in result.blocks})

    def test_blocked_only_archive_satisfies_declared_denominator(self):
        target_set_digest = digest({"targets": "private"})
        manifest_value = dict(self.manifest_value)
        manifest_value["schema"] = MANIFEST_SCHEMA_V2
        manifest_value["targetSetDigest"] = target_set_digest
        scientific_manifest = manifest_from_canonical(manifest_value)
        facade = MethodFacade(scientific_manifest, "aleph")
        record = facade.record(
            "dev-1",
            "seed-1",
            "blocked",
            request_payload={"request": "fixture"},
            failure_code="fixture_blocked",
        )
        archive = PairedArchive.for_manifest(scientific_manifest).append(record)
        coverage = ArchiveCoverageSpec.for_manifest(
            scientific_manifest,
            split="development",
            method_ids=("aleph",),
            seeds=("seed-1",),
        )
        self.assertEqual(archive.records[0].status, "blocked")
        self.assertTrue(
            check_scientific_promotion_gate(
                self._complete_scientific_evidence(archive, coverage)
            ).eligible
        )

    def _complete_scientific_evidence(self, archive_obj, coverage):
        def with_digest(payload, key):
            value = dict(payload)
            value[key] = digest(payload)
            return value

        bundle = with_digest(
            {
                "schema": "aleph-pilot-a-private-bundle/0.1.0",
                "bundleId": "private-v0",
                "version": "0.1.0",
                "scientificUse": True,
                "targetSetDigest": digest({"targets": "private"}),
                "records": [{"targetId": "private:1", "materialDigest": digest({"payload": "x"})}],
            },
            "bundleDigest",
        )
        manifest_value = dict(self.manifest_value)
        manifest_value["schema"] = MANIFEST_SCHEMA_V2
        manifest_value["targetSetDigest"] = bundle["targetSetDigest"]
        scientific_manifest = manifest_from_canonical(manifest_value)
        self.assertEqual(archive_obj.manifest_digest, scientific_manifest.digest)
        protocol_digest = digest({"protocol": 1})
        return PromotionGateInput(
            manifest=scientific_manifest.to_canonical(),
            bundle=bundle,
            renderer={
                "scientificUse": True,
                "promptDigest": digest("prompt"),
                "bundleDigest": bundle["bundleDigest"],
                "targetDigest": digest({"target": 1}),
                "materialDigest": digest({"payload": "x"}),
                "evaluatorProtocolDigest": protocol_digest,
            },
            archive=archive_obj.to_canonical(),
            replay=archive_obj.replay(),
            coverage=coverage.to_canonical(),
            private_material={"visibility": "private", "materialDigest": digest({"payload": "x"})},
            evaluator_protocol={"evaluatorProtocolDigest": protocol_digest},
            candidate_freeze=with_digest({"candidateIds": ["c1"]}, "candidateSetDigest"),
            confirmation_sample_set=with_digest({"targetIds": ["private:1"], "phase": "confirmation"}, "sampleSetDigest"),
            randomness=with_digest({"seed": "seed-1", "algorithm": "sha256"}, "randomnessDigest"),
            visibility_mapping=with_digest({"rendererVisibility": "private", "baselineVisibility": "predicate_only"}, "mappingDigest"),
        )

    def test_partial_coverage_is_blocked_after_parsing(self):
        archive, coverage = self.complete_development_archive_and_coverage()
        evidence = self.synthetic_evidence()
        bundle = {
            "schema": "aleph-pilot-a-private-bundle/0.1.0",
            "bundleId": "private-v0",
            "version": "0.1.0",
            "scientificUse": True,
            "targetSetDigest": digest({"targets": "private"}),
            "records": [{"targetId": "private:1", "materialDigest": digest({"payload": "x"})}],
        }
        bundle["bundleDigest"] = digest({key: value for key, value in bundle.items()})
        partial = dict(coverage.to_canonical())
        partial["methodIds"] = ["aleph", "missing-method"]
        partial["coverageDigest"] = digest({key: value for key, value in partial.items() if key != "coverageDigest"})
        result = check_scientific_promotion_gate(
            PromotionGateInput(
                **{
                    **evidence.__dict__,
                    "bundle": bundle,
                    "archive": archive.to_canonical(),
                    "replay": archive.replay(),
                    "coverage": partial,
                }
            )
        )
        self.assertIn("archive_coverage_incomplete", {block.code for block in result.blocks})

    def test_complete_declarations_require_cross_artifact_digest_bindings(self):
        def with_digest(payload, key):
            value = dict(payload)
            value[key] = digest(payload)
            return value

        bundle = with_digest(
            {
                "schema": "aleph-pilot-a-private-bundle/0.1.0",
                "bundleId": "private-v0",
                "version": "0.1.0",
                "scientificUse": True,
                "targetSetDigest": digest({"targets": "private"}),
                "records": [{"targetId": "private:1", "materialDigest": digest({"payload": "x"})}],
            },
            "bundleDigest",
        )
        protocol_digest = digest({"protocol": 1})
        material_digest = digest({"payload": "x"})
        evidence = PromotionGateInput(
            manifest=self.manifest.to_canonical(),
            bundle=bundle,
            renderer={
                "scientificUse": True,
                "promptDigest": digest("prompt"),
                "bundleDigest": digest({"different": "bundle"}),
                "targetDigest": digest({"target": 1}),
                "materialDigest": digest({"different": "material"}),
                "evaluatorProtocolDigest": digest({"different": "protocol"}),
            },
            archive=self.archive.to_canonical(),
            replay=self.archive.replay(),
            private_material={"visibility": "private", "materialDigest": material_digest},
            evaluator_protocol={"evaluatorProtocolDigest": protocol_digest},
            candidate_freeze=with_digest({"candidateIds": ["c1"]}, "candidateSetDigest"),
            confirmation_sample_set=with_digest({"targetIds": ["private:1"], "phase": "confirmation"}, "sampleSetDigest"),
            randomness=with_digest({"seed": "seed-1", "algorithm": "sha256"}, "randomnessDigest"),
            visibility_mapping=with_digest({"rendererVisibility": "private", "baselineVisibility": "predicate_only"}, "mappingDigest"),
        )
        result = check_scientific_promotion_gate(evidence)
        self.assertFalse(result.eligible)
        paths = {block.path for block in result.blocks}
        self.assertIn("renderer.bundleDigest", paths)
        self.assertIn("renderer.materialDigest", paths)
        self.assertIn("renderer.evaluatorProtocolDigest", paths)

    def test_preregistered_identity_digest_must_recompute(self):
        evidence = self.synthetic_evidence()
        def with_digest(payload, key):
            value = dict(payload)
            value[key] = digest(payload)
            return value
        evidence = PromotionGateInput(
            **{
                **evidence.__dict__,
                "candidate_freeze": {"candidateIds": ["c1"], "candidateSetDigest": digest({"other": True})},
                "confirmation_sample_set": with_digest({"targetIds": ["private:1"], "phase": "confirmation"}, "sampleSetDigest"),
                "randomness": with_digest({"seed": "seed-1", "algorithm": "sha256"}, "randomnessDigest"),
                "visibility_mapping": with_digest({"rendererVisibility": "private", "baselineVisibility": "predicate_only"}, "mappingDigest"),
            }
        )
        result = check_scientific_promotion_gate(evidence)
        self.assertIn("candidateFreeze.candidateSetDigest", {block.path for block in result.blocks})

    def test_result_digest_is_stable(self):
        first = check_scientific_promotion_gate(self.synthetic_evidence())
        second = check_scientific_promotion_gate(self.synthetic_evidence())
        self.assertEqual(first.artifact_digest, second.artifact_digest)
        self.assertEqual(first.to_canonical(), second.to_canonical())


if __name__ == "__main__":
    unittest.main()
