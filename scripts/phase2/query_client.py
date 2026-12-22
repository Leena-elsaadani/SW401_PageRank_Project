#!/usr/bin/env python3
"""Request a PageRank result with a bounded client-side timeout."""
import argparse
import socket
import sys

parser = argparse.ArgumentParser()
parser.add_argument("host")
parser.add_argument("port", type=int)
parser.add_argument("vertex", type=int)
parser.add_argument("--timeout", type=float, default=2.0)
args = parser.parse_args()
try:
    with socket.create_connection((args.host, args.port), timeout=args.timeout) as sock:
        sock.settimeout(args.timeout)
        sock.sendall(f"GET {args.vertex}\n".encode("ascii"))
        response = sock.makefile("rb").readline(256).decode("ascii").rstrip("\n")
    print(response)
    if not response.startswith("OK "):
        sys.exit(1)
except (OSError, TimeoutError) as error:
    print(f"query failed or timed out: {error}", file=sys.stderr)
    sys.exit(2)
