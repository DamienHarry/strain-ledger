"""Enumerate small cases without sharing the production recurrence."""
from pathlib import Path
import itertools
import json
import os
import random
import subprocess
import sys
import unittest

from order_review import review, COUNT_LIMIT
from strain_ledger import order_report, yieldtrace_csv

ROOT = Path(__file__).resolve().parent
CASE = (ROOT / 'examples' / 'branches.csv').read_bytes()


def rows(data):
    return [[3 * i + 2, str(x), "0"] for i, x in enumerate(data)]


class OrderTests(unittest.TestCase):
    def test_adjacent_pairs_can_hide_more_unavoidable_omissions(self):
        values = [3, 4, 5, 0, 1, 2]
        result = review(rows(values), limit=0)
        self.assertEqual(result["summary"], dict(samples=6, retained=3, outside=3,
                                                 paths="2", always=0, sometimes=6, never=0))
        self.assertFalse(any(result["examples"].values()))

    def test_two_individual_choices_need_not_combine(self):
        report = order_report(CASE, focus=8)
        self.assertEqual(report["summary"], dict(samples=10, retained=8, outside=2,
                                                 paths="3", always=6, sometimes=4, never=0))
        self.assertEqual(report["focus"]["longest_through"], "2")
        self.assertEqual([r["source_line"] for r in report["examples"]["sometimes"]], [6,7,8,9])
        self.assertEqual(report["decreasing_pairs"], 2)
        with self.assertRaises(ValueError):
            yieldtrace_csv(CASE)
        case = order_report(CASE, case=True)
        self.assertEqual(len(case["rows"]), 10)
        self.assertEqual(case["rows"][5], [7, "0.002", "310"])
        self.assertEqual(case["summary"], report["summary"])

    def test_focusing_an_outside_measurement_reports_the_shorter_bound(self):
        data = rows([1, 2, 100, 3, 4, 5])
        a = review(data, focus=8, limit=0)["focus"]
        self.assertEqual((a["membership"], a["length_if_required"]), ("never", 3))
        self.assertEqual(a["witness_if_required"], [2, 5, 8])
        with self.assertRaisesRegex(ValueError,"start line"):
            review(data, focus=3)

    def test_interleaved_csv_counts_by_original_start_line(self):
        records = (b"strain,stress_mpa,lot,extra\r\n0,0,A,\"two\r\nlines\"\r\n"
                   b"0,0,B,p\r\n0.02,10,A,private\r\n0.01,11,A,unused\r\n0.03,12,A,more\r\n")
        with self.assertRaisesRegex(ValueError, "exactly one"):
            order_report(records, group="lot")
        case = order_report(records, group="lot", only={"A"}, case=True)
        self.assertEqual([r[0] for r in case["rows"]],[2,5,6,7])
        self.assertEqual(case["summary"]["paths"],"2")
        self.assertNotIn("private", json.dumps(case))
        self.assertEqual(order_report(records,group="lot",only={"A"},focus=6)["focus"]["sample"], 3)

    def test_fixed_and_scientific_decimals_remain_exact(self):
        a = "0.1"+"0"*36
        x = [a+"1", a+"2", a+"3"]
        self.assertEqual(review(rows(x))["summary"]["always"], 3)
        self.assertEqual(review(rows(["0.1",".10","+1.0e-1"]))["summary"]["paths"], "3")
        fine = b"strain,stress_mpa\n1e-37,0\n1e-36,1"
        self.assertEqual(order_report(fine)["summary"]["always"], 2)
        with self.assertRaisesRegex(ValueError, "decimal limits"):
            order_report(fine, case=True)

    def test_overflow_of_path_counter_preserves_membership(self):
        pairs = [i for i in range(4096) for _ in range(2)]
        exact = review(rows(pairs[:-2]), limit=0)
        self.assertEqual(int(exact["summary"]["paths"]), COUNT_LIMIT // 2)
        result = review(rows(pairs + [4096]), focus=len(pairs)*3+2, limit=0)
        self.assertIsNone(result["summary"]["paths"])
        self.assertIsNone(result["focus"]["longest_through"])
        self.assertEqual(result["focus"]["membership"], "always")
        self.assertEqual(result["summary"]["sometimes"], 8192)

    def test_wide_order_is_reviewable_but_exceeds_the_interactive_link_limit(self):
        data = b"strain,stress_mpa\n" + b"0,0\n"*800 + b"1,1\n"*800
        self.assertEqual(order_report(data)["summary"]["paths"], "640000")
        with self.assertRaisesRegex(ValueError,"links"):
            order_report(data, case=True)

    def test_cli_separates_the_uncorrected_case_and_strict_handoff(self):
        def run(*flags):
            return subprocess.run([sys.executable, "-B", "strain_ledger.py",
                "examples/branches.csv", *flags], capture_output=True, cwd=ROOT, text=True)
        x = run("--format","review","--focus-line","8")
        self.assertEqual(x.returncode, 1)
        self.assertEqual(json.loads(x.stdout)["focus"]["source_line"],8)
        y = run("--format","order-case")
        self.assertEqual(y.returncode,0)
        self.assertEqual(json.loads(y.stdout),order_report(CASE,case=True))
        for flags in [("--format","yieldtrace"),("--format","order-case","--focus-line","8"),
                      ("--format","review","--focus-line","1")]:
            z = run(*flags)
            self.assertEqual(z.returncode,2)
            self.assertEqual(z.stdout,"")

    def test_reproduction_script_checks_the_source_and_has_an_independent_count(self):
        from check_berkeley import quadratic, survey
        self.assertEqual(quadratic([3, 4, 5, 0, 1, 2]), (3, 2))
        self.assertEqual(quadratic([1, 1, 2, 2, 3]), (3, 4))
        with self.assertRaisesRegex(ValueError, "teaching CSV"):
            survey(CASE)

    def test_subsets_check_every_input_position(self):
        rng=random.Random(215)
        samples=0
        for _ in range(int(os.environ.get("STRAIN_CASES","300"))):
            xs=[rng.randrange(-3,6) for i in range(rng.randrange(1,11))]
            data=rows(xs)
            valid=[p for n in range(len(xs)+1)
                   for p in itertools.combinations(range(len(xs)),n)
                   if all(xs[a]<xs[b] for a,b in zip(p,p[1:]))]
            top=len(valid[-1])
            winners=[p for p in valid if len(p)==top]
            self.assertEqual(int(review(data)["summary"]["paths"]),len(winners))
            samples+=len(xs)
            for i in range(len(xs)):
                line=data[i][0]
                f=review(data,focus=line,limit=0)["focus"]
                yes=sum(i in p for p in winners)
                role="always" if yes==len(winners) else "sometimes" if yes else "never"
                self.assertEqual(f["membership"],role)
                self.assertEqual(f["length_if_required"],max(len(p) for p in valid if i in p))
                self.assertEqual(f["length_if_excluded"],max(len(p) for p in valid if i not in p))
                self.assertEqual(int(f["longest_through"]),yes)
                witness=tuple((v-2)//3 for v in f["witness_if_required"])
                self.assertIn(i,witness)
                self.assertIn(witness,valid)
                self.assertEqual(len(witness),f["length_if_required"])
        if "STRAIN_CASES" in os.environ:
            print(os.environ["STRAIN_CASES"],"curves,",samples,"position checks")


if __name__ == "__main__":
    unittest.main()
