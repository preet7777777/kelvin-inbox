import json
import unittest
from pathlib import Path

from triage import process


class InboxTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("client-inbox.json").read_text(encoding="utf8"))
        self.rows = {r["id"]: r for r in process(self.data)["messages"]}

    def test_sample_coverage_and_draft_boundary(self):
        self.assertEqual(set(self.rows), {f"m{i:02}" for i in range(1, 25)})
        self.assertFalse(any(r["auto_send"] for r in self.rows.values()))
        self.assertEqual({k for k, r in self.rows.items() if r["draft"]},
                         {"m04", "m05", "m09", "m10", "m17", "m19", "m24"})
        self.assertIn("14 Dec 2026, 14:00–17:00 IST", self.rows["m24"]["draft"])
        self.assertIn("waiting for a part", self.rows["m10"]["draft"])

    def test_hold_exceptions_even_with_valid_ticket(self):
        for body, owner in [("burning smell", "Product safety"), ("cancel", "Booking changes"),
                            ("Aadhaar 1234 5678 9876", "Privacy"), ("cash demand", "Conduct")]:
            self.data["inbox"] = [dict(self.data["inbox"][0], subject="Status SR-40087", body=body)]
            result = process(self.data)
            row = result["messages"][0]
            self.assertEqual(row["owner"], owner)
            self.assertIsNone(row["draft"])
            self.assertNotIn("1234 5678 9876", json.dumps(result))

    def test_missing_and_partial_references(self):
        for key in ["m14", "m21"]:
            self.assertIsNone(self.rows[key]["ticket"])
            self.assertIsNone(self.rows[key]["draft"])

    def test_related_messages_survive_reordering(self):
        self.data["inbox"].reverse()
        self.assertEqual(process(self.data)["messages"], list(self.rows.values()))
        self.assertEqual(self.rows["m15"]["related"], ["m01", "m07"])
        self.assertEqual(self.rows["m12"]["related"], ["m22"])

    def test_no_draft_for_same_day_stale_or_ambiguous_records(self):
        message = dict(self.data["inbox"][0], subject="Status")
        for body in ["SR-40112", "SR-40087 and SR-40144"]:
            self.data["inbox"] = [dict(message, body=body)]
            self.assertIsNone(process(self.data)["messages"][0]["draft"])
        self.data["inbox"] = [dict(message, body="SR-40087")]
        export = self.data["open_tickets_export"]
        export["exported_at"] = "2026-12-10T07:00:00+05:30"
        self.assertIsNone(process(self.data)["messages"][0]["draft"])
        export["exported_at"] = "2026-12-11T07:00:00+05:30"
        export["tickets"] *= 2
        self.assertIsNone(process(self.data)["messages"][0]["draft"])
