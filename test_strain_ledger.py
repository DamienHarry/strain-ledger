from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import unittest

from strain_ledger import audit, yieldtrace_csv

ROOT = Path(__file__).parent
SAMPLE = (ROOT / "examples" / "synthetic.csv").read_bytes()


class LedgerTests(unittest.TestCase):
    def test_interleaved_curves_keep_measurement_order(self):
        result = audit(SAMPLE, group="specimen")
        self.assertEqual(result["input_sha256"],sha256(SAMPLE).hexdigest())
        a,b = [result["curves"][x] for x in ("A","B")]
        self.assertEqual((a["samples"],a["equal_pairs"],a["decreasing_pairs"]),(4,1,1))
        self.assertEqual(a["first_issues"][0]["previous_csv_line"], 4)
        self.assertEqual(a["first_issues"][0]["csv_line"],6)
        self.assertEqual(a["first_issues"][0]["sample"],3)
        self.assertEqual(b["status"],"strictly_increasing")

    def test_order_and_decimal_exactness(self):
        rows=b"strain,stress_mpa\n0.0000000000000000001,1\n0.0000000000000000002,2\n2e-19,3\n1e-19,4\n"
        c=audit(rows)["curves"]["(all rows)"]
        self.assertEqual([e["kind"] for e in c["first_issues"]],["equal_strain","decreasing_strain"])

    def test_group_selection_and_missing(self):
        self.assertTrue(audit(SAMPLE,group="specimen",only={"B"})["all_strictly_increasing"])
        with self.assertRaisesRegex(ValueError,"curve not found"):
            audit(SAMPLE,group="specimen",only={"C"})
        with self.assertRaisesRegex(ValueError,"--only requires"):
            audit(b"strain,stress_mpa\n0,1",only={"C"})

    def test_quoted_multiline_records_keep_physical_line_numbers(self):
        rows=b'strain,stress_mpa,notes\r\n0.1,1,"first\r\ncontinued"\r\n0.05,2,second\r\n'
        issue=audit(rows)["curves"]["(all rows)"]["first_issues"][0]
        self.assertEqual((issue["previous_csv_line"],issue["csv_line"]),(2,4))

    def test_short_curve_and_total_count_with_no_detail(self):
        self.assertFalse(audit(b"strain,stress_mpa\n0,1\n")["all_strictly_increasing"])
        result=audit(SAMPLE,group="specimen",limit=0)["curves"]["A"]
        self.assertEqual(result["first_issues"],[])
        self.assertEqual(result["decreasing_pairs"],1)

    def test_invalid_inputs_do_not_look_clean(self):
        for bad in [b"strain,strain,stress_mpa\n0,0,0\n",b"strain,stress_mpa\nNaN,0\n",
                    b"strain,stress_mpa\n0,Inf\n",b"strain,stress_mpa\n0,1,2\n",
                    b"strain,stress_mpa\n1e99999,0\n",b"strain,stress_mpa\n\xff,0\n"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit(bad)

    def test_cli_three_exit_codes(self):
        def run(*args):
            return subprocess.run([sys.executable,str(ROOT/"strain_ledger.py"),
                str(ROOT/"examples/synthetic.csv"),"--group-column","specimen",*args],
                capture_output=True,text=True)
        self.assertEqual(run("--only","B").returncode,0)
        self.assertEqual(run().returncode,1)
        failed=run("--only","C")
        self.assertEqual(failed.returncode,2)
        self.assertEqual(failed.stdout,"")



    def test_binary64_warning_is_separate_from_exact_decimal_order(self):
        raw = b"strain,stress_mpa\n0,1\n0.1,2\n0.1000000000000000001,3\n"
        result = audit(raw)
        self.assertTrue(result["all_strictly_increasing"])
        precision = result["curves"]["(all rows)"]["binary64"]
        self.assertEqual(precision["collapsed_increases"], 1)
        self.assertEqual(precision["first_issue"]["previous_csv_line"], 3)
        with self.assertRaisesRegex(ValueError, "collapsed_increase"):
            yieldtrace_csv(raw)
        for value in (b"1e-900", b"1e900"):
            data = b"strain,stress_mpa\n0,0\n0.1,1\n0.2," + value + b"\n"
            with self.assertRaisesRegex(ValueError, "overflow_or_underflow"):
                yieldtrace_csv(data)

    def test_yieldtrace_handoff_uses_original_physical_lines_and_no_label(self):
        raw = b'spec,x,y,source\nPRIVATE,0,0,"two\nlines"\nB,0,0,x\nPRIVATE,0.1,1,x\nPRIVATE,0.2,2,x\n'
        self.assertEqual(yieldtrace_csv(raw, "x", "y", "spec", {"PRIVATE"}),
                         "strain,stress_mpa,source_line\n0,0,2\n0.1,1,5\n0.2,2,6\n")
        for selection in [None, {"B"}, {"PRIVATE","B"}]:
            with self.assertRaises(ValueError):
                yieldtrace_csv(raw, "x", "y", "spec", selection)

    def test_cli_handoff_validates_the_entire_curve_before_emitting_csv(self):
        for label in ("R","Q"):
            result = subprocess.run([sys.executable, str(ROOT/"strain_ledger.py"),
                str(ROOT/"examples/two-runs.csv"), "--group-column", "specimen", "--only", label,
                "--format", "yieldtrace"], capture_output=True, text=True)
            if label == "R":
                self.assertEqual(result.returncode,0)
                self.assertIn("0.003,330,10\n0.004,340,12", result.stdout)
                self.assertNotIn("specimen", result.stdout)
            else:
                self.assertEqual(result.returncode,2)
                self.assertEqual(result.stdout,"")

    def test_exact_order_and_all_precision_counts_are_independent_of_example_limit(self):
        import random
        rng = random.Random(83)
        for _ in range(100):
            values = [rng.randint(0,12) for _ in range(80)]
            data = ("strain,stress_mpa\n"+"".join(f"{v}e-5,50\n" for v in values)).encode()
            curve = audit(data, limit=0)["curves"]["(all rows)"]
            self.assertEqual(curve["equal_pairs"], sum(x==y for x,y in zip(values,values[1:])))
            self.assertEqual(curve["decreasing_pairs"], sum(x>y for x,y in zip(values,values[1:])))
            self.assertEqual(curve["binary64"]["collapsed_increases"],0)

if __name__ == "__main__":
    unittest.main()
