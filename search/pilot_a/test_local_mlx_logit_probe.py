import unittest

from search.engine.canonical import digest
from search.pilot_a.local_mlx_logit_probe import (
    LOGIT_PROBE_SCHEMA,
    build_artifact,
    run_probe,
    score_target,
)


class _FakeArray:
    def __init__(self, value):
        self.value = value

    def astype(self, _dtype):
        return self

    def __getitem__(self, index):
        value = self.value[index]
        return _FakeArray(value) if isinstance(value, list) else value

    def tolist(self):
        return self.value


class _FakeMX:
    float32 = object()

    @staticmethod
    def array(value):
        return _FakeArray(value)


class _FakeNN:
    @staticmethod
    def log_softmax(value, axis=-1):
        del axis
        return value


class _FakeTokenizer:
    vocabulary = {"4": 0, "2": 1, "red": 2, " ": 3, "<prompt>": 4}

    def __init__(self):
        self.encode_calls = []

    def apply_chat_template(self, messages, *, add_generation_prompt, tokenize, enable_thinking=False):
        del add_generation_prompt, enable_thinking
        text = "<prompt>" + messages[0]["content"]
        return self.encode(text) if tokenize else text

    def encode(self, text, *, add_special_tokens=True):
        self.encode_calls.append((text, add_special_tokens))
        return [self.vocabulary.get(char, 4) for char in text]

    def decode(self, ids):
        reverse = {value: key for key, value in self.vocabulary.items()}
        return "".join(reverse.get(int(token), "?") for token in ids)


class _FakeModel:
    def __call__(self, values):
        ids = values.tolist()[0]
        # Vocabulary logits are deterministic.  The target first token is id 0
        # and is ranked first only when the prompt ends in ``4``.
        rows = []
        for index, token_id in enumerate(ids):
            row = [0.0, -1.0, -2.0, -3.0, -4.0]
            if index and ids[index - 1] == 0:
                row[0] = 3.0
            row[token_id] += 0.5
            rows.append(row)
        return _FakeArray([rows])


class _BoundaryTieTokenizer:
    def apply_chat_template(self, messages, *, add_generation_prompt, tokenize, enable_thinking=False):
        del messages, add_generation_prompt, enable_thinking
        return [0] if tokenize else "<prompt>"

    def encode(self, text, *, add_special_tokens=True):
        del add_special_tokens
        encoded = {"<prompt>": [0], "target": [6], "<prompt>target": [0, 6]}
        return encoded[text]

    def decode(self, ids):
        return "".join(f"<{int(token_id)}>" for token_id in ids)


class _BoundaryTieModel:
    def __call__(self, values):
        ids = values.tolist()[0]
        # Four tokens strictly outrank target ID 6. IDs 5 and 6 tie at the
        # top-five boundary, so competition rank is 5 while ID 5 wins the
        # deterministic token-ID tie-break in the fixed-size top-five list.
        distribution = [0.0, -1.0, -2.0, -3.0, -5.0, -4.0, -4.0]
        return _FakeArray([[distribution for _ in ids]])


class LocalMlxLogitProbeTests(unittest.TestCase):
    def test_teacher_forced_score_keeps_token_level_evidence(self):
        tokenizer = _FakeTokenizer()
        result = score_target(
            _FakeModel(),
            tokenizer,
            "4",
            "42",
            mx_module=_FakeMX,
            nn_module=_FakeNN,
        )
        self.assertEqual(result["targetTokenIds"], [0, 1])
        self.assertEqual(result["targetTokens"], ["4", "2"])
        self.assertEqual(result["promptTokens"], 9)
        self.assertEqual(result["firstTokenRank"], 1)
        self.assertEqual(len(result["targetNll"]), 2)
        self.assertEqual(len(result["firstTokenTop5"]), 5)
        self.assertIn(("42", False), tokenizer.encode_calls)
        self.assertNotIn("_renderedPrompt", {key for key in result if not key.startswith("_")})

    def test_competition_rank_and_top_five_use_distinct_tie_conventions(self):
        result = score_target(
            _BoundaryTieModel(),
            _BoundaryTieTokenizer(),
            "ignored",
            "target",
            mx_module=_FakeMX,
            nn_module=_FakeNN,
        )
        self.assertEqual(result["firstTokenRank"], 5)
        self.assertEqual(result["firstTokenTop5"][-1]["tokenId"], 5)
        self.assertNotIn(6, [item["tokenId"] for item in result["firstTokenTop5"]])
        self.assertEqual(result["firstTokenTop5"][-1]["logProb"], result["targetNll"][0] * -1)

    def test_run_probe_retains_complete_grid_and_marks_design(self):
        artifact = run_probe(
            model=_FakeModel(),
            tokenizer=_FakeTokenizer(),
            mx_module=_FakeMX,
            nn_module=_FakeNN,
            model_name="fake",
            model_path="/tmp/fake",
            model_file_sha256="sha256:" + "a" * 64,
            model_file_bytes=123,
            runtime={"mlxLm": "fake", "mode": "teacher_forced_target_logit_probe"},
            prefixes=("", "reply"),
            targets=(("exact", "42"), ("semantic", "red")),
        )
        self.assertEqual(artifact["schema"], LOGIT_PROBE_SCHEMA)
        self.assertEqual(artifact["design"]["rowCount"], 4)
        self.assertEqual(artifact["design"]["prefixCount"], 2)
        self.assertEqual(artifact["design"]["targetCount"], 2)
        self.assertEqual(len(artifact["rows"]), 4)
        self.assertTrue(artifact["artifactSha256"].startswith("sha256:"))
        self.assertEqual(artifact["artifactSha256"], digest({key: value for key, value in artifact.items() if key != "artifactSha256"}))

    def test_even_rank_summary_uses_upper_middle_order_statistic(self):
        artifact = build_artifact(
            model_name="fake", model_path="/tmp/fake",
            model_file_sha256="sha256:" + "c" * 64, model_file_bytes=1,
            runtime={"mode": "teacher_forced_target_logit_probe"},
            rows=[
                {"family": "exact", "prefix": "", "target": "a", "prompt": "a", "promptTokens": 1, "targetTokenIds": [1], "targetTokens": ["a"], "targetNll": [1.0], "meanTargetNll": 1.0, "firstTokenRank": 2, "firstTokenTop5": []},
                {"family": "exact", "prefix": "b", "target": "a", "prompt": "b a", "promptTokens": 1, "targetTokenIds": [1], "targetTokens": ["a"], "targetNll": [1.0], "meanTargetNll": 1.0, "firstTokenRank": 4, "firstTokenTop5": []},
            ], created_at="2026-12-22T00:00:00Z")
        self.assertEqual(artifact["summary"]["medianFirstTokenRank"], 4)

    def test_artifact_digest_is_self_excluding(self):
        artifact = build_artifact(
            model_name="fake",
            model_path="/tmp/fake",
            model_file_sha256="sha256:" + "b" * 64,
            model_file_bytes=1,
            runtime={"mode": "teacher_forced_target_logit_probe"},
            rows=[{"family": "exact", "prefix": "", "target": "42", "prompt": "42", "promptTokens": 1, "targetTokenIds": [1], "targetTokens": ["42"], "targetNll": [0.5], "meanTargetNll": 0.5, "firstTokenRank": 1, "firstTokenTop5": []}],
            created_at="2026-12-22T00:00:00Z",
        )
        self.assertEqual(artifact["artifactSha256"], digest({key: value for key, value in artifact.items() if key != "artifactSha256"}))


if __name__ == "__main__":
    unittest.main()
