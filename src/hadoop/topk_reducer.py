#!/usr/bin/env python3
"""Deduplicate vertex records and emit descending top-k PageRank rows."""
import math
import sys

def main():
    if len(sys.argv) != 2:
        print("Usage: topk_reducer.py K", file=sys.stderr)
        return 2
    try:
        k = int(sys.argv[1])
        if k < 0:
            raise ValueError
    except ValueError:
        print("topk reducer: K must be a nonnegative integer", file=sys.stderr)
        return 2
    ranks = {}
    for number, line in enumerate(sys.stdin, 1):
        fields = line.rstrip("\n").split("\t")
        if len(fields) == 3 and fields[0] == "TOP":
            fields = fields[1:]
        if len(fields) != 2:
            print(f"topk reducer: line {number}: malformed mapper value", file=sys.stderr)
            return 1
        try:
            rank = float(fields[0]); vertex = int(fields[1])
            if vertex < 0 or rank < 0 or not math.isfinite(rank):
                raise ValueError
        except ValueError:
            print(f"topk reducer: line {number}: invalid rank or vertex", file=sys.stderr)
            return 1
        ranks[vertex] = max(rank, ranks.get(vertex, -math.inf))
    for vertex, rank in sorted(ranks.items(), key=lambda item: (-item[1], item[0]))[:k]:
        print(f"{vertex}\t{rank:.17g}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
