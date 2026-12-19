"""Independent one-iteration reference checks for the Phase 3 tiny graph."""

from __future__ import annotations

import math
import unittest
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "data" / "phase3" / "fixtures"
DAMPING = 0.85
TOLERANCE = 1e-14


def read_node_fixture() -> dict[int, tuple[float, int, list[int]]]:
    vertices: dict[int, tuple[float, int, list[int]]] = {}
    path = FIXTURES / "tiny_graph_nodes.tsv"
    with path.open(encoding="utf-8", newline="") as stream:
        for line_number, line in enumerate(stream, start=1):
            fields = line.rstrip("\r\n").split("\t")
            if len(fields) != 4:
                raise AssertionError(f"{path}: expected four fields on line {line_number}")
            try:
                vertex_id = int(fields[0])
                rank = float(fields[1])
                out_degree = int(fields[2])
                neighbors = [] if fields[3] == "" else [int(value) for value in fields[3].split(",")]
            except ValueError as error:
                raise AssertionError(f"{path}: invalid value on line {line_number}") from error
            if vertex_id in vertices:
                raise AssertionError(f"{path}: duplicate vertex {vertex_id}")
            if not math.isfinite(rank) or rank < 0:
                raise AssertionError(f"{path}: invalid rank for vertex {vertex_id}")
            if out_degree < 0 or out_degree != len(neighbors):
                raise AssertionError(f"{path}: out-degree mismatch for vertex {vertex_id}")
            vertices[vertex_id] = (rank, out_degree, neighbors)
    return vertices


def read_expected_ranks() -> dict[int, float]:
    expected: dict[int, float] = {}
    path = FIXTURES / "expected_one_iteration.tsv"
    with path.open(encoding="utf-8", newline="") as stream:
        for line_number, line in enumerate(stream, start=1):
            fields = line.rstrip("\r\n").split("\t")
            if len(fields) != 2:
                raise AssertionError(f"{path}: expected two fields on line {line_number}")
            try:
                vertex_id, rank = int(fields[0]), float(fields[1])
            except ValueError as error:
                raise AssertionError(f"{path}: invalid value on line {line_number}") from error
            if vertex_id in expected:
                raise AssertionError(f"{path}: duplicate vertex {vertex_id}")
            if not math.isfinite(rank) or rank < 0:
                raise AssertionError(f"{path}: invalid rank for vertex {vertex_id}")
            expected[vertex_id] = rank
    return expected


def calculate_one_iteration(
    vertices: dict[int, tuple[float, int, list[int]]], damping: float
) -> dict[int, float]:
    node_count = len(vertices)
    if node_count == 0:
        raise ValueError("PageRank reference requires at least one vertex")

    dangling_mass = sum(rank for rank, out_degree, _ in vertices.values() if out_degree == 0)
    base_rank = (1.0 - damping) / node_count
    updated: dict[int, float] = {}
    for target in vertices:
        incoming_sum = 0.0
        for source, (rank, out_degree, neighbors) in vertices.items():
            if out_degree:
                incoming_sum += sum(1 for neighbor in neighbors if neighbor == target) * rank / out_degree
        updated[target] = base_rank + damping * (incoming_sum + dangling_mass / node_count)
    return updated


class Phase3ReferenceCorrectness(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vertices = read_node_fixture()
        cls.expected = read_expected_ranks()
        cls.calculated = calculate_one_iteration(cls.vertices, DAMPING)

    def test_fixture_preserves_documented_graph_semantics(self) -> None:
        self.assertEqual(set(self.vertices), set(range(7)))
        edges = Counter(
            (source, target)
            for source, (_, _, neighbors) in self.vertices.items()
            for target in neighbors
        )
        self.assertEqual(sum(edges.values()), 9)
        self.assertEqual(edges[(4, 5)], 2)
        self.assertEqual(edges[(4, 4)], 1)
        self.assertEqual(edges[(0, 1)], 1)
        self.assertEqual(edges[(1, 0)], 0)
        self.assertEqual(self.vertices[5][1], 0)
        self.assertEqual(self.vertices[6][1], 0)
        self.assertNotIn(6, {target for _, target in edges})

    def test_global_dangling_mass_is_redistributed_to_every_vertex(self) -> None:
        dangling_mass = sum(rank for rank, degree, _ in self.vertices.values() if degree == 0)
        self.assertAlmostEqual(dangling_mass, 2.0 / 7.0, delta=TOLERANCE)
        dangling_share = DAMPING * dangling_mass / len(self.vertices)
        self.assertAlmostEqual(dangling_share, 0.0346938775510204, delta=TOLERANCE)
        base_rank = (1.0 - DAMPING) / len(self.vertices)
        self.assertAlmostEqual(
            self.calculated[6], base_rank + dangling_share, delta=TOLERANCE
        )

    def test_fixture_reference_matches_independent_calculation_per_vertex(self) -> None:
        self.assertEqual(set(self.expected), set(self.vertices))
        self.assertEqual(len(self.expected), len(self.vertices))
        errors = {
            vertex: abs(self.calculated[vertex] - self.expected[vertex])
            for vertex in self.vertices
        }
        self.assertLessEqual(max(errors.values()), TOLERANCE)

    def test_reference_ranks_are_finite_nonnegative_and_conserve_rank(self) -> None:
        self.assertEqual(set(self.calculated), set(range(7)))
        self.assertTrue(all(math.isfinite(rank) and rank >= 0.0 for rank in self.calculated.values()))
        self.assertAlmostEqual(sum(self.calculated.values()), 1.0, delta=TOLERANCE)

    def test_all_dangling_reference_redistributes_all_rank(self) -> None:
        vertices = {0: (0.5, 0, []), 1: (0.5, 0, [])}
        calculated = calculate_one_iteration(vertices, DAMPING)
        self.assertAlmostEqual(calculated[0], 0.5, delta=TOLERANCE)
        self.assertAlmostEqual(calculated[1], 0.5, delta=TOLERANCE)
        self.assertAlmostEqual(sum(calculated.values()), 1.0, delta=TOLERANCE)

    def test_single_dangling_vertex_reference(self) -> None:
        calculated = calculate_one_iteration({0: (1.0, 0, [])}, DAMPING)
        self.assertAlmostEqual(calculated[0], 1.0, delta=TOLERANCE)

    def test_single_vertex_self_loop_is_not_dangling(self) -> None:
        calculated = calculate_one_iteration({0: (1.0, 1, [0])}, DAMPING)
        self.assertAlmostEqual(calculated[0], 1.0, delta=TOLERANCE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
