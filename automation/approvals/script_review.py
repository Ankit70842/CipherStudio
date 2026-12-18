"""Offline script-review helper (stdlib only).

Pure function ``review_script(beats) -> list`` returning JSON-serializable
warning diagnostics for a candidate eight-beat narration script. Pure: never
mutates the input, performs no filesystem/model/network access, and imports no
third-party modules. Warnings are flags for human review only - they establish
neither factual truth, audible narration quality, nor production readiness.

Accepted beat IDs, in order: hook, outcome, contact, forces, mass, release,
coast, finish. Each beat is an object with exactly ``id`` and ``text``.

Rules (all severity "warning"):
1. hook_missing_question_mark - hook beat contains no "?"
2. beat_exceeds_35_words - a beat has more than 35 whitespace-separated words
3. sentence_exceeds_22_words - a conservatively split sentence has more than
   22 words (splitting on . ! ? followed by whitespace or end; abbreviations,
   ellipses and decimal numbers may split incorrectly)
4. repetitive_opening_three_words - the same first 3 words (case-insensitive)
   recur across two or more beats
5. anthropomorphic_phrase - literal "wants to move" or "wants to maintain"
   (case-insensitive substring)
6. absolute_claim_term - whole-word always/never/only (case-insensitive),
   flagged for human review, not proof of a factual error

Character offsets refer to the original unchanged beat text.
"""

EXPECTED_IDS = (
    "hook",
    "outcome",
    "contact",
    "forces",
    "mass",
    "release",
    "coast",
    "finish",
)

ANTHROPOMORPHIC_PHRASES = ("wants to move", "wants to maintain")
ABSOLUTE_TERMS = ("always", "never", "only")
MAX_BEAT_WORDS = 35
MAX_SENTENCE_WORDS = 22
OPENING_WORDS = 3

import json
import re
import sys

_ABSOLUTE_RE = re.compile(r"\b(always|never|only)\b", re.IGNORECASE)
_ANTHRO_RE = re.compile(
    "|".join(re.escape(p) for p in ANTHROPOMORPHIC_PHRASES), re.IGNORECASE
)


def _word_spans(text):
    """Yield (start, end, word) for each whitespace-separated word in text."""
    i = 0
    n = len(text)
    while i < n:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        start = i
        while i < n and not text[i].isspace():
            i += 1
        yield start, i, text[start:i]


def _sentence_spans(text):
    """Conservative sentence spans: split on . ! ? followed by whitespace or end.

    Limitations: abbreviations (e.g. "e.g."), ellipses ("...") and decimal
    numbers may split incorrectly. Documented; not treated as errors.
    """
    spans = []
    start = 0
    i = 0
    n = len(text)
    while i < n:
        if text[i] in ".!?":
            if i + 1 >= n or text[i + 1].isspace():
                spans.append((start, i + 1))
                i += 1
                while i < n and text[i].isspace():
                    i += 1
                start = i
                continue
        i += 1
    if start < n:
        spans.append((start, n))
    return spans


def _first_opening_span(text):
    """Return (start, end, lowercased_key) of the first 3 words, or None."""
    words = list(_word_spans(text))
    if not words:
        return None
    take = words[:OPENING_WORDS]
    if len(take) < OPENING_WORDS:
        return None
    return take[0][0], take[-1][1], " ".join(w[2].lower() for w in take)


def _issue(beat_id, rule, start, end, evidence):
    return {
        "beat": beat_id,
        "rule": rule,
        "severity": "warning",
        "start": int(start),
        "end": int(end),
        "evidence": evidence,
    }


_RULE_PRIORITY = {
    "hook_missing_question_mark": 0,
    "beat_exceeds_35_words": 1,
    "sentence_exceeds_22_words": 2,
    "repetitive_opening_three_words": 3,
    "anthropomorphic_phrase": 4,
    "absolute_claim_term": 5,
}


def review_script(beats):
    """Review eight narration beats and return warning diagnostics.

    Raises ValueError on malformed input: not a list of 8, wrong/missing ids,
    wrong order, non-dict beat, missing/extra keys, non-string or blank text.
    Input is never mutated.
    """
    if not isinstance(beats, list) or len(beats) != len(EXPECTED_IDS):
        raise ValueError(
            "review_script expects a list of %d beats, got %s"
            % (len(EXPECTED_IDS), type(beats).__name__)
        )

    issues = []
    opening_occurrences = {}  # lowercased key -> [(beat_id, start, end, evidence)]

    for index, expected_id in enumerate(EXPECTED_IDS):
        beat = beats[index]
        if not isinstance(beat, dict):
            raise ValueError(
                "beat at index %d is not an object: %r" % (index, beat)
            )
        if set(beat.keys()) != {"id", "text"}:
            raise ValueError(
                "beat at index %d must have exactly 'id' and 'text' keys: %r"
                % (index, beat)
            )
        if beat["id"] != expected_id:
            raise ValueError(
                "beat at index %d has id %r, expected %r (beats must be in order)"
                % (index, beat["id"], expected_id)
            )
        text = beat["text"]
        if not isinstance(text, str):
            raise ValueError("beat %s text is not a string: %r" % (expected_id, text))
        if not text.strip():
            raise ValueError("beat %s text is blank" % expected_id)

        beat_id = beat["id"]

        # Rule 1: hook must contain a question mark.
        if beat_id == "hook" and "?" not in text:
            issues.append(_issue(beat_id, "hook_missing_question_mark", 0, len(text), text))

        # Rule 2: beat word cap.
        if len(list(_word_spans(text))) > MAX_BEAT_WORDS:
            issues.append(_issue(beat_id, "beat_exceeds_35_words", 0, len(text), text))

        # Rule 3: per-sentence word cap.
        for s_start, s_end in _sentence_spans(text):
            sentence = text[s_start:s_end]
            if len(list(_word_spans(sentence))) > MAX_SENTENCE_WORDS:
                issues.append(
                    _issue(
                        beat_id, "sentence_exceeds_22_words", s_start, s_end, sentence
                    )
                )

        # Rule 4: collect first-three-words opening (flagged after the loop).
        opening = _first_opening_span(text)
        if opening is not None:
            o_start, o_end, key = opening
            opening_occurrences.setdefault(key, []).append(
                (beat_id, o_start, o_end, text[o_start:o_end])
            )

        # Rule 5: anthropomorphic phrases.
        for match in _ANTHRO_RE.finditer(text):
            issues.append(
                _issue(beat_id, "anthropomorphic_phrase", match.start(), match.end(), match.group(0))
            )

        # Rule 6: whole-word absolute-claim terms.
        for match in _ABSOLUTE_RE.finditer(text):
            issues.append(
                _issue(beat_id, "absolute_claim_term", match.start(), match.end(), match.group(0))
            )

    # Rule 4: flag every beat whose opening recurs across beats.
    for occurrences in opening_occurrences.values():
        if len(occurrences) > 1:
            for beat_id, o_start, o_end, evidence in occurrences:
                issues.append(
                    _issue(
                        beat_id,
                        "repetitive_opening_three_words",
                        o_start,
                        o_end,
                        evidence,
                    )
                )

    beat_order = {bid: i for i, bid in enumerate(EXPECTED_IDS)}
    issues.sort(
        key=lambda it: (
            beat_order[it["beat"]],
            _RULE_PRIORITY[it["rule"]],
            it["start"],
        )
    )
    return issues


def _error_exit(message):
    sys.stderr.write(json.dumps({"error": message}) + "\n")
    sys.exit(1)


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(
        description="Offline eight-beat script-review helper. Emits diagnostics JSON to stdout only."
    )
    parser.add_argument(
        "--input",
        required=True,
        help="JSON object containing a 'beats' key with eight {id, text} beats",
    )
    args = parser.parse_args(argv)

    try:
        data = json.loads(args.input)
    except json.JSONDecodeError as exc:
        _error_exit("invalid JSON input: %s" % exc)

    if not isinstance(data, dict) or "beats" not in data:
        _error_exit("input must be a JSON object containing a 'beats' key")

    try:
        diagnostics = review_script(data["beats"])
    except ValueError as exc:
        _error_exit(str(exc))
    except Exception as exc:  # CLI must never emit a traceback
        _error_exit("review failed: %s" % exc)

    sys.stdout.write(json.dumps({"diagnostics": diagnostics}, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
