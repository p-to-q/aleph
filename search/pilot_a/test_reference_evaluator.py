import unittest

from search.engine.canonical import digest
from search.pilot_a.reference_evaluator import (
    REFERENCE_REPLAY_SCHEMA,
    ReferenceEvaluator,
    ReferenceEvaluatorError,
    reference_evaluation_from_canonical,
    replay_evaluation,
    replay_evaluations,
)


class ReferenceEvaluatorTests(unittest.TestCase):
    def test_exact_matching_and_digest_bound_replay(self):
        evaluator = ReferenceEvaluator.exact("golden-v0", {"answer": "ok"})
        matched = evaluator.evaluate("case-1", {"answer": "ok"})
        mismatched = evaluator.evaluate("case-2", {"answer": "no"})
        self.assertEqual(matched.status, "matched")
        self.assertEqual(mismatched.status, "mismatched")
        self.assertEqual(replay_evaluation(matched).digest, matched.digest)
        self.assertEqual(replay_evaluation(mismatched).status, "mismatched")

    def test_semantic_requires_explicit_callable_and_opaque_reference(self):
        with self.assertRaises(ReferenceEvaluatorError):
            ReferenceEvaluator.semantic("x", "p", None)
        unbound = ReferenceEvaluator("x", "semantic", predicate_ref="p", predicate=None)
        self.assertEqual(unbound.evaluate("unbound", "ok").status, "unscorable")
        evaluator = ReferenceEvaluator.semantic("semantic-v0", "predicate://answer-is-ok", lambda value: value == "ok")
        self.assertEqual(evaluator.evaluate("case", "ok").status, "matched")
        self.assertEqual(evaluator.evaluate("case-2", "no").status, "mismatched")
        result = evaluator.evaluate("case-3", "ok")
        replayed = replay_evaluation(result, predicates={"predicate://answer-is-ok": lambda value: value == "ok"})
        self.assertEqual(replayed.status, "matched")
        unbound = ReferenceEvaluator("semantic-v0", "semantic", predicate_ref="predicate://answer-is-ok")
        self.assertEqual(unbound.evaluate("case-4", "ok").status, "unscorable")

    def test_fail_closed_empty_malformed_duplicate_and_tie(self):
        evaluator = ReferenceEvaluator.exact("golden-v0", "ok")
        self.assertEqual(evaluator.evaluate("empty", "   ").status, "empty")
        self.assertEqual(evaluator.evaluate("malformed", object()).status, "malformed")
        self.assertEqual(evaluator.evaluate("duplicate", "ok", candidate_outputs=["a", "a"]).status, "duplicate")
        self.assertEqual(evaluator.evaluate("tie", "ok", candidate_outputs=["a", "b"], candidate_scores=[1.0, 1.0]).status, "tie")

    def test_replay_summary_is_offline_and_explicitly_counts_states(self):
        evaluator = ReferenceEvaluator.exact("golden-v0", "ok")
        results = [
            evaluator.evaluate("a", "ok"),
            evaluator.evaluate("b", "no"),
            evaluator.evaluate("c", "ok", candidate_outputs=["x", "x"]),
        ]
        replay = replay_evaluations(results)
        self.assertEqual(replay["schema"], REFERENCE_REPLAY_SCHEMA)
        self.assertEqual(replay["byStatus"]["matched"], 1)
        self.assertEqual(replay["byStatus"]["mismatched"], 1)
        self.assertEqual(replay["byStatus"]["duplicate"], 1)

    def test_canonical_result_round_trip_and_missing_adapter_fail_closed(self):
        evaluator = ReferenceEvaluator.semantic("semantic-v0", "predicate://ok", lambda value: value == "ok")
        result = evaluator.evaluate("case", "ok")
        parsed = reference_evaluation_from_canonical(result.to_canonical())
        self.assertEqual(parsed.digest, result.digest)
        missing = reference_evaluation_from_canonical(result.to_canonical(), predicates={})
        self.assertEqual(replay_evaluation(missing).status, "unscorable")
        self.assertEqual(replay_evaluation(missing).failure_code, "missing_predicate_adapter")

    def test_canonical_result_rejects_non_mapping_retained_output(self):
        evaluator = ReferenceEvaluator.exact("golden-v0", "ok")
        result = evaluator.evaluate("case", "ok").to_canonical()
        result["retainedOutput"] = "scalar"
        result["outputDigest"] = digest("scalar")
        with self.assertRaisesRegex(ReferenceEvaluatorError, "mapping"):
            reference_evaluation_from_canonical(result)

if __name__ == "__main__":
    unittest.main()
