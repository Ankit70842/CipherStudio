"""Isolated integration tests for the Save & check script approval-page action.

At most 8 meaningful stdlib unittest tests using temp fixture data and a
transient loopback server, consistent with test_approval.py. The fixture setup
methods are reused from test_approval.ApprovalTests without importing its
TestCase into discovery (the import is local to setUp). No real DATA, scheduled
tasks, services, model calls, generation or uploads are touched.
"""
import http.client
import json
import unittest
import urllib.parse
from datetime import datetime, timedelta

import server as app

CLEAN = [
    "Why does the loose ball keep moving forward?",
    "The cart brakes but the ball keeps rolling on.",
    "Before braking the cart and ball moved together.",
    "The brakes slow the cart while the ball stays free.",
    "For a moment ignore friction and watch the ball.",
    "It moves forward relative to the slowing cart below.",
    "Once it passes the edge gravity pulls it down.",
    "Motion changes when a net force acts on it.",
]


class ScriptReviewIntegrationTests(unittest.TestCase):
    def setUp(self):
        from test_approval import ApprovalTests

        self.close = ApprovalTests.close.__get__(self)
        ApprovalTests.setUp(self)

    def saved(self):
        return json.loads((app.DATA / ("a" * 32 + ".json")).read_text())

    def post(self, **changes):
        body = {
            "token": app.TOKEN,
            "id": "a" * 32,
            "hash": self.d["content_sha256"],
            "script": "\n\n".join(x["text"] for x in self.d["beats"]),
            "decision": "review",
        }
        body.update(changes)
        conn = http.client.HTTPConnection("127.0.0.1", app.PORT)
        conn.request(
            "POST",
            "/decision",
            urllib.parse.urlencode(body),
            {"Content-Type": "application/x-www-form-urlencoded"},
        )
        r = conn.getresponse()
        code = r.status
        r.read()
        conn.close()
        return code

    def get(self):
        conn = http.client.HTTPConnection("127.0.0.1", app.PORT)
        conn.request("GET", "/")
        r = conn.getresponse()
        body = r.read().decode()
        conn.close()
        return body

    def future_date(self):
        return (datetime.now(app.IST).date() + timedelta(days=1)).isoformat()

    def test_review_saves_without_approving_and_rebinds_hash(self):
        script = "\n\n".join(CLEAN)
        self.assertEqual(self.post(script=script), 303)
        d = self.saved()
        self.assertFalse(d["approved"])
        self.assertEqual(d["state"], "awaiting_owner_approval")
        self.assertEqual(d["content_sha256"], app.digest(d))
        self.assertEqual("\n\n".join(x["text"] for x in d["beats"]), script)
        self.assertNotEqual(d["content_sha256"], self.d["content_sha256"])

    def test_review_has_no_slot_or_job_side_effects(self):
        self.assertEqual(self.post(script="\n\n".join(CLEAN)), 303)
        d = self.saved()
        self.assertNotIn("target_date", d)
        self.assertNotIn("target_slot", d)
        self.assertNotIn("approved_at_utc", d)
        self.assertNotIn("approval_origin", d)
        self.assertFalse((app.ROOT / "automation/daily/runs").exists())

    def test_warnings_match_newly_saved_text(self):
        flagged = list(CLEAN)
        flagged[7] = "Motion always changes when a net force acts now."
        self.assertEqual(self.post(script="\n\n".join(flagged)), 303)
        body = self.get()
        self.assertIn("Absolute term (always/never/only)", body)
        self.assertIn("always", body)
        self.assertNotIn("A moving object keeps moving", body)
        ids = list(app.validate.__globals__["IDS"])
        long = (
            "Why does the cart keep rolling forward "
            + "and the ball keeps moving " * 6
            + "with <script>alert('x')</script> in it now?"
        )
        beats = [
            {"id": eid, "text": long if i == 0 else "The cart stops now."}
            for i, eid in enumerate(ids)
        ]
        rendered = app.writing_checks(beats)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertNotIn("<script>", rendered)

    def test_missing_token_and_stale_hash_leave_file_unchanged(self):
        path = app.DATA / ("a" * 32 + ".json")
        before = path.read_bytes()
        self.assertEqual(self.post(token=""), 400)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.post(hash="stale"), 400)
        self.assertEqual(path.read_bytes(), before)

    def test_review_cannot_edit_approved_script(self):
        self.assertEqual(
            self.post(decision="approve", date=self.future_date(), slot="01"), 303
        )
        approved = (app.DATA / ("a" * 32 + ".json")).read_bytes()
        self.assertEqual(self.post(decision="review"), 400)
        self.assertEqual((app.DATA / ("a" * 32 + ".json")).read_bytes(), approved)

    def test_review_cannot_edit_rejected_script(self):
        self.assertEqual(self.post(decision="reject"), 303)
        rejected = (app.DATA / ("a" * 32 + ".json")).read_bytes()
        self.assertEqual(self.post(decision="review"), 400)
        self.assertEqual((app.DATA / ("a" * 32 + ".json")).read_bytes(), rejected)

    def test_approve_remains_separate_gated_action_after_review(self):
        self.assertEqual(self.post(script="\n\n".join(CLEAN)), 303)
        new_hash = self.saved()["content_sha256"]
        date = self.future_date()
        self.assertEqual(
            self.post(decision="approve", hash=self.d["content_sha256"], date=date, slot="01"),
            400,
        )
        self.assertFalse(self.saved()["approved"])
        self.assertEqual(
            self.post(decision="approve", hash=new_hash, date=date, slot="01"), 303
        )
        self.assertTrue(self.saved()["approved"])

    def test_clean_wording_not_described_as_release_approval(self):
        self.assertEqual(self.post(script="\n\n".join(CLEAN)), 303)
        body = self.get()
        self.assertIn(
            "does not mean the script is approved, passed or ready for release", body
        )
        self.assertFalse(self.saved()["approved"])


if __name__ == "__main__":
    unittest.main()