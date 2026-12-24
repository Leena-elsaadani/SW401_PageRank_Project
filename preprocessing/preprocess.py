
from pathlib import Path
import os
import tempfile

PROJECT_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = PROJECT_DIR / "data/raw/soc-LiveJournal1.txt"
OUTPUT_FILE = PROJECT_DIR / "data/processed/livejournal_clean.txt"
SAMPLES_DIR = PROJECT_DIR / "data/samples"
MAX_VERTEX_ID = 2**31 - 2


def parse_edge_record(line, path, line_number):
    parts = line.split()
    if len(parts) != 2:
        raise ValueError(f"{path}:{line_number}: expected exactly two vertex IDs")
    for field, token in (("source", parts[0]), ("destination", parts[1])):
        if not token or (token != "0" and (token[0] < "1" or token[0] > "9")) or not token.isascii() or not token.isdecimal():
            raise ValueError(f"{path}:{line_number}: {field} vertex ID must be canonical ASCII decimal")
    source_node, destination_node = map(int, parts)
    if source_node < 0 or destination_node < 0:
        raise ValueError(f"{path}:{line_number}: vertex IDs must be nonnegative")
    if source_node > MAX_VERTEX_ID or destination_node > MAX_VERTEX_ID:
        raise ValueError(f"{path}:{line_number}: vertex ID exceeds supported graph range")
    return source_node, destination_node


def is_ignored_record(line):
    stripped = line.strip()
    return not stripped or stripped.startswith("#")


def preprocess():
    edge_count = 0

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile("w", dir=OUTPUT_FILE.parent, prefix=OUTPUT_FILE.name + ".",
                                         suffix=".tmp", delete=False) as destination:
            temp_path = Path(destination.name)
            with open(INPUT_FILE, "r") as source:
                for line_number, line in enumerate(source, start=1):
                    if is_ignored_record(line):
                        continue
                    source_node, destination_node = parse_edge_record(line.strip(), INPUT_FILE, line_number)
                    destination.write(f"{source_node} {destination_node}\n")
                    edge_count += 1
            destination.flush()
            os.fsync(destination.fileno())
        os.replace(temp_path, OUTPUT_FILE)
    except Exception:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        raise

    print("Preprocessing completed!")
    print(f"Valid edges: {edge_count:,}")
    print("Invalid records: 0 (processing fails at the first invalid record)")
    print(f"Output size: {OUTPUT_FILE.stat().st_size:,} bytes")


def create_sample(target_mb, sample_name):
    target_bytes = target_mb * 1024 * 1024
    sample_path = SAMPLES_DIR / sample_name

    written_bytes = 0
    edge_count = 0

    with open(OUTPUT_FILE, "r") as source, \
         open(sample_path, "w") as destination:

        for line in source:
            line_bytes = len(line.encode("utf-8"))

            if written_bytes + line_bytes > target_bytes:
                break

            destination.write(line)
            written_bytes += line_bytes
            edge_count += 1

    print(f"\nCreated {sample_name}")
    print(f"Edges: {edge_count:,}")
    print(f"Size: {written_bytes:,} bytes")


if __name__ == "__main__":
    preprocess()

    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    create_sample(100, "livejournal_100MB.txt")
    create_sample(500, "livejournal_500MB.txt")
