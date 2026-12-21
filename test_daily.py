"""Synthetic phone readings. No live calls or personal records."""
import json
import tempfile
import unittest
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

import answers
import check_usage as tracker
import daily
import insights
import observations
import records
from test_observations import call


class DailyTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 5, 12).timestamp()
        self.calls = [call(self.now + dt, i) for i, dt in enumerate(
            [-2*86400, -86401, -86399, -12*3600, 0, 1])]
        self.name = self.calls[0]["model"]
        self.data = dict(history_ok=True, profiles={self.name: {}}, active=Counter())

    def build(self, events=(), plans=()):
        direct = observations.prepare(self.calls, events)
        return daily.build(self.calls, events, self.now, tracker.agg, tracker.CAPS, self.data, direct, plans)

    def test_equal_cutoff_midnight_and_missing_days(self):
        report = self.build()
        self.assertEqual(report["previous"]["calls"], 1)
        self.assertEqual(report["profiles"][self.name]["samples"], [1, 2])
        self.assertEqual(report["cycles"][0]["stats"]["calls"], 5)
        self.assertTrue(report["calendar"])
        self.data["history_ok"] = False
        result = self.build()
        self.assertIsNone(result["previous"])
        self.assertFalse(result["profiles"][self.name]["pace"])
        self.assertFalse(result["profiles"][self.name]["comparison"])

    def test_tool_mix_and_isolation(self):
        steps = [dict(kind=132, category=k, model=self.name, run=None, sub=False, ts=self.now,
                      failed=False, state=3) for k in ("Read files", "Terminal", "Edit files",
                                                       "Write files", "Plugins")]
        steps += [dict(steps[0], model=None), dict(steps[0], model="Different model")]
        p = self.build(steps)["profiles"][self.name]
        self.assertEqual(list(p["mix"].values()), [1, 1, 2, 1])
        self.assertNotIn("private-chat", str(p))

    def test_billing_dates_and_no_double_counting(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "plans.csv"
            header = "start,end,paid_inr\n"
            path.write_text(header + "2026-12-03,2026-12-04,100\n2026-12-05,2026-12-11,200\n")
            result = self.build(plans=daily.cycles(path))
            new, old = result["cycles"]
            self.assertEqual([new["stats"]["calls"], old["stats"]["calls"]], [2, 3])
            self.assertEqual(new["potential"]["gemini"], tracker.CAPS["gemini_weekly"])
            self.assertIn("₹200.00", answers.receipt(result, 85))
            for bad in ("2026-12-05,2026-12-04,1", "2026-12-03,2026-12-04,nan",
                        "2026-12-03,2026-12-05,\n2026-12-05,2026-12-10,"):
                path.write_text(header + bad)
                with self.assertRaises(ValueError):
                    daily.cycles(path)

    def test_partial_meters_never_make_a_complete_reading(self):
        reset = datetime.fromtimestamp(self.now + 86400).isoformat()
        buckets = [{"id": "gemini-weekly", "remaining_fraction": .125, "reset_time": reset}]
        with patch.object(tracker.subprocess, "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps({"command": {"data": {"groups": [
                {"name": "Gemini", "buckets": buckets}]}}})
            q = tracker.get_live_quota()
        self.assertFalse(q["ok"])
        self.assertEqual(q["reason"], "partial")
        self.assertEqual(records.verdict(q, True, [], [], tracker.CAPS)[1], "Live quota incomplete")
        live = tracker._build_live_quota(q, self.now)
        windows = insights.quota_windows(self.now, live, [])
        self.assertNotIn("start", windows["gemini", "5h"])
        self.assertEqual(windows["gemini", "weekly"]["left"], .125)
        result = answers.quotas(insights.quota_forecast(live, tracker.CAPS, self.now), [], True)
        self.assertIn("87.5% used", result)
        self.assertNotIn("$", result)

    def test_both_forecasts_and_reset_boundaries(self):
        pool = dict(pool="gemini", name="Gemini", rem_5h=.1, rem_weekly=.8,
                    reset_5h_iso=datetime.fromtimestamp(self.now + 3*3600).isoformat(),
                    reset_weekly_iso=datetime.fromtimestamp(self.now + 2*86400).isoformat())
        forecast = insights.quota_forecast(dict(ok=True, pools=[pool]), tracker.CAPS, self.now)
        html = answers.quotas(forecast, [])
        self.assertIn("$27.00 / $30.00", html)
        self.assertIn("$24.00 / $120.00", html)
        self.assertIn("burst pace", html)
        self.assertIn("on track", html)
        calls = [call(self.now - 18000, 1), call(self.now, 2)]
        result = daily.pace(calls, calls, date(2026, 12, 6), tracker.CAPS)
        self.assertAlmostEqual(result["burst"], calls[0]["cost"]/tracker.CAPS["gemini_5h"])

    def test_missing_output_is_not_concise(self):
        self.calls[0]["split_known"] = False
        self.assertIsNone(observations.metrics(self.calls[0])["Reply tokens"])

    def test_full_preview_and_public_privacy(self):
        import os
        import time
        from contextlib import ExitStack
        now = time.time()
        buckets = [dict(id=k.replace("_", "-"), remaining_fraction=.41,
                        reset_time=datetime.fromtimestamp(now + (7200 if "5h" in k else 86400)).isoformat())
                   for k in tracker.CAPS]
        with ExitStack() as stack:
            folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            stack.enter_context(patch.object(records, "ROOT", folder))
            stack.enter_context(patch.object(tracker, "AGY_DIR", str(folder)))
            stack.enter_context(patch.object(tracker, "REPORT_HTML", str(folder / "report.html")))
            stack.enter_context(patch.object(tracker, "load_history", return_value=[]))
            stack.enter_context(patch.object(tracker, "load_conversation_meta", return_value=({}, None)))
            stack.enter_context(patch.object(tracker, "get_agy_version", return_value="test"))
            stack.enter_context(patch.object(tracker, "parse_args", return_value=tracker.parse_args(["--no-log"])))
            stack.enter_context(patch("builtins.print"))
            run = stack.enter_context(patch.object(tracker.subprocess, "run"))
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps({"command": {"data": {"groups": [
                {"name": "Gemini", "buckets": buckets}]}}})
            diag = tracker.scan_all_calls({}, now, {})[2]
            calls = [call(now-i*7200, i) for i in range(40)]
            stack.enter_context(patch.object(tracker, "scan_all_calls", return_value=(calls, 1, diag)))
            (folder / "plans.csv").write_text(f"start,end,paid_inr\n{date.today()},{date.today()},437.25\n")
            for public in ("", "1"):
                with patch.dict(os.environ, AGY_PUBLIC_REPORT=public):
                    tracker.refresh()
                html = (folder / "report.html").read_text()
                self.assertEqual("₹437.25" in html, not public)
                self.assertEqual('name="private-report"' in html, not public)
                self.assertIn("Daily medians", html)
                self.assertIn("Safe weekly pace", html)
                self.assertIn("usage-plan", html)
                self.assertNotIn("private-chat", html)
                self.assertFalse((folder / "archive").exists())
