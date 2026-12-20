"""Independent small-domain oracle and end-to-end tests of the shipped zipapp."""
import csv
import io
import itertools
import json
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import rowproof

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "rowproof.pyz"


class Contract(unittest.TestCase):
    def test_every_possible_last_row(self):
        # 3 + 9 + 27 ordered groups. Enumerate all possible last-row pairs
        # directly, independently of the production min/max shortcut.
        groups = [g for n in (1, 2, 3)
                  for g in itertools.product((0, 1, 10**99), repeat=n)]
        with TemporaryDirectory() as directory:
            files = {}
            for i, group in enumerate(groups):
                path = Path(directory) / str(i)
                path.write_bytes(("sku,quantity\n" +
                                  "".join(f"A,{q}\n" for q in group)).encode())
                files[group] = path
            for a, b in itertools.product(groups, repeat=2):
                report, code = rowproof.reconcile(files[a], files[b])
                item, = report["items"]
                outcomes = sorted({y - x for x in a for y in b})
                if len(a) == len(b) == 1:
                    self.assertEqual(code, int(a != b))
                    self.assertEqual(item["delta"], str(outcomes[0]))
                else:
                    self.assertEqual((code, item["state"]), (2, "hold"))
                    self.assertNotIn("delta", item)
                    self.assertEqual(item["possible_last_write_delta_bounds"],
                                     [str(outcomes[0]), str(outcomes[-1])], (a, b))

    def test_build_matches_source(self):
        with zipfile.ZipFile(BUILD) as z:
            self.assertEqual(z.read("__main__.py"), (ROOT / "rowproof.py").read_bytes())
        with TemporaryDirectory() as directory:
            path = Path(directory) / "physical count.csv"
            for suffix, code in [(b"", 0), (b"B,9", 1), (b'A,1', 2),
                                 (b'"broken', 2), (b'\xff', 2), (b'X,\0', 2)]:
                original = Path(directory) / "baseline.csv"
                original.write_bytes(b"sku,quantity\r\nA,1\r\n")
                path.write_bytes(original.read_bytes() + suffix)
                result = subprocess.run([sys.executable, BUILD, original, path],
                                        cwd=directory, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(json.loads(result.stdout), rowproof.reconcile(original, path)[0])

    def test_round_trip_identity(self):
        keys = ['A', ' A', 'A ', 'a', '가', '가', '0', '00', 'A,"B"', 'A\r\nB']
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(["sku", "quantity"])
        writer.writerows((key, i) for i, key in enumerate(keys))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "stock.csv"
            path.write_bytes(buffer.getvalue().encode("utf-8-sig"))
            report, code = rowproof.reconcile(path, path)
            self.assertEqual(code, 0)
            self.assertEqual([item["sku"] for item in report["items"]], sorted(keys))
