import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from status_client import describe, poll, FINAL

class TestStatus(unittest.TestCase):
    def test_final(self):
        self.assertEqual(describe({"status": "SUCCESS"}), ("SUCCESS", True))
        self.assertIn("REFUNDED", FINAL)
    def test_unknown_not_final(self):
        self.assertEqual(describe({}), ("UNKNOWN", False))
        self.assertEqual(describe({"status": "PROCESSING"}), ("PROCESSING", False))
    def test_poll_until_success(self):
        seq = iter([(404, {}), (200, {"status": "PROCESSING"}), (200, {"status": "SUCCESS"})])
        status, _ = poll("addr", interval=0, sleep=lambda s: None, fetch=lambda a: next(seq))
        self.assertEqual(status, "SUCCESS")
    def test_poll_gives_up_nonfinal(self):
        status, _ = poll("addr", interval=0, max_polls=3, sleep=lambda s: None,
                         fetch=lambda a: (200, {"status": "PROCESSING"}))
        self.assertEqual(status, "PROCESSING")

if __name__ == "__main__":
    unittest.main()
