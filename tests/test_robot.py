"""Ελέγχει, χωρίς δίκτυο, ότι το ρομπότ αποθηκεύει τις κρυφές ερωτήσεις και λέξεις."""
import json, os, sys, tempfile, unittest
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

    def test_main_keeps_hidden_fields_in_search_json(self):
        f = self.run_with({"ask": ["ερώτηση"], "words": ["λέξη"]}, {})
        page = '<script type="application/json" id="data">{"updated":"","feks":[]}</script>'
        old, link = {"https://old.test": {"ask": [], "words": [], "qa": [{"q": ["α"], "a": "β", "art": "γ"}]}}, "https://x.test/1"
        with tempfile.TemporaryDirectory() as d:
            paths = {k: os.path.join(d, k) for k in ("PAGE", "SEARCH", "SEEN")}
            for k, v in (("PAGE", page), ("SEARCH", json.dumps(old)), ("SEEN", '{"x": "ok"}')):
                with open(paths[k], "w", encoding="utf-8") as out:
                    out.write(v)
            with mock.patch.multiple(robot, KEY="x", SOURCES=[("α", "https://x.test/", r"x\.test/\d")], **paths), \
                    mock.patch.object(robot, "scrape", return_value={"markdown": f"[νέο]({link})"}), \
                    mock.patch.object(robot, "process", return_value=f):
                robot.main()
            with open(paths["PAGE"], encoding="utf-8") as a, open(paths["SEARCH"], encoding="utf-8") as b:
                html, search = a.read(), json.load(b)
        self.assertIn("Τίτλος", html)
        self.assertNotIn('"ask"', html)
        self.assertEqual((search[f["url"]]["ask"], search[f["url"]]["words"]), (["ερώτηση"], ["λέξη"]))
        self.assertEqual(search["https://old.test"], old["https://old.test"])


if __name__ == "__main__":
    unittest.main()
