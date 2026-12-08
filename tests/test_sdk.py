import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from varsityapex import ingest, parse_mark, MarkType, Meet, Game, Dual, ReviewState, load_contest_dict
from varsityapex.sdk import UnsupportedFormat
from varsityapex.resolve import Resolver
FIX = pathlib.Path(__file__).parent / "fixtures"

class SDKTests(unittest.TestCase):
    def test_import_game(self):
        p=FIX/"scorebook-basketball-boxscore.csv"
        r=ingest(p)
        self.assertEqual(r.adapter,"scorebook_csv")
        self.assertEqual(r.source_sha256,hashlib.sha256(p.read_bytes()).hexdigest())
        c=r.contests[0]
        self.assertIsInstance(c,Game)
        self.assertEqual((c.home_score,c.away_score),(53,65))
        self.assertEqual(c.provenance.review_state,ReviewState.NEEDS_REVIEW)
        self.assertEqual(load_contest_dict(r.to_dict()["records"][0]["contest"]).home_score,53)
        self.assertEqual(json.loads(r.to_json())["reviewState"],"needs_review")
    def test_bad_totals(self):
        r=ingest(FIX/"scorebook-basketball-badtotals.csv")
        self.assertTrue(any(c.status=="fail" for c in r.checks[0]))
    def test_swim(self):
        r=ingest(FIX/"hytek-mm-swimming-results.txt")
        self.assertIsInstance(r.contests[0],Meet)
        self.assertGreater(len(r.contests[0].events),0)
        self.assertTrue(r.contests[0].provenance.source_sha256)
    def test_dual(self):
        r=ingest(FIX/"dual-tennis-match-card.txt")
        self.assertIsInstance(r.contests[0],Dual)
        self.assertEqual(r.contests[0].compute_points(),(5.0,4.0))
    def test_resolution(self):
        r=Resolver([{"name":"Copper Lake East"},{"name":"Copper Lake West"}]).resolve("Copper Lak")
        self.assertFalse(r.ok)
        self.assertEqual(len(r.candidates),2)
    def test_unknown_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"unknown.txt"
            p.write_text("Not a scorebook")
            with self.assertRaises(UnsupportedFormat):
                ingest(p)
    def test_mark(self):
        self.assertAlmostEqual(parse_mark("2:05.44",MarkType.TIME).value,125.44)
        self.assertFalse(parse_mark("DQ",MarkType.TIME).scored)
    def test_cli_failure(self):
        p=subprocess.run([sys.executable,"-m","varsityapex","import",str(FIX/"scorebook-basketball-badtotals.csv"),"--fail-on-findings"],capture_output=True,text=True)
        self.assertEqual(p.returncode,1,p.stderr)
        self.assertIn("records",json.loads(p.stdout))
if __name__=="__main__":
    unittest.main()
