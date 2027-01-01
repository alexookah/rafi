"""Ελέγχει, χωρίς δίκτυο, πόσες σελίδες διαβάζει το ρομπότ από κάθε PDF."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import robot

BASE = {"kind": "circular", "date": robot.TODAY.isoformat(), "title": "Τίτλος", "summary": "Περίληψη.", "points": [], "categories": ["lei"]}
JSON = {"summary": "Από το PDF."}


class Pdf(unittest.TestCase):
    def pages(self, *answers):
        with mock.patch.object(robot, "scrape", side_effect=answers) as s:
            return robot.read_pdf("u")[0], [c[1]["parsers"][0]["maxPages"] for c in s.call_args_list]

    def test_whole_document(self):
        self.assertEqual(self.pages({"json": JSON, "metadata": {"numPages": 120, "totalPages": 120}}), ({**JSON, "cut": None}, [150]))

    def test_very_long_document_is_cut(self):
        self.assertEqual(self.pages({"json": JSON, "metadata": {"numPages": 150, "totalPages": 300}}), ({**JSON, "cut": [150, 300]}, [150]))

    def test_falls_back_to_first_pages(self):
        part = {"json": JSON, "metadata": {"numPages": 8, "totalPages": 120}}
        self.assertEqual(self.pages(RuntimeError("408"), part), ({**JSON, "cut": [8, 120]}, [150, 8]))

    def test_unknown_page_count(self):
        self.assertEqual(self.pages({"json": JSON}), ({**JSON, "cut": None}, [150]))

    def test_no_credits_stops(self):
        self.assertRaises(robot.NoCredits, self.pages, robot.NoCredits())

    def test_record_keeps_the_cut(self):
        url, text = "https://example.test/a.pdf", "Εγκύκλιος για το Γυμνάσιο. " * 20
        doc = {"kind": "circular", "no": "Εγκύκλιος", "act": "1/Δ2", "date": robot.TODAY}
        for cut in ([150, 300], None):
            with mock.patch.object(robot, "read", return_value=(BASE, [url])), mock.patch.object(robot, "pdf_text", return_value=text), \
                    mock.patch.object(robot, "identify", return_value=doc), mock.patch.object(robot, "read_pdf", return_value=({**JSON, "cut": cut}, [])):
                f, why = robot.process("https://example.test/a", set(), [])
                self.assertEqual((why, f["sum"], f.get("cut")), ("", "Από το PDF.", cut))


if __name__ == "__main__":
    unittest.main()
