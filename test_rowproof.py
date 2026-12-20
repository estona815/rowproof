import itertools
import tempfile
import unittest
from pathlib import Path
from rowproof import reconcile


class Tests(unittest.TestCase):
    def check(self, a, b, code):
        with tempfile.TemporaryDirectory() as d:
            paths = [Path(d)/s for s in "ab"]
            for p, body in zip(paths, (a,b)):
                p.write_bytes(body if isinstance(body, bytes) else
                              ("sku,quantity\n"+body).encode("utf-8-sig"))
            report, actual = reconcile(*paths)
            self.assertEqual(actual, code)
            return {r["sku"]:r for r in report["items"]}

    def test_permutations(self):
        for x in itertools.permutations([2,5,7]):
            for y in itertools.permutations([3,11]):
                a,b = ("".join(f"A,{i}\n" for i in g) for g in (x,y))
                r = self.check(a+"B,12",b+"B,10",2)
                self.assertEqual(r["B"]["delta"],"-2")
                self.assertTrue(r["A"]["sum_would_hide_duplicate"])
                self.assertEqual(r["A"]["possible_last_write_delta_bounds"],["-4","9"])
                self.assertNotIn("delta",r["A"])

    def test_missing(self):
        r = self.check("0017,0","17,0",1)
        self.assertEqual([v["state"] for v in r.values()],["system only","physical only"])

    def test_precision(self):
        self.assertEqual(self.check("A,"+"9"*100,"A,0",1)["A"]["delta"],"-"+"9"*100)

    def test_invalid(self):
        for v in ["","-1","0.0"," 1","1,2","９","1"*101]:
            self.assertEqual(self.check("A,"+v,"A,0",2)["A"]["state"],"hold")
        self.check(",1","",2)

    def test_abort(self):
        for bad in [b"",b"sku,quantity\n\xff",'A,1\n"oops',"a"*150000]:
            r=self.check(bad,"A,1\nB,2",2)
            self.assertTrue(all(r[k]["state"]=="hold" for k in ("A","B")))

    def test_multiline(self):
        s='"X,\nY",1\r\nZ,2'
        r=self.check(s,s,0)
        self.assertEqual(r["X,\nY"]["system"][0]["lines"],[2,3])
        self.assertEqual(r["Z"]["physical"][0]["lines"],[4,4])

    def test_ambiguous_boundaries(self):
        for broken in ['A"B,2', 'A\x00B,3', '"A"x,2', 'B,1"2']:
            s = 'B,1\n' + broken
            result = self.check(s, s, 2)
            self.assertEqual(result["B"]["state"], "hold")
            self.assertNotIn("delta", result["B"])

    def test_escaped_quotes(self):
        s = '"A""B","12"\r\n"C,\r\n""D""",4'
        result = self.check(s, s, 0)
        self.assertEqual(result['A"B']['delta'], '0')
        self.assertEqual(result['C,\r\n"D"']['system'][0]['lines'], [3,4])

    def test_scale(self):
        s="".join(f"{i},1\n" for i in range(20000))
        self.assertEqual(len(self.check(s,s,0)),20000)
