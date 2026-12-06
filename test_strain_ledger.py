from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import unittest

from strain_ledger import audit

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


if __name__ == "__main__":
    unittest.main()
