import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import check_usage as tracker
import records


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

            # Schema change vs offline + extra 3rd pool + split 3P group descriptions
            proc.returncode = 0
            proc.stdout = json.dumps({"command": {"data": {"groups": [
                {"name": "Gemini", "description": "G1", "buckets": [{"id": "gemini-6h", "remaining_fraction": 0.5}]}
            ]}}})
            bad_schema = tracker.get_live_quota()
            self.assertFalse(bad_schema["ok"])
            self.assertEqual(bad_schema["reason"], "schema")
            self.assertIn("no recognized quota buckets", bad_schema["detail"])

            for payload in ({}, {"command": {"data": {"groups": []}}}):
                proc.stdout = json.dumps(payload)
                empty = tracker.get_live_quota()
                self.assertFalse(empty["ok"])
                self.assertEqual(empty["reason"], "schema")
                self.assertIn("no quota groups", empty["detail"])

            proc.stdout = json.dumps({"command": {"data": {"groups": [
                {"name": "Gemini", "description": "Gem", "buckets": buckets[:2]},
                {"name": "Claude", "description": "Opus", "buckets": buckets[2:3]},
                {"name": "GPT", "description": "OSS", "buckets": buckets[3:4]},
                {"name": "Video", "description": "Veo", "buckets": [{"id": "video-5h", "remaining_fraction": 0.75}]},
            ]}}})
            rich = tracker.get_live_quota()
            self.assertTrue(rich["ok"])
            self.assertEqual(rich["3p_models_desc"], "Opus · OSS")
            self.assertEqual(rich["extra_groups"], ["Video"])
            self.assertEqual(rich["extra_pools"][0]["rem_5h"], 0.75)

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
        for name in ("Gemini 4 Neon 2", "gemini-4-neon-pro", "gemini-3.8-flash-2"):
            self.assertEqual(tracker.get_model_price_and_pool(name, "")[1:], ("gemini", False))
        for name in ("gpt-oss-120b-turbo", "DeepSeek V4", "o3-mini"):
            self.assertEqual(tracker.get_model_price_and_pool(name, "")[1:], ("3p", False))

    def test_unknown_model_has_no_invented_api_value(self):
        record = tracker._build_call_record(
            1, "unknown", False, "Future Model", "future-model",
            {2: 1_000_000, 3: 100_000},
        )
        self.assertFalse(record["known_price"])
        self.assertIsNone(record["rates"])
        self.assertEqual(record["cost"], 0.0)
        self.assertEqual(tracker.agg([record])["cost"], 0.0)

    def test_renamed_models_merge_and_stay_priced(self):
        self.assertEqual(tracker.canonical_model_label("Gemini Neon (High)"), "Gemini 4 Neon (High)")
        self.assertEqual(tracker.canonical_model_label("Gemini 4 Neon (Medium)"), "Gemini 4 Neon (Medium)")
        self.assertEqual(tracker.canonical_model_label("Gemini Carbon (Medium)"), "Gemini 4 Carbon (Medium)")
        self.assertEqual(tracker.canonical_model_label("Gemini Hydrogen (High)"), "Gemini 4 Hydrogen (High)")
        self.assertEqual(tracker.canonical_model_label("Gemini Argon (Medium)"), "Gemini 4 Argon (Medium)")
        self.assertEqual(tracker.canonical_model_label("Gemini Carbon 2"), "Gemini Carbon 2")
        self.assertEqual(tracker.canonical_model_label("Gemini 4 Helium (High)"), "Gemini Helium (High)")
        old = tracker._build_call_record(0, "a", False, "Gemini 4 Neon (High)", "gemini-4-neon",
                                         {2: 1000, 5: 9000, 3: 100})
        new = tracker._build_call_record(1, "b", False, "Gemini Neon (High)", "gemini-neon",
                                         {2: 1000, 5: 9000, 3: 100})
        self.assertEqual(old["model"], new["model"])
        self.assertEqual((new["pool"], new["known_price"], new["rates"]), ("gemini", True, (3.0, 0.15, 15.0)))
        for lbl, slg, expected_rates in (
            ("Gemini Carbon (Medium)", "gemini-carbon", (4.0, 0.20, 20.0)),
            ("Gemini Hydrogen (High)", "gemini-hydrogen", (1.5, 0.075, 7.5)),
            ("Gemini Argon (Medium)", "gemini-argon", (4.0, 0.20, 20.0)),
        ):
            rec = tracker._build_call_record(2, "c", False, lbl, slg, {2: 1000, 5: 9000, 3: 100})
            self.assertEqual((rec["pool"], rec["known_price"], rec["rates"]), ("gemini", True, expected_rates))
        self.assertFalse(tracker.get_model_price_and_pool("Gemini Carbon 2", "gemini-carbon-2")[2])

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

    def test_quota_failure_reasons_are_specific(self):
        cases = [
            (FileNotFoundError(), "not found"),
            (subprocess.TimeoutExpired("agy", 25), "timed out"),
        ]
        for error, text in cases:
            with patch.object(tracker.subprocess, "run", side_effect=error):
                quota = tracker.get_live_quota()
            self.assertFalse(quota["ok"])
            self.assertEqual(quota["reason"], "offline")
            self.assertIn(text, quota["detail"])
        with patch.object(tracker.subprocess, "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "{not json"
            quota = tracker.get_live_quota()
        self.assertFalse(quota["ok"])
        self.assertIn("invalid JSON", quota["detail"])
        with patch.object(tracker.subprocess, "run", side_effect=FileNotFoundError):
            self.assertEqual(tracker.get_agy_version(), "unknown")

    def test_quota_detail_reaches_notes(self):
        quota = {"ok": False, "reason": "offline", "detail": "agy was not found on PATH"}
        notes = tracker.detect_changes(None, {}, quota=quota)[0]
        self.assertTrue(any("agy was not found on PATH" in n for n in notes))

    def test_unreadable_database_is_counted_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tracker, "AGY_DIR", tmp):
            folder = Path(tmp) / "conversations"
            folder.mkdir()
            (folder / "broken.db").write_bytes(b"this is not a sqlite database" * 50)
            calls, count, diag = tracker.scan_all_calls({}, 100)
        self.assertEqual((calls, count, diag["db_errors"]), ([], 1, 1))

    def test_clean_empty_install_is_not_flagged_incomplete(self):
        import time
        from contextlib import ExitStack
        from datetime import datetime
        now = time.time()
        buckets = [dict(id=k.replace("_", "-"), remaining_fraction=.41,
                        reset_time=datetime.fromtimestamp(now + (7200 if "5h" in k else 86400)).isoformat())
                   for k in tracker.CAPS]
        with ExitStack() as stack:
            folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            stack.enter_context(patch.object(records, "ROOT", folder))
            stack.enter_context(patch.object(tracker, "AGY_DIR", str(folder)))
            stack.enter_context(patch.object(tracker, "HISTORY_CSV", str(folder / "history.csv")))
            stack.enter_context(patch.object(tracker, "REPORT_HTML", str(folder / "report.html")))
            stack.enter_context(patch.object(tracker, "load_conversation_meta", return_value=({}, None)))
            stack.enter_context(patch.object(tracker, "get_agy_version", return_value="test"))
            stack.enter_context(patch.object(tracker, "parse_args", return_value=tracker.parse_args([])))
            stack.enter_context(patch("builtins.print"))
            run = stack.enter_context(patch.object(tracker.subprocess, "run"))
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps({"command": {"data": {"groups": [
                {"name": "Gemini", "buckets": buckets}]}}})
            tracker.refresh()
            rows = tracker.load_history()
            html = (folder / "report.html").read_text()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["quality"], "complete")
        self.assertEqual(rows[0]["alerts"], "")
        self.assertNotIn("Local history scan was incomplete", html)
        self.assertNotIn("Some local conversation records could not be read", html)
        self.assertNotIn("Local data missing or fewer calls", html)

    def test_payment_flags_cannot_publish(self):
        root = Path(__file__).resolve().parent
        for args in (["--paid-inr", "5"], ["--total-paid-inr=5"], ["--no-log"]):
            result = subprocess.run(["sh", str(root / "agy-watch"), "publish", *args],
                                    capture_output=True, text=True,
                                    env={**os.environ, "AGY_USAGE_DIR": str(root)})
            self.assertEqual(result.returncode, 2, args)
            self.assertIn("publish", result.stderr)

    def test_arguments_reject_abbreviations_and_bad_numbers(self):
        with self.assertRaises(SystemExit), patch("sys.stderr"):
            tracker.parse_args(["--paid", "5"])
        with self.assertRaises(SystemExit), patch("sys.stderr"):
            tracker.parse_args(["--paid-inr", "-1"])
        self.assertEqual(tracker.parse_args(["--total-paid-inr", "978"]).total_paid_inr, 978)
        self.assertTrue(tracker.parse_args(["--no-cache"]).no_cache)

    def test_incremental_scan_cache_hits_and_invalidates_on_edit(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            conv_dir = root / "conversations"
            conv_dir.mkdir()
            dbp = conv_dir / "chat1.db"
            con = sqlite3.connect(dbp)
            con.execute("CREATE TABLE steps (idx INT, step_type INT, status INT, metadata BLOB, error_details BLOB, step_payload BLOB)")
            con.execute("CREATE TABLE gen_metadata (idx INT, data BLOB)")
            u1 = bytes([8, 1318 & 0x7F | 0x80, 1318 >> 7, 16, 100, 24, 50])
            inner1 = b"\x22" + bytes([len(u1)]) + u1 + b"\xaa\x01\x04Test"
            top1 = b"\x0a" + bytes([len(inner1)]) + inner1
            con.execute("INSERT INTO gen_metadata VALUES (1, ?)", (top1,))
            con.commit()
            con.close()
            with patch.object(tracker, "AGY_DIR", str(root)), patch.object(records, "ROOT", root):
                calls1, n1, _ = tracker.scan_all_calls({}, use_cache=True, save_cache=True)
                self.assertEqual((len(calls1), n1), (1, 1))
                self.assertTrue((root / "archive" / "scan_cache.json").exists())
                # Second scan must hit cache without calling _scan_one_db
                with patch.object(tracker, "_scan_one_db", side_effect=AssertionError("should hit cache")):
                    calls2, n2, _ = tracker.scan_all_calls({}, use_cache=True, save_cache=True)
                self.assertEqual((len(calls2), n2), (1, 1))
                # An empty 0-byte WAL file created/touched by SQLite must still hit cache
                wal = Path(str(dbp) + "-wal")
                wal.write_bytes(b"")
                os.utime(wal, (wal.stat().st_atime + 60, wal.stat().st_mtime + 60))
                with patch.object(tracker, "_scan_one_db", side_effect=AssertionError("empty WAL should still hit cache")):
                    calls2b, n2b, _ = tracker.scan_all_calls({}, use_cache=True, save_cache=True)
                self.assertEqual((len(calls2b), n2b), (1, 1))
                # Resuming the old chat modifies DB size/mtime -> must rescan automatically
                con = sqlite3.connect(dbp)
                u2 = bytes([8, 1318 & 0x7F | 0x80, 1318 >> 7, 16, 120, 24, 60])
                inner2 = b"\x22" + bytes([len(u2)]) + u2 + b"\xaa\x01\x04Test"
                top2 = b"\x0a" + bytes([len(inner2)]) + inner2
                con.execute("INSERT INTO gen_metadata VALUES (2, ?)", (top2,))
                con.commit()
                con.close()
                calls3, _, _ = tracker.scan_all_calls({}, use_cache=True, save_cache=True)
                self.assertEqual(len(calls3), 2)

    def test_baseline_normalization_meta_error_and_unpriced_window_only(self):
        # 1. --baseline normalizes unpadded dates so lexicographical splits stay valid.
        self.assertEqual(tracker.parse_args(["--baseline", "2026-1-5"]).baseline, "2026-01-05")

        # 2. conversation_summaries.db failure returns sanitized exception type (no file path).
        with tempfile.TemporaryDirectory() as td, patch.object(tracker, "AGY_DIR", td):
            (Path(td) / "conversation_summaries.db").write_bytes(b"not sqlite" * 20)
            meta, err = tracker.load_conversation_meta()
        self.assertEqual(meta, {})
        self.assertEqual(err, "DatabaseError")
        self.assertNotIn(td, err)

        # 3. Historical unpriced calls (unchanged count) do NOT permanently block live cap checks.
        prev = dict(gemini_5h_reset="a", gemini_weekly_reset="b", gemini_5h_rem=1.0, gemini_weekly_rem=1.0,
                    lifetime_gemini_usd=0.0, lifetime_gemini_unpriced="2", quality="complete")
        cur_same = dict(prev, gemini_5h_rem=0.9, gemini_weekly_rem=0.975, lifetime_gemini_usd=3.0,
                        lifetime_gemini_unpriced="2")
        cur_new = dict(cur_same, lifetime_gemini_unpriced="3")
        _, alert_same, ver_same = tracker.detect_changes(prev, cur_same, quota={"ok": True})
        self.assertFalse(alert_same)
        self.assertIn("Gemini", ver_same)
        notes_new, _, ver_new = tracker.detect_changes(prev, cur_new, quota={"ok": True})
        self.assertNotIn("Gemini", ver_new)
        self.assertIn("Skipping Gemini", " ".join(notes_new))

    def test_negative_prev_spend_and_cache_version_key(self):
        # Negative prev_spend must not be silently replaced by cumulative window check.
        start = dict(timestamp_local="2026-12-20 10:00:00", gemini_5h_reset="a", gemini_weekly_reset="b",
                     gemini_5h_rem=1.0, gemini_weekly_rem=1.0, lifetime_gemini_usd=10.0, quality="complete")
        prev = dict(start, timestamp_local="2026-12-20 11:00:00", gemini_5h_rem=0.9, gemini_weekly_rem=0.975,
                    lifetime_gemini_usd=15.0)
        cur = dict(prev, timestamp_local="2026-12-20 12:00:00", gemini_5h_rem=0.89, gemini_weekly_rem=0.972,
                   lifetime_gemini_usd=13.3)
        notes, alert, _ = tracker.detect_changes(prev, cur, quota={"ok": True}, history=[start, prev])
        self.assertTrue(alert)
        self.assertTrue(any("combined readings" not in n for n in notes))
        # collect_steps=False cache key omits timezone offset.
        self.assertTrue(tracker._cache_version_key(False).endswith(":0:0"))
