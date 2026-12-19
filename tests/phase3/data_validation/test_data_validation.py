#!/usr/bin/env python3
"""Streaming validation for Phase 3 datasets and tiny reference fixtures."""

from __future__ import annotations

import csv
import hashlib
import math
import unittest
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / "data/phase3/manifests/dataset_manifest.csv"
FIXTURES = ROOT / "data/phase3/fixtures"
ID_CAPACITY = 10_000_000  # SNAP LiveJournal IDs are below this bound.


def read_manifest() -> dict[str, dict[str, str]]:
    with MANIFEST.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    return {row["dataset_name"]: row for row in rows}


def inspect_edge_file(path: Path) -> dict[str, object]:
    """Scan a dataset once, hashing bytes and counting valid directed edges."""
    digest = hashlib.sha256()
    edge_count = byte_count = 0
    max_id = -1
    sources = bytearray(ID_CAPACITY)
    targets = bytearray(ID_CAPACITY)
    endpoints = bytearray(ID_CAPACITY)

    with path.open("rb") as stream:
        for line_number, raw in enumerate(stream, start=1):
            byte_count += len(raw)
            digest.update(raw)
            source, target = parse_edge_record(raw, path, line_number)
            if source >= ID_CAPACITY or target >= ID_CAPACITY:
                raise AssertionError(f"{path}: endpoint exceeds validation bitmap capacity at line {line_number}")
            sources[source] = 1
            targets[target] = 1
            endpoints[source] = endpoints[target] = 1
            max_id = max(max_id, source, target)
            edge_count += 1

    return {
        "byte_count": byte_count,
        "edge_count": edge_count,
        "distinct_source_ids": sum(sources),
        "distinct_target_ids": sum(targets),
        "distinct_edge_vertex_ids": sum(endpoints),
        "max_vertex_id": max_id,
        "sha256": digest.hexdigest(),
    }


def parse_edge_record(raw: bytes, path: Path, line_number: int) -> tuple[int, int]:
    fields = raw.split()
    if len(fields) != 2:
        raise AssertionError(f"{path}: malformed edge record at line {line_number}")
    if any(not field.isdigit() for field in fields):
        raise AssertionError(f"{path}: endpoint is not a nonnegative decimal ID at line {line_number}")
    return int(fields[0]), int(fields[1])


def read_node_fixture() -> tuple[dict[int, tuple[float, int, list[int]]], Counter[tuple[int, int]]]:
    vertices: dict[int, tuple[float, int, list[int]]] = {}
    edges: Counter[tuple[int, int]] = Counter()
    path = FIXTURES / "tiny_graph_nodes.tsv"
    with path.open(encoding="utf-8", newline="") as stream:
        for line_number, line in enumerate(stream, start=1):
            fields = line.rstrip("\n").split("\t")
            if len(fields) != 4:
                raise AssertionError(f"{path}: expected four tab-separated fields at line {line_number}")
            vertex_id, rank, out_degree = int(fields[0]), float(fields[1]), int(fields[2])
            neighbors = [] if fields[3] == "" else [int(value) for value in fields[3].split(",")]
            if vertex_id in vertices:
                raise AssertionError(f"{path}: duplicate vertex row {vertex_id}")
            vertices[vertex_id] = (rank, out_degree, neighbors)
            edges.update((vertex_id, neighbor) for neighbor in neighbors)
    return vertices, edges


class Phase3DataValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = read_manifest()
        cls.scanned: dict[str, dict[str, object]] = {}

    def scan(self, dataset_name: str) -> dict[str, object]:
        if dataset_name not in self.scanned:
            row = self.manifest[dataset_name]
            path = ROOT / row["relative_path"]
            self.scanned[dataset_name] = inspect_edge_file(path)
        return self.scanned[dataset_name]

    def test_manifest_datasets_are_present_and_match_measured_content(self) -> None:
        self.assertEqual(
            set(self.manifest),
            {"livejournal_100MB", "livejournal_500MB", "livejournal_clean"},
        )
        for name, row in self.manifest.items():
            with self.subTest(dataset=name):
                path = ROOT / row["relative_path"]
                self.assertTrue(path.is_file(), f"missing dataset: {path}")
                measured = self.scan(name)
                for field in (
                    "byte_count",
                    "edge_count",
                    "distinct_source_ids",
                    "distinct_target_ids",
                    "distinct_edge_vertex_ids",
                    "max_vertex_id",
                    "sha256",
                ):
                    manifest_field = "file_size_bytes" if field == "byte_count" else field
                    self.assertEqual(str(measured[field]), row[manifest_field], field)
                self.assertEqual(
                    int(row["logical_vertex_count"]),
                    int(row["max_vertex_id"]) + 1,
                    "logical count must follow the documented max-ID-plus-one convention",
                )
                self.assertEqual(row["validation_status"], "PASS")

    def test_malformed_or_negative_edge_records_are_rejected(self) -> None:
        invalid_records = (b"1\n", b"1 2 3\n", b"x 2\n", b"-1 2\n", b"\n")
        for raw in invalid_records:
            with self.subTest(record=raw):
                with self.assertRaises(AssertionError):
                    source, target = parse_edge_record(raw, Path("invalid_fixture"), 1)
                    self.assertGreaterEqual(source, 0)
                    self.assertGreaterEqual(target, 0)

    def test_samples_are_exact_prefixes_of_cleaned_edge_list(self) -> None:
        clean = ROOT / self.manifest["livejournal_clean"]["relative_path"]
        for name in ("livejournal_100MB", "livejournal_500MB"):
            sample = ROOT / self.manifest[name]["relative_path"]
            with self.subTest(dataset=name), clean.open("rb") as full, sample.open("rb") as prefix:
                while chunk := prefix.read(1024 * 1024):
                    self.assertEqual(full.read(len(chunk)), chunk, "sample differs from cleaned-file prefix")
                self.assertIn("prefix", self.manifest[name]["sampling_method"].lower())

    def test_tiny_fixture_preserves_edges_and_declared_outdegrees(self) -> None:
        vertices, edges = read_node_fixture()
        self.assertEqual(set(vertices), set(range(7)))
        self.assertEqual(sum(edges.values()), 9)
        for vertex, (rank, out_degree, neighbors) in vertices.items():
            with self.subTest(vertex=vertex):
                self.assertEqual(out_degree, len(neighbors))
                self.assertTrue(math.isfinite(rank) and rank >= 0.0)
        self.assertEqual(edges[(4, 5)], 2, "duplicate directed edge must be preserved")
        self.assertEqual(edges[(4, 4)], 1, "self-loop must be preserved")
        self.assertEqual(edges[(0, 1)], 1, "directed edge 0 -> 1 must be present")
        self.assertEqual(edges[(1, 0)], 0, "edge direction must not be reversed")

    def test_one_iteration_reference_contains_each_vertex_once(self) -> None:
        path = FIXTURES / "expected_one_iteration.tsv"
        seen: list[int] = []
        ranks: list[float] = []
        with path.open(encoding="utf-8", newline="") as stream:
            for line_number, line in enumerate(stream, start=1):
                fields = line.rstrip("\n").split("\t")
                self.assertEqual(len(fields), 2, f"expected two fields on line {line_number}")
                seen.append(int(fields[0]))
                ranks.append(float(fields[1]))
        self.assertEqual(seen, list(range(7)))
        self.assertEqual(len(set(seen)), 7)
        self.assertTrue(all(math.isfinite(rank) and rank >= 0.0 for rank in ranks))
        self.assertAlmostEqual(sum(ranks), 1.0, delta=1e-14)


if __name__ == "__main__":
    unittest.main(verbosity=2)
