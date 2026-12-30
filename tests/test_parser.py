import importlib.util
import unittest
import sys
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "update_conferences.py"
spec = importlib.util.spec_from_file_location("updater", MODULE_PATH)
updater = importlib.util.module_from_spec(spec)
assert spec.loader
sys.modules[spec.name] = updater
spec.loader.exec_module(updater)


class ParserTests(unittest.TestCase):
    def test_date_range(self):
        dates = updater.extract_dates("June 17-19, 2026", 2026, {2026})
        self.assertEqual([updater.iso(d) for d in dates][:2], ["2026-06-17", "2026-06-19"])

    def test_cross_month_range(self):
        dates = updater.extract_dates("June 30 - July 2, 2026", 2026, {2026})
        self.assertEqual([updater.iso(d) for d in dates][:2], ["2026-06-30", "2026-07-02"])

    def test_wikicfp_candidate_score(self):
        conf = {"acronym": "WADS", "name": "Algorithms and Data Structures Symposium", "aliases": []}
        self.assertGreaterEqual(
            updater.score_wikicfp_candidate("WADS 2027 Algorithms and Data Structures Symposium", conf, 2027),
            55,
        )
        self.assertLess(
            updater.score_wikicfp_candidate("WADS 2026 unrelated workshop", conf, 2027),
            0,
        )


    def test_esa_official_deadlines(self):
        conf = {"editionUrlTemplate": "https://algo-conference.org/{year}/esa/"}
        url = conf["editionUrlTemplate"].format(year=2026)
        html = """<h2>ESA 2026</h2><h3>Important Dates</h3><ul>
        <li>Abstract submission deadline: April 21, anywhere on Earth.</li>
        <li>Paper submission deadline: April 23, anywhere on Earth.</li>
        <li>Notification: June 26</li></ul>"""
        class Client:
            def get(self, request_url):
                return updater.FetchResult(url, html, "text/html") if request_url == url else None
        candidate = updater.esa_official_candidate(Client(), conf, 2026)
        self.assertEqual(candidate.values, {
            "abstract": "2026-04-21", "submission": "2026-04-23",
            "notification": "2026-06-26",
        })

    def test_esa_does_not_copy_other_year_or_unannounced_dates(self):
        conf = {"editionUrlTemplate": "https://algo-conference.org/{year}/esa/"}
        url = conf["editionUrlTemplate"].format(year=2027)
        class Client:
            def get(self, request_url):
                if request_url == url:
                    return updater.FetchResult(
                        "https://algo-conference.org/2026/esa/",
                        "<h2>ESA 2026</h2><p>Paper submission deadline: April 23</p>",
                        "text/html",
                    )
                return updater.FetchResult(
                    request_url, "<h1>ALGO 2027</h1><p>Hello world!</p>", "text/html"
                )
        self.assertIsNone(updater.esa_official_candidate(Client(), conf, 2027))

    def test_esa_abstract_does_not_become_paper_deadline(self):
        conf = {"editionUrlTemplate": "https://algo-conference.org/{year}/esa/"}
        url = conf["editionUrlTemplate"].format(year=2027)
        html = """<h2>ESA 2027</h2><ul>
        <li>Abstract submission deadline: April 21</li>
        <li>Paper submission deadline: TBD</li>
        <li>Notification: June 26</li></ul>"""
        class Client:
            def get(self, request_url):
                return updater.FetchResult(url, html, "text/html") if request_url == url else None
        candidate = updater.esa_official_candidate(Client(), conf, 2027)
        self.assertEqual(candidate.values, {"abstract": "2027-04-21", "notification": "2027-06-26"})


if __name__ == "__main__":
    unittest.main()
