import importlib.util
import json
import copy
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


    def test_verified_dataset_consistency(self):
        root=MODULE_PATH.parents[1]
        d=json.loads((root/"data.json").read_text(encoding="utf-8"))
        c=json.loads((root/"conference_sources.json").read_text(encoding="utf-8"))
        js=(root/"data.js").read_text(encoding="utf-8").removeprefix("window.CONFERENCE_DATA = ").strip().removesuffix(";")
        self.assertEqual(json.loads(js),d)
        self.assertEqual({x["acronym"] for x in d["conferences"]},{x["acronym"] for x in c["conferences"]})
        for conf in d["conferences"]:
            self.assertEqual(len(conf["editions"]),len({e["year"] for e in conf["editions"]}))
            for ed in conf["editions"]:
                self.assertTrue(updater.chronological(ed,ed["year"]),(conf["acronym"],ed))
                self.assertNotIn("estimated",ed)
                self.assertNotIn("accounts.google.com",ed["source"])
                for field in updater.DATE_FIELDS:
                    if ed.get(field):
                        self.assertTrue(ed["fieldSources"][field].startswith("https://"))
        sea=next(c for c in d["conferences"] if c["acronym"]=="SEA")
        ed=next(e for e in sea["editions"] if e["year"]==2027)
        self.assertEqual(ed["submission"],"2027-02-12")
        self.assertEqual(ed["abstract"],"2027-02-05")
        self.assertEqual(ed["conferenceStart"],"2027-07-21")

    def test_strict_sea_dates_do_not_copy_abstract(self):
        conf={"acronym":"SEA","name":"Symposium on Experimental Algorithms"}
        url="https://sea2027.iti.kit.edu/"
        html="""<h1>SEA 2027</h1><ul><li>Abstract submission deadline: Feb 5th, 2027</li>
        <li>Paper submission deadline: Feb 12th, 2027</li><li>Notification: April 14th, 2027</li>
        <li>Final versions due: May 11th, 2027</li><li>Conference: July 21st - 23rd, 2027</li></ul>"""
        result=updater.FetchResult(url,html,"text/html")
        self.assertTrue(updater.edition_identity(result,conf,2027))
        dates=updater.strict_official_dates(result,conf,2027).values
        self.assertEqual(dates,{"abstract":"2027-02-05","submission":"2027-02-12","notification":"2027-04-14","cameraReady":"2027-05-11","conferenceStart":"2027-07-21","conferenceEnd":"2027-07-23"})

    def test_identity_rejects_wrong_edition_and_login(self):
        conf={"acronym":"SEA","name":"Symposium on Experimental Algorithms"}
        html="<title>SEA 2026</title><h1>SEA 2026</h1><p>See you in 2027</p>"
        self.assertFalse(updater.edition_identity(updater.FetchResult("https://sea2026.github.io/",html,"text/html"),conf,2027))
        self.assertFalse(updater.edition_identity(updater.FetchResult("https://accounts.google.com/v3/signin/identifier","<title>SEA 2027</title>","text/html"),conf,2027))

    def test_pending_and_conflicting_rows_do_not_invent_deadlines(self):
        conf={"acronym":"STOC","name":"ACM Symposium on Theory of Computing"}
        html="""<h1>STOC 2027</h1><ul><li>Submission deadline: TBD</li>
        <li>Notification: February 1, 2027</li><li>Notification: February 2, 2027</li>
        <li>Video submission deadline: November 17, 2026</li>
        <li>Workshop submission deadline: March 14, 2027</li></ul>"""
        result=updater.FetchResult("https://acm-stoc.org/stoc2027/cfp.html",html,"text/html")
        self.assertEqual(updater.strict_official_dates(result,conf,2027).values,{})

    def test_yearless_deadline_before_autumn_conference(self):
        conf={"acronym":"ISAAC","name":"International Symposium on Algorithms and Computation"}
        result=updater.FetchResult("https://www.algo-door.com/isaac2027/","<h1>ISAAC 2027</h1><p>Camera-ready deadline: September 25</p>","text/html")
        self.assertEqual(updater.strict_official_dates(result,conf,2027,{"conferenceStart":"2027-12-07"}).values,{"cameraReady":"2027-09-25"})

    def test_reject_chronology_and_nonofficial_updates(self):
        conf={"acronym":"SEA","editions":[{"year":2027,"submission":"2027-02-12","notification":"2027-04-14"}]}
        original=copy.deepcopy(conf)
        candidate=updater.Candidate("official","https://sea2027.iti.kit.edu/",official_url="https://sea2027.iti.kit.edu/",values={"notification":"2027-01-01"})
        self.assertFalse(updater.apply_verified_candidate(conf,2027,candidate,[],[]))
        self.assertEqual(conf,original)
        candidate=updater.Candidate("wikicfp","https://wikicfp.com/",values={"submission":"2027-01-01"})
        self.assertFalse(updater.apply_verified_candidate(conf,2027,candidate,[],[]))
        self.assertEqual(conf,original)

    def test_verified_change_updates_only_its_field_and_preserves_main_event(self):
        conf={"acronym":"IWOCA","editions":[{"year":2027,"submission":"2027-02-15","conferenceStart":"2027-06-21","conferenceEnd":"2027-06-23","deadlineCutoffs":{"submission":{"date":"2027-02-15","zone":"AoE","source":"https://kam.mff.cuni.cz/conferences/iwoca27/"}},"protectedFields":["conferenceStart","conferenceEnd"]}]}
        url="https://kam.mff.cuni.cz/conferences/iwoca27/"
        candidate=updater.Candidate("official",url,official_url=url,values={"submission":"2027-02-19","conferenceEnd":"2027-06-25"})
        self.assertTrue(updater.apply_verified_candidate(conf,2027,candidate,[],[]))
        ed=conf["editions"][0]
        self.assertEqual(ed["submission"],"2027-02-19")
        self.assertEqual(ed["conferenceEnd"],"2027-06-23")
        self.assertEqual(ed["fieldSources"]["submission"],url)
        self.assertNotIn("deadlineCutoffs",ed)



    def test_venue_nav_is_ignored_but_explicit_venue_is_read(self):
        conf={"acronym":"SEA","name":"Symposium on Experimental Algorithms"}
        result=updater.FetchResult("https://sea2027.iti.kit.edu/","<h1>SEA 2027</h1><nav><p>Venue &amp; Travel</p></nav><p>Venue: Karlsruhe, Germany</p>","text/html")
        candidate=updater.strict_official_dates(result,conf,2027)
        self.assertEqual(candidate.location,"Karlsruhe, Germany")


if __name__ == "__main__":
    unittest.main()
