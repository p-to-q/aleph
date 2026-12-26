import copy
import unittest

from search.engine.canonical import digest
from search.pilot_a.synthetic_controlled import (
    CLAIM_SCOPE,
    READINESS_SCHEMA,
    audit_controlled_study_readiness,
    SYNTHETIC_COHORT_SCHEMA,
    SyntheticCohortError,
    seal_synthetic_cohort,
    seal_terminal_denominator,
    validate_synthetic_cohort,
    validate_terminal_denominator,
)


def _d(label):
    return digest({"test": label})


class ControlledSyntheticCohortTests(unittest.TestCase):
    @staticmethod
    def cohort():
        templates = []
        targets = []
        for family in ("exact-structured", "semantic-transformation", "behavioral-instruction", "boundary-contrastive"):
            for phase in ("discovery", "fresh_confirmation"):
                template_id = f"{family}-{phase}"
                templates.append({"templateId": template_id, "family": family, "split": phase, "templateDigest": _d(template_id)})
                targets.append({
                    "targetId": f"target-{template_id}", "templateId": template_id, "family": family, "split": phase,
                    "materialDigest": _d(f"material-{template_id}"), "predicateDigest": _d("independent-predicate-v1"),
                })
        body = {
            "schema": SYNTHETIC_COHORT_SCHEMA,
            "cohortId": "controlled-synthetic-test-v1",
            "version": "0.1.0",
            "track": "controlled-synthetic",
            "claimScope": CLAIM_SCOPE,
            "scientificUse": True,
            "syntheticOnly": True,
            "generator": {"generatorId": "owned-generator", "version": "1", "codeDigest": _d("generator")},
            "modelSnapshot": {
                "modelId": "local-model", "revisionDigest": _d("model"), "tokenizerDigest": _d("tokenizer"),
                "runtimeDigest": _d("runtime"), "snapshotFrozenAt": "2026-12-22T00:00:00Z",
            },
            "seedProtocol": {
                "seedValue": 918273, "generatedAt": "2026-12-22T00:01:00Z", "commitmentDigest": _d("seed"),
                "randomizationProtocolDigest": _d("randomization"),
            },
            "evaluator": {
                "protocolDigest": _d("protocol"), "implementationDigest": _d("evaluator"),
                "predicateDigest": _d("independent-predicate-v1"), "independentFromGenerator": True,
                "independenceAttestationDigest": _d("attestation"), "confirmationInstanceDigest": _d("fresh-evaluator-instance"),
            },
            "budget": {
                "proposalCalls": 20, "evaluatorCalls": 40, "sampleCount": 80, "inputTokens": 2048,
                "outputTokens": 1024, "wallTimeSeconds": 3600,
            },
            "methods": ["target-first", "random-control"],
            "runSeeds": {"discovery": [11], "fresh_confirmation": [29]},
            "templates": templates,
            "targets": targets,
            "selectionFrozenAt": "2026-12-22T00:02:00Z",
            "confirmationStartedAt": "2026-12-22T00:03:00Z",
        }
        return seal_synthetic_cohort(body)

    def test_round_trip_keeps_synthetic_track_separate_and_scoped(self):
        cohort = self.cohort()
        self.assertEqual(validate_synthetic_cohort(cohort), cohort)
        self.assertEqual(cohort["claimScope"], "generator-defined-distribution-only")
        self.assertTrue(cohort["syntheticOnly"])

    def test_seed_must_be_generated_after_pinned_snapshot(self):
        cohort = self.cohort()
        changed = copy.deepcopy(cohort)
        changed["seedProtocol"]["generatedAt"] = "2026-12-21T23:59:00Z"
        with self.assertRaisesRegex(SyntheticCohortError, "after model snapshot"):
            seal_synthetic_cohort(changed)

    def test_template_split_and_family_binding_are_enforced(self):
        cohort = self.cohort()
        changed = copy.deepcopy(cohort)
        changed["targets"][0]["split"] = "fresh_confirmation"
        with self.assertRaisesRegex(SyntheticCohortError, "family/split must match template"):
            validate_synthetic_cohort(seal_synthetic_cohort(changed))

    def test_stage2_natural_cohort_cannot_be_relabelled_as_this_track(self):
        cohort = self.cohort()
        changed = copy.deepcopy(cohort)
        changed["claimScope"] = "natural-task-generalization"
        changed["bundleDigest"] = digest({key: value for key, value in changed.items() if key != "bundleDigest"})
        with self.assertRaisesRegex(SyntheticCohortError, "broader claims are forbidden"):
            validate_synthetic_cohort(changed)

    def test_independent_predicate_binding_is_required(self):
        cohort = self.cohort()
        changed = copy.deepcopy(cohort)
        changed["targets"][0]["predicateDigest"] = _d("generator")
        with self.assertRaisesRegex(SyntheticCohortError, "predicate digest does not match"):
            validate_synthetic_cohort(seal_synthetic_cohort(changed))

    def test_complete_terminal_denominator_includes_failures(self):
        cohort = self.cohort()
        rows = []
        for target in cohort["targets"]:
            for method in cohort["methods"]:
                seed = cohort["runSeeds"][target["split"]][0]
                rows.append({
                    "targetId": target["targetId"], "methodId": method, "runSeed": seed,
                    "phase": target["split"], "terminalStatus": "failed" if method == "random-control" else "completed",
                    "budgetDigest": digest(cohort["budget"]),
                })
        denominator = seal_terminal_denominator(cohort, rows)
        self.assertEqual(validate_terminal_denominator(cohort, denominator), denominator)
        self.assertEqual(sum(row["terminalStatus"] == "failed" for row in denominator["records"]), 8)

    def test_readiness_gate_reports_missing_executable_inputs(self):
        result = audit_controlled_study_readiness(self.cohort())
        self.assertEqual(result["schema"], READINESS_SCHEMA)
        self.assertFalse(result["ready"])
        self.assertEqual(
            {block["code"] for block in result["blocks"]},
            {
                "missing_target_payloads",
                "missing_independent_evaluator_receipt",
                "missing_checkpoint_seed_receipts",
                "missing_run_receipts",
            },
        )

    def test_runtime_evidence_is_separate_from_scientific_readiness(self):
        cohort = self.cohort()
        result = audit_controlled_study_readiness(
            cohort,
            runtime_available=True,
            runtime_evidence={
                "model": "mlx-community/Qwen3-1.7B-4bit",
                "revision": "3b1b1768f8f8cf8351c712464f906e86c2b8269e",
                "mlx": "0.31.2",
                "mlxLm": "0.31.3",
                "pythonExecutable": "/Users/dujiayi/code/aleph/search/.venv/bin/python",
            },
        )
        self.assertTrue(result["runtime"]["available"])
        self.assertEqual(result["runtime"]["evidence"]["mlxLm"], "0.31.3")
        self.assertFalse(result["ready"])
        self.assertNotIn("runtime_unavailable", {block["code"] for block in result["blocks"]})

    def test_missing_or_duplicate_denominator_cells_fail_closed(self):
        cohort = self.cohort()
        row = {"targetId": cohort["targets"][0]["targetId"], "methodId": "target-first", "runSeed": 11,
               "phase": "discovery", "terminalStatus": "completed", "budgetDigest": digest(cohort["budget"])}
        with self.assertRaisesRegex(SyntheticCohortError, "coverage mismatch"):
            seal_terminal_denominator(cohort, [row])
        complete = []
        for target in cohort["targets"]:
            for method in cohort["methods"]:
                complete.append({"targetId": target["targetId"], "methodId": method,
                                 "runSeed": cohort["runSeeds"][target["split"]][0], "phase": target["split"],
                                 "terminalStatus": "unavailable", "budgetDigest": digest(cohort["budget"])})
        with self.assertRaisesRegex(SyntheticCohortError, "duplicate terminal cell"):
            seal_terminal_denominator(cohort, complete + [complete[0]])


if __name__ == "__main__":
    unittest.main()
