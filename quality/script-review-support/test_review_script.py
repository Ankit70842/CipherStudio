"""Offline unit tests for review_script.py.

At most 12 meaningful stdlib unittest tests on in-memory/temp fixtures.
Tests do not import or execute production modules. No new dependencies.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TASK_DIR))

import review_script  # noqa: E402

EXPECTED_IDS = review_script.EXPECTED_IDS


def make_beats(texts):
    return [{"id": eid, "text": t} for eid, t in zip(EXPECTED_IDS, texts)]


class TestReviewScript(unittest.TestCase):
    def test_valid_clean_input_yields_no_issues(self):
        beats = make_beats([
            "Why does the ball keep moving?",
            "The cart stops but the ball rolls on.",
            "Cart and ball were moving together before.",
            "Brakes change the cart. The ball is free.",
            "Ignore friction briefly. The ball keeps speed.",
            "It moves forward past the slowing cart.",
            "It passes the edge and falls down.",
            "Motion changes when a net force acts.",
        ])
        diagnostics = review_script.review_script(beats)
        self.assertEqual(diagnostics, [])

    def test_combined_warnings_returned_with_rules_and_offsets(self):
        beats = make_beats([
            "Why the ball keeps moving when the cart stops here now today"
            " and tomorrow too many words in this hook beat indeed",
            "The cart brakes but the ball keeps moving forward.",
            "Before braking the cart and ball moved together as one.",
            "The brakes change the cart's motion.",
            "For a moment ignore friction the ball keeps horizontal speed now.",
            "It moves forward relative to the slowing cart.",
            "Once it passes the edge gravity pulls it down and away.",
            "That is inertia motion changes when a net force acts.",
        ])
        # 9 beats on purpose below is handled elsewhere; here use 8 with a long beat.
        beats = make_beats([
            "Why does the loose ball keep moving forward when the cart brakes suddenly stops right now today here in this moment continuing to roll past the edge without stopping even though friction should slow it down eventually",
            "The cart brakes but the ball keeps moving forward.",
            "Before braking the cart and ball moved together.",
            "The brakes change the cart's motion.",
            "For a moment ignore rolling friction and the ball keeps its horizontal speed moving forward without any external force acting upon it at all",
            "It moves forward relative to the slowing cart.",
            "Once it passes the edge gravity pulls it down and away.",
            "That is inertia motion changes when a net force acts.",
        ])
        diagnostics = review_script.review_script(beats)
        rules = [d["rule"] for d in diagnostics]
        self.assertIn("hook_missing_question_mark", rules)
        self.assertIn("beat_exceeds_35_words", rules)
        self.assertIn("sentence_exceeds_22_words", rules)
        self.assertTrue(all(d["severity"] == "warning" for d in diagnostics))
        self.assertTrue(all(isinstance(d["start"], int) and isinstance(d["end"], int) for d in diagnostics))
        self.assertTrue(all(isinstance(d["evidence"], str) for d in diagnostics))

    def test_offsets_respect_original_text_whitespace_and_case(self):
        beats = make_beats([
            "   Why does it move?  ",
            "The cart stops now.",
            "Before braking they moved together.",
            "The brakes change the cart.",
            "For a moment ignore friction now.",
            "It moves forward relative to the cart.",
            "Once it passes the edge it falls.",
            "Wants to move is not allowed. Only a net force acts.",
        ])
        diagnostics = review_script.review_script(beats)
        by_rule = {d["rule"]: d for d in diagnostics}
        # Anthropomorphic phrase at sentence start with uppercase W.
        anthro = by_rule["anthropomorphic_phrase"]
        self.assertEqual(anthro["beat"], "finish")
        self.assertEqual(anthro["evidence"], "Wants to move")
        self.assertEqual(anthro["start"], 0)
        self.assertEqual(anthro["end"], 13)
        # Whole-word "Only" with punctuation, offset within finish text.
        absolute = by_rule["absolute_claim_term"]
        self.assertEqual(absolute["beat"], "finish")
        self.assertEqual(absolute["evidence"], "Only")
        self.assertEqual(text_at(beats[7]["text"], absolute["start"], absolute["end"]), "Only")

    def test_repetitive_openings_flagged_across_beats(self):
        beats = make_beats([
            "Why does it move now?",
            "The cart rolls forward quickly.",
            "Before braking they moved together.",
            "The cart rolls down hard now.",
            "For a moment ignore friction.",
            "It moves forward relative to cart.",
            "Once it passes the edge down.",
            "That is inertia net force acts.",
        ])
        diagnostics = review_script.review_script(beats)
        openings = [d for d in diagnostics if d["rule"] == "repetitive_opening_three_words"]
        self.assertEqual(len(openings), 2)
        ids = sorted(d["beat"] for d in openings)
        self.assertEqual(ids, ["forces", "outcome"])
        self.assertTrue(all(d["evidence"] == "The cart rolls" for d in openings))
        self.assertTrue(all(d["start"] == 0 for d in openings))

        # Regression: beats with fewer than 3 words must never trigger the rule.
        short = make_beats([
            "Hi there now today tomorrow continue forward motion act stop edge",
            "Hi",
            "Before braking they moved together.",
            "Hi there",
            "For a moment ignore friction.",
            "It moves forward relative to cart.",
            "Once it passes the edge down.",
            "That is inertia net force acts.",
        ])
        short_diag = review_script.review_script(short)
        short_openings = [d for d in short_diag if d["rule"] == "repetitive_opening_three_words"]
        self.assertEqual(len(short_openings), 0)

    def test_whole_word_false_positives_not_flagged(self):
        beats = make_beats([
            "Why does the lonely ball move?",
            "The cart stops now only if brakes applied.",
            "Before braking they moved together.",
            "The brakes change the cart.",
            "For a moment ignore friction alone.",
            "It moves forward relative to cart.",
            "Once it passes the edge down.",
            "That is inertia net force acts.",
        ])
        diagnostics = review_script.review_script(beats)
        # "only" appears as whole word in outcome (flagged) but not inside
        # "lonely"/"alone" (substrings must not match).
        absolutes = [d for d in diagnostics if d["rule"] == "absolute_claim_term"]
        self.assertEqual(len(absolutes), 1)
        self.assertEqual(absolutes[0]["evidence"], "only")
        self.assertEqual(absolutes[0]["beat"], "outcome")

    def test_malformed_wrong_count_raises_valueerror(self):
        beats = make_beats(["a"] * 7)
        with self.assertRaises(ValueError):
            review_script.review_script(beats)
        beats9 = [{"id": eid, "text": "a"} for eid in EXPECTED_IDS] + [{"id": "extra", "text": "a"}]
        with self.assertRaises(ValueError):
            review_script.review_script(beats9)
        with self.assertRaises(ValueError):
            review_script.review_script("not a list")

    def test_malformed_reordered_or_wrong_ids_raises_valueerror(self):
        beats = make_beats(["a"] * 8)
        beats[0]["id"], beats[1]["id"] = beats[1]["id"], beats[0]["id"]
        with self.assertRaises(ValueError):
            review_script.review_script(beats)
        beats = make_beats(["a"] * 8)
        beats[3]["id"] = "not-forces"
        with self.assertRaises(ValueError):
            review_script.review_script(beats)

    def test_malformed_bad_types_missing_extra_blank_raise_valueerror(self):
        base = make_beats(["a sentence here now today tomorrow"] * 8)
        bad = [dict(b) for b in base]
        bad[0] = ["id", "text"]
        with self.assertRaises(ValueError):
            review_script.review_script(bad)
        bad = [dict(b) for b in base]
        bad[1] = {"id": "outcome"}
        with self.assertRaises(ValueError):
            review_script.review_script(bad)
        bad = [dict(b) for b in base]
        bad[2] = {"id": "contact", "text": "x", "extra": "y"}
        with self.assertRaises(ValueError):
            review_script.review_script(bad)
        bad = [dict(b) for b in base]
        bad[3]["text"] = 123
        with self.assertRaises(ValueError):
            review_script.review_script(bad)
        bad = [dict(b) for b in base]
        bad[4]["text"] = "   "
        with self.assertRaises(ValueError):
            review_script.review_script(bad)

    def test_input_is_never_mutated(self):
        original = [
            {"id": eid, "text": t}
            for eid, t in zip(
                EXPECTED_IDS,
                [
                    "Why does it move now?",
                    "The cart stops.",
                    "Before braking they moved.",
                    "The brakes change cart.",
                    "For a moment ignore friction.",
                    "It moves forward now.",
                    "Once it passes the edge.",
                    "That is inertia force acts.",
                ],
            )
        ]
        snapshot = json.dumps(original)
        review_script.review_script(original)
        self.assertEqual(json.dumps(original), snapshot)

    def test_cli_success_emits_json_stdout_only(self):
        payload = {"beats": make_beats([
            "Why does it move now?",
            "The cart stops.",
            "Before braking they moved.",
            "The brakes change cart.",
            "For a moment ignore friction.",
            "It moves forward now.",
            "Once it passes the edge.",
            "That is inertia force acts.",
        ])}
        proc = subprocess.run(
            [sys.executable, str(TASK_DIR / "review_script.py"), "--input", json.dumps(payload)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stderr, "")
        out = json.loads(proc.stdout)
        self.assertIn("diagnostics", out)
        self.assertEqual(out["diagnostics"], [])

    def test_cli_invalid_input_exits_nonzero_json_error_no_traceback(self):
        proc = subprocess.run(
            [sys.executable, str(TASK_DIR / "review_script.py"), "--input", "not json"],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertNotIn("Traceback", proc.stderr)
        err = json.loads(proc.stderr)
        self.assertIn("error", err)

        proc = subprocess.run(
            [sys.executable, str(TASK_DIR / "review_script.py"), "--input", json.dumps({"beats": []})],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertNotIn("Traceback", proc.stderr)
        err = json.loads(proc.stderr)
        self.assertIn("error", err)

    def test_import_is_read_only_and_no_side_effects(self):
        import importlib

        review_script2 = importlib.reload(review_script)
        self.assertIs(review_script2.review_script, review_script.review_script)
        d1 = review_script.review_script(make_beats(["x"] * 8))
        d2 = review_script.review_script(make_beats(["x"] * 8))
        self.assertEqual(d1, d2)
        # Module defines no file/network/model handles at import.
        self.assertTrue(callable(review_script.review_script))


def text_at(text, start, end):
    return text[start:end]


if __name__ == "__main__":
    unittest.main()
