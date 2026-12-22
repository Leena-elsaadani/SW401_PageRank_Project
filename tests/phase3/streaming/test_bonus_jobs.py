import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
MAPPER = ROOT / "src/hadoop/topk_mapper.py"
REDUCER = ROOT / "src/hadoop/topk_reducer.py"
RUNNER = ROOT / "scripts/phase3/run_topk.sh"


class TopKTests(unittest.TestCase):
    def test_local_job_matches_independent_expected_topk_and_deduplicates(self):
        source = "0\t0.1\t1\t1\n1\t0.4\t0\t0\n2\t0.3\t0\t0\n1\t0.35\t0\t0\n"
        # Independent ordering: vertex 1's maximum record (0.4), then vertex 2 (0.3).
        with tempfile.TemporaryDirectory() as td:
            inp = pathlib.Path(td) / "input.tsv"; out = pathlib.Path(td) / "top.tsv"
            inp.write_text(source)
            subprocess.run([str(RUNNER), str(inp), "2", str(out), "--local"], check=True)
            self.assertEqual(out.read_text(), "1\t0.40000000000000002\n2\t0.29999999999999999\n")

    def test_empty_input_and_zero_k(self):
        for k in ("0", "3"):
            result = subprocess.run(["python3", str(REDUCER), k], input="", text=True,
                                    capture_output=True, check=True)
            self.assertEqual(result.stdout, "")

    def test_mapper_rejects_malformed_rank_row(self):
        result = subprocess.run(["python3", str(MAPPER)], input="x\tNaN\n", text=True,
                                capture_output=True)
        self.assertNotEqual(result.returncode, 0)

    def test_reducer_rejects_malformed_record(self):
        result = subprocess.run(["python3", str(REDUCER), "2"], input="bad\n", text=True,
                                capture_output=True)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
