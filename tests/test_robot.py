"""Ελέγχει, χωρίς δίκτυο, ότι το ρομπότ αποθηκεύει τις κρυφές ερωτήσεις και λέξεις."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import robot

BASE = {"relevant": True, "kind": "fek", "fek_series": "Β", "fek_number": 99, "date": robot.TODAY.isoformat(),
        "protocol": "1/Δ2", "title": "Τίτλος", "summary": "Περίληψη.", "points": [], "categories": ["lei"]}


class Hidden(unittest.TestCase):
    def run_with(self, page, pdf):
        with mock.patch.object(robot, "read", side_effect=[({**BASE, **page}, []), (pdf, [])]), \
                mock.patch.object(robot, "is_pdf", return_value=True):
            return robot.process("https://example.test/a")

    def test_pdf_wins_and_is_trimmed(self):
        f = self.run_with({"ask": ["παλιά"], "words": ["παλιά"]},
                          {"summary": "Από το PDF.", "ask": [f" ερώτηση  {i} " for i in range(12)], "words": ["πούλμαν", ""]})
        self.assertEqual(f["ask"], [f"ερώτηση {i}" for i in range(8)])
        self.assertEqual(f["words"], ["πούλμαν"])

    def test_missing_fields(self):
        f = self.run_with({}, {"summary": "Από το PDF."})
        self.assertEqual((f["ask"], f["words"]), ([], []))


if __name__ == "__main__":
    unittest.main()
