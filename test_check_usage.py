import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import check_usage as tracker


class TrackerTests(unittest.TestCase):
    def test_quota_validation(self):
        buckets = [{"id": k.replace("_", "-"), "remaining_fraction": 1}
                   for k in tracker.CAPS]
        with patch.object(tracker.subprocess, "run") as run:
            proc = run.return_value
            proc.returncode = 0

            def read(items):
                proc.stdout = json.dumps({"command": {"data": {"groups": [
                    {"name": "Gemini", "buckets": items}]}}})
                return tracker.get_live_quota()["ok"]

            self.assertTrue(read(buckets))
            self.assertFalse(read(buckets[:-1]))
            self.assertFalse(read(buckets + buckets[:1]))
            for value in (None, True, -1, 1.01, "nan", "bad"):
                buckets[0]["remaining_fraction"] = value
                self.assertFalse(read(buckets))
            buckets[0]["remaining_fraction"] = 0
            self.assertTrue(read(buckets))
            proc.returncode = 1
            self.assertFalse(read(buckets))

    def test_window_evidence(self):
        prev = dict(gemini_5h_reset="a", gemini_weekly_reset="b",
                    gemini_5h_rem=1, gemini_weekly_rem=1, lifetime_gemini_usd=0)
        cur = dict(prev, gemini_5h_rem=.9, gemini_weekly_rem=.975,
                   lifetime_gemini_usd=3)

        def status(a, b):
            return tracker.detect_changes(a, b, quota={"ok": True})[1:]

        self.assertEqual(status(None, prev), (False, []))
        self.assertEqual(status(prev, prev), (False, []))
        self.assertEqual(status(prev, cur), (False, ["Gemini"]))
        self.assertEqual(status(prev, dict(cur, gemini_5h_reset="c")), (False, []))
        self.assertEqual(status(prev, dict(cur, lifetime_gemini_usd=1)), (True, []))
        self.assertEqual(status(prev, dict(cur, gemini_weekly_rem=.95)), (True, []))

    def test_model_versions(self):
        for name, slug in tracker.MODEL_ENUM_FALLBACK.values():
            self.assertTrue(tracker.get_model_price_and_pool(name, slug)[2], name)
        for name in ("Claude Opus 6", "Claude Sonnet 5.50", "claude-opus-5-50"):
            self.assertEqual(tracker.get_model_price_and_pool(name, "")[1:], ("3p", False))

    def test_partial_split(self):
        for fields in ({9: 40}, {10: 60}, {9: 40, 10: 30}):
            record = tracker._build_call_record(0, "", False, "Gemini 4 Neon", "",
                                                {3: 100, **fields})
            self.assertEqual((record["thinking"], record["visible"]), (40, 60))
            self.assertAlmostEqual(record["cost"], .0015)

    def test_history_preserves_old_columns_and_survives_failure(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "history.csv"
            path.write_text("timestamp_local,extra\r\nyesterday,keep\r\n")
            with patch.object(tracker, "HISTORY_CSV", str(path)):
                tracker.append_history({"timestamp_local": "today"})
                old, new = tracker.load_history()
                self.assertEqual(old["extra"], "keep")
                self.assertEqual(new["timestamp_local"], "today")
                before = path.read_bytes()
                with patch.object(tracker.os, "replace", side_effect=OSError):
                    with self.assertRaises(OSError):
                        tracker.append_history({})
                self.assertEqual(path.read_bytes(), before)
