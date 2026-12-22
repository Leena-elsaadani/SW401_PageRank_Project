import pathlib
import socket
import subprocess
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class QueryServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = pathlib.Path(cls.temp.name)
        cls.graph = cls.root / "graph.txt"
        cls.graph.write_text("0 1\n")
        cls.binary = cls.root / "server"
        subprocess.run(["g++", "-std=c++17", "-O2", str(ROOT / "src/sequential/graph.cpp"),
                        str(ROOT / "src/sequential/pagerank.cpp"), str(ROOT / "src/query/server.cpp"),
                        "-o", str(cls.binary)], check=True)
        cls.port = cls._free_port()
        cls.proc = subprocess.Popen([str(cls.binary), "--graph", str(cls.graph), "--port", str(cls.port)],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        ready = cls.proc.stdout.readline().strip()
        if not ready.startswith("READY "):
            raise RuntimeError(f"query server failed to start: {ready}; {cls.proc.stderr.read()}")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try: cls.proc.wait(timeout=2)
        except subprocess.TimeoutExpired: cls.proc.kill()
        cls.temp.cleanup()

    @staticmethod
    def _free_port():
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def request(self, payload):
        with socket.create_connection(("127.0.0.1", self.port), timeout=2) as sock:
            sock.sendall(payload)
            return sock.makefile("rb").readline().decode().strip()

    def test_end_to_end_query_uses_computed_rank(self):
        result = self.request(b"GET 0\n")
        fields = result.split()
        self.assertEqual(fields[:2], ["OK", "0"])
        self.assertAlmostEqual(float(fields[2]), 0.3508771929824561, places=6)

    def test_malformed_and_unavailable_requests(self):
        self.assertTrue(self.request(b"bad\n").startswith("ERR"))
        self.assertTrue(self.request(b"GET 99\n").startswith("ERR vertex unavailable"))

    def test_incomplete_request_times_out_safely(self):
        with socket.create_connection(("127.0.0.1", self.port), timeout=2) as sock:
            sock.settimeout(7)
            self.assertIn("ERR incomplete", sock.recv(128).decode())


if __name__ == "__main__":
    unittest.main()
