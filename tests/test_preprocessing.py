import unittest
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from preprocessing import preprocess as preprocessing_module
from preprocessing.preprocess import is_ignored_record, parse_edge_record


class PreprocessInputTests(unittest.TestCase):
    def test_preprocessing_counts_only_written_edge_records(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / "input.txt", root / "clean.txt"
            source.write_text("# header\n1 2\n\n2 2\n1 2\n", encoding="ascii")
            with patch.object(preprocessing_module, "INPUT_FILE", source), \
                 patch.object(preprocessing_module, "OUTPUT_FILE", output), \
                 patch("builtins.print") as printed:
                preprocessing_module.preprocess()
            self.assertEqual(output.read_text(encoding="ascii"), "1 2\n2 2\n1 2\n")
            self.assertIn(unittest.mock.call("Valid edges: 3"), printed.call_args_list)

    def test_valid_directed_duplicate_and_self_loop_records(self):
        self.assertEqual(parse_edge_record("1 2", Path("edges.txt"), 1), (1, 2))
        self.assertEqual(parse_edge_record("1 2", Path("edges.txt"), 2), (1, 2))
        self.assertEqual(parse_edge_record("2 2", Path("edges.txt"), 3), (2, 2))

    def test_blank_and_comments_are_filtered_by_preprocess_loop(self):
        self.assertTrue(is_ignored_record("\n"))
        self.assertTrue(is_ignored_record("  # SNAP header\n"))
        self.assertFalse(is_ignored_record("1 2\n"))

    def test_rejects_invalid_records_with_location(self):
        for row in ("-1 2", "1 -2", "1", "", "1 2 3", "x 2", "+1 2", "01 2",
                    "1_0 2", "١ 2", "1 2147483647", "2147483648 1"):
            with self.subTest(row=row):
                with self.assertRaisesRegex(ValueError, r"edges\.txt:17:"):
                    parse_edge_record(row, Path("edges.txt"), 17)

    def test_failed_preprocessing_preserves_previous_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.txt"
            output = root / "clean.txt"
            source.write_text("0 1\n-1 2\n", encoding="ascii")
            output.write_text("previous valid output\n", encoding="ascii")
            with patch.object(preprocessing_module, "INPUT_FILE", source), \
                 patch.object(preprocessing_module, "OUTPUT_FILE", output):
                with self.assertRaisesRegex(ValueError, r"input\.txt:2:"):
                    preprocessing_module.preprocess()
            self.assertEqual(output.read_text(encoding="ascii"), "previous valid output\n")
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["clean.txt", "input.txt"])


if __name__ == "__main__":
    unittest.main()
