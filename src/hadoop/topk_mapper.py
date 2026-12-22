#!/usr/bin/env python3
"""Map node-state TSV records to one global top-k candidate key."""
import math
import sys

for number, line in enumerate(sys.stdin, 1):
    fields = line.rstrip("\n").split("\t")
    if len(fields) < 2:
        print(f"topk mapper: line {number}: expected vertex ID and rank", file=sys.stderr)
        sys.exit(1)
    try:
        vertex = int(fields[0])
        rank = float(fields[1])
        if vertex < 0 or not math.isfinite(rank) or rank < 0:
            raise ValueError
    except ValueError:
        print(f"topk mapper: line {number}: invalid ID or rank", file=sys.stderr)
        sys.exit(1)
    print(f"TOP\t{rank:.17g}\t{vertex}")
