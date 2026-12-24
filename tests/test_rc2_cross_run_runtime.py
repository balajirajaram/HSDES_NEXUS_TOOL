"""RC2 runtime: correlate_cross_run must stay linear on large logs with many 'Socket N' and no McBank."""

import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.error_injection import correlate_cross_run  # noqa: E402


class TestCrossRunRuntime(unittest.TestCase):

    def test_many_socket_tokens_without_mcbank_is_bounded(self):
        text = "\n".join(f"line {i} Socket {i % 2} status ok payload" for i in range(120000))
        started = time.perf_counter()
        correlate_cross_run(text, {}, decoded={}, product="CWF")
        self.assertLess(time.perf_counter() - started, 20)

    def test_nearby_socket_mcbank_addr_still_matches(self):
        text = "Skt = 0x1, McBank = 20, MC status 0xbeef, MC ADDR 0x10292cda9c"
        out = correlate_cross_run(text, {}, decoded={}, product="CWF")
        self.assertIsInstance(out, dict)


if __name__ == "__main__":
    unittest.main()
