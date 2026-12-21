import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "data/phase3/fixtures"
INPUT = (FIX / "tiny_graph_nodes.tsv").read_text()


def task(name, rows, *args, success=True):
    p = subprocess.run([ROOT / "build/phase3" / name, *args], input=rows,
                       text=True, capture_output=True)
    if success != (p.returncode == 0):
        raise AssertionError((name, p.returncode, p.stderr))
    return p.stdout


def grouped(rows):
    return "".join(sorted(rows.splitlines(True), key=lambda x: x.split("\t")[0]))


class Pipeline(unittest.TestCase):
    def test_fixture(self):
        expected = dict(line.split() for line in
                        (FIX / "expected_one_iteration.tsv").read_text().splitlines())
        mapped = task("mapper", INPUT).splitlines(True)
        for passes in range(3):
            # Simulate two independent spill files, including contribution-only groups.
            parts = ["".join(mapped[i::2]) for i in range(2)]
            for _ in range(passes):
                parts = [task("combiner", grouped(part)) for part in parts]
            output = task("reducer", grouped("".join(parts)), "7", str(2/7))
            self.assertEqual(len(output.splitlines()), 7)
            total = 0
            for before, after in zip(INPUT.splitlines(), output.splitlines()):
                key, rank, structure = after.split("\t", 2)
                self.assertEqual([key, structure], before.split("\t", 2)[::2])
                self.assertAlmostEqual(float(rank), float(expected[key]), delta=1e-12)
                total += float(rank)
            self.assertAlmostEqual(total, 1, delta=1e-12)

    def test_invalid(self):
        for row in ["0\t1\t0", "0\t1\t2\t1", "0\tnan\t0\t",
                    "01\t1\t0\t", "0\t1\t1\t-1", "0\t1\t0\t1"]:
            task("mapper", row, success=False)
        state = "0\tS\t1\t0\t\n"
        for rows in [state * 2, "0\tC\t1", state + "0\tX\t1"]:
            task("reducer", rows, "1", "1", success=False)


if __name__ == "__main__":
    unittest.main()
