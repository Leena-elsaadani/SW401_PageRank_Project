"""Integration suite for the isolated Hadoop LocalJobRunner setup."""
import csv
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "data/phase3/fixtures"


class Hadoop(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def experiment(self, name, source, *extra):
        out = self.root / name
        evidence = self.root / (name + "-logs")
        subprocess.run([ROOT / "scripts/phase3/run_combiner_experiment.sh", source, out,
                        "--local", "--reducers", "2", "--iterations", "3",
                        "--evidence", evidence, *extra], check=True)
        with (evidence / "combiner_counters.csv").open() as stream:
            return list(csv.DictReader(stream))

    def test_global_mass_and_repeated_jobs(self):
        rows = self.experiment("tiny", FIX / "tiny_graph_nodes.tsv",
                               "--expected", FIX / "expected_one_iteration.tsv")
        self.assertEqual(len(rows), 6)
        before = (FIX / "tiny_graph_nodes.tsv").read_text().splitlines()
        edges = {}
        for line in before:
            key, _, _, adj = line.split("\t")
            edges[int(key)] = list(map(int, adj.split(","))) if adj else []
        ranks = [1 / len(edges)] * len(edges)
        for step in range(1, 4):
            mass = sum(ranks[i] for i in edges if not edges[i])
            updated = [(0.15 + 0.85 * mass) / len(edges)] * len(edges)
            for i, targets in edges.items():
                for j in targets:
                    updated[j] += 0.85 * ranks[i] / len(targets)
            ranks = updated
            for mode in ("off", "on"):
                folder = self.root / "tiny" / f"{mode}-{step:03d}"
                parts = list(folder.glob("part-*"))
                self.assertEqual(len(parts), 2)
                for part in parts:
                    for line in part.read_text().splitlines():
                        key, rank, _ = line.split("\t", 2)
                        self.assertAlmostEqual(float(rank), ranks[int(key)], delta=1e-12)
        self.assertEqual(rows[0]["Map output records"], "16")
        self.assertEqual(rows[0]["Combine input records"], "0")

    def test_uniform_all_dangling_stops_after_one_job(self):
        source = self.root / "isolates.tsv"
        source.write_text("0\t0.5\t0\t\n1\t0.5\t0\t\n")
        rows = self.experiment("stable", source)
        self.assertEqual([row["step"] for row in rows], ["1", "1"])
        self.assertTrue(all(float(row["L1"]) < 1e-8 for row in rows))


if __name__ == "__main__":
    unittest.main()
