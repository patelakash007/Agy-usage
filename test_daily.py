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
            path.write_text(header + "2026-12-03,2026-12-04, \n2026-12-05,2026-12-11,200\n")
            parsed_ws = daily.cycles(path)
            self.assertIsNone(parsed_ws[0][2])
            self.assertEqual(parsed_ws[1][2], 200.0)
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

    def test_connected_explanation(self):
        story = answers.model_story(
            {"Speed": 370, "Reasoning tokens": 182, "Message time": 33.58},
            {"Speed": 342, "Reasoning tokens": 205, "Message time": 33.94})
        self.assertIn("7.6% slower", story)
        self.assertIn("12.6% more reasoning tokens", story)
        self.assertIn("stayed about the same", story)
        self.assertIn("No earlier", answers.model_story({"Speed": None}, {"Speed": 112}))
        self.assertNotIn("slower", answers.model_story({"Speed": 100}, {"Speed": None}))

    def test_transition_day_is_only_in_calendar_and_lifetime(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "plans.csv"
            path.write_text("start,end,paid_inr,transition\n2026-12-01,2026-12-05,123,yes\n")
            d = self.build(plans=daily.cycles(path))
            self.assertTrue(d["calendar"])
            self.assertEqual(d["cycles"][0]["stats"]["calls"], 5)
            paid = d["cycles"][1]
            self.assertEqual(paid["stats"]["calls"], 3)
            self.assertEqual(paid["recorded_from"], date(2026, 12, 3))
            self.assertEqual(d["transitions"][0][1]["calls"], 2)
            self.assertIn("Transition day", answers.receipt(d, 85))
            self.assertIn("One plan recorded", answers.cycle_changes(d))

    def test_timed_plan_cutoff_splits_day_and_shows_gap(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "plans.csv"
            header = "start,end,paid_inr,transition\n"
            path.write_text(
                header
                + "2026-12-03,2026-12-04 03:00,550,no\n"
                + "2026-12-05,2026-12-11,489,no\n"
            )
            now = datetime(2026, 12, 5, 12).timestamp()
            calls = [
                call(datetime(2026, 12, 3, 10, 0).timestamp(), 1),
                call(datetime(2026, 12, 4, 2, 29).timestamp(), 2),
                call(datetime(2026, 12, 4, 11, 26).timestamp(), 3),
                call(datetime(2026, 12, 5, 0, 7).timestamp(), 4),
            ]
            data = dict(history_ok=True, profiles={calls[0]["model"]: {}}, active=Counter())
            direct = observations.prepare(calls, ())
            d = daily.build(calls, (), now, tracker.agg, tracker.CAPS, data, direct, daily.cycles(path))
            self.assertFalse(d["calendar"])
            newer, older = d["cycles"]
            self.assertEqual([newer["stats"]["calls"], older["stats"]["calls"]], [1, 2])
            self.assertEqual(older["end_time"], "03:00")
            self.assertEqual(len(d["gaps"]), 1)
            self.assertEqual(d["gaps"][0]["stats"]["calls"], 1)
            html = answers.receipt(d, 85)
            self.assertIn("04 Dec 2026 03:00", html)
            self.assertIn("Between plans", html)
            self.assertIn("1 calls", html)
            for bad in (
                "2026-12-03,2026-12-04 03:00,550,yes\n",
                "2026-12-04 03:00,2026-12-04 03:00,550,no\n",
                "2026-12-03,2026-12-04T03:00+05:30,550,no\n",
                "2026-12-03,2026-12-04 03:00,550,no\n2026-12-04 03:00,2026-12-05,489,no\n",
            ):
                path.write_text(header + bad)
                with self.assertRaises(ValueError):
                    daily.cycles(path)

    def test_compare_only_common_days_and_times(self):
        older = dict(start=date(2026, 11, 1), through=date(2026, 11, 29),
                     recorded_from=date(2026, 11, 4))
        newer = dict(start=date(2026, 12, 1), through=date(2026, 12, 5),
                     recorded_from=date(2026, 12, 1))
        old = self.now - 30*86400
        calls = [call(old+i, 0) for i in [-2*86400, -86400, 0, 1]] + self.calls
        steps = [dict(ts=t, kind=132, category="Read files", model=self.name) for t in (old, self.now)]
        result = daily.compare_plans(older, newer, calls, steps, self.now, tracker.agg)
        self.assertEqual((result["first"], result["last"], result["until"]), (4, 5, "12:00"))
        self.assertEqual([s["stats"]["calls"] for s in result["samples"]], [2, 4])
        text = answers.cycle_changes(dict(plan_count=2, comparisons=[result]))
        self.assertIn("Read files", text)
        self.assertNotIn("private-chat", text)
        older["recorded_from"] = date(2026, 11, 8)
        self.assertIsNone(daily.compare_plans(older, newer, calls, steps, self.now, tracker.agg))

    def test_daily_cost_explanation(self):
        text = answers.cost_story(dict(parts=[("Call count", -.2), ("Model mix", -1.5), ("Input size", 2)]))
        self.assertIn("Input size added $2.00", text)
        self.assertIn("mix of models cut $1.50", text)
        self.assertNotIn("number of calls", text)
        self.assertFalse(answers.cost_story(None))

    def test_publish_preview_is_separate_from_local_and_complete_demo(self):
        import os
        import shutil
        import subprocess
        # A disposable repository with a local bare remote exercises real shell paths.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "repo"
            root.mkdir()
            env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                       GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid",
                       GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
            def run(*args, check=True):
                return subprocess.run(args, cwd=root, env=env, check=check, capture_output=True, text=True)
            run("git", "init", "-b", "main")
            run("git", "init", "--bare", "../remote")
            run("git", "remote", "add", "origin", "../remote")
            shutil.copy(Path(__file__).with_name("agy-watch"), root)
            (root / "examples").mkdir()
            (root / "index.html").write_text("complete")
            (root / "report.html").write_text("private")
            (root / "check_usage.py").write_text(
                'import os, pathlib\nassert os.environ["AGY_PUBLIC_REPORT"] == "1"\n'
                'pathlib.Path(os.environ["AGY_PUBLIC_DIR"],"report.html").write_text('
                '\'<header class="hero"><span>Live quota incomplete</span></header>\')\n')
            run("git", "add", "index.html")
            run("git", "commit", "-m", "Seed")
            self.assertNotEqual(run("sh", "agy-watch", "publish", check=False).returncode, 0)
            self.assertFalse((root / "examples/preview.html").exists())
            run("sh", "agy-watch", "publish", "--baseline", "2026-12-25", "--preview-if-incomplete")
            self.assertIn("Partial quota", (root / "examples/preview.html").read_text())
            self.assertEqual((root / "index.html").read_text(), "complete")
            self.assertEqual((root / "report.html").read_text(), "private")
            self.assertEqual(run("git", "diff", "--name-only", "HEAD^", "HEAD").stdout.strip(),
                             "examples/preview.html")

    def test_publish_refuses_incomplete_local_scan(self):
        import os
        import shutil
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "repo"
            root.mkdir()
            env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                       GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid",
                       GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
            def run(*args, check=True):
                return subprocess.run(args, cwd=root, env=env, check=check, capture_output=True, text=True)
            run("git", "init", "-b", "main")
            run("git", "init", "--bare", "../remote")
            run("git", "remote", "add", "origin", "../remote")
            shutil.copy(Path(__file__).with_name("agy-watch"), root)
            (root / "examples").mkdir()
            (root / "index.html").write_text("complete")
            (root / "report.html").write_text("private")
            (root / "check_usage.py").write_text(
                'import os, pathlib\n'
                'pathlib.Path(os.environ["AGY_PUBLIC_DIR"],"report.html").write_text('
                '\'<header class="hero"><span>Local history scan was incomplete</span></header>\')\n')
            run("git", "add", "index.html")
            run("git", "commit", "-m", "Seed")
            result = run("sh", "agy-watch", "publish", check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Local history scan was incomplete", result.stderr)
            self.assertEqual((root / "index.html").read_text(), "complete")
            self.assertFalse((root / "examples/preview.html").exists())

    def test_github_activity_calendar_and_streaks(self):
        by_day = {
            "2026-12-22": dict(cost=0.0, calls=0),
            "2026-12-23": dict(cost=4.0, calls=50),
            "2026-12-24": dict(cost=12.0, calls=120),
            "2026-12-25": dict(cost=2.0, calls=20),
        }
        html = answers.rhythm(by_day, date(2026, 12, 25))
        self.assertIn("Activity calendar", html)
        self.assertIn("Dec 2026", html)
        self.assertIn("heat-dow", html)
        self.assertIn("heat-today", html)
        self.assertIn("3d", html)  # 3-day active streak Dec 23-25
        self.assertIn("heat-legend", html)
        import report_views as views
        self.assertEqual(views.metric("Calls / message", 2.5), "2.5")
        self.assertEqual(views.metric("Tools / message", 2.0), "2")
        css = (Path(__file__).resolve().parent / "style.css").read_text()
        self.assertIn(".heat-1{ background:light-dark(", css)
        self.assertNotIn("#theme-flip:checked ~ .page .heat-1", css)

    def test_plan_comparison_aligns_midday_start_and_rest_day_models(self):
        # 1. Mid-day start_time on newer plan clips Day 1 of older plan to the same clock time.
        now = datetime(2026, 12, 10, 18, 0).timestamp()
        older = dict(start=date(2026, 11, 10), through=date(2026, 12, 9),
                     recorded_from=date(2026, 11, 10), start_time="")
        newer = dict(start=date(2026, 12, 10), through=date(2026, 12, 10),
                     recorded_from=date(2026, 12, 10), start_time="10:00",
                     lo=datetime(2026, 12, 10, 10, 0).timestamp())
        calls = [
            call(datetime(2026, 11, 10, 8, 0).timestamp(), 1),   # before 10:00 -> excluded
            call(datetime(2026, 11, 10, 14, 0).timestamp(), 2),  # after 10:00 -> included
            call(datetime(2026, 12, 10, 14, 0).timestamp(), 3),  # after 10:00 -> included
        ]
        res = daily.compare_plans(older, newer, calls, [], now, tracker.agg)
        self.assertEqual([s["stats"]["calls"] for s in res["samples"]], [1, 1])

        # 2. Typical active day matches spikes/daily_stats when today_excluded=False.
        by_day = {
            "2026-12-23": dict(cost=10.0, calls=50),
            "2026-12-24": dict(cost=0.0, calls=0),
            "2026-12-25": dict(cost=20.0, calls=100),
        }
        self.assertIn("$10.00", answers.rhythm(by_day, date(2026, 12, 25), today_excluded=True))
        self.assertIn("$15.00", answers.rhythm(by_day, date(2026, 12, 25), today_excluded=False))

        # 3. Models tab shows "Today so far" without "— →" dashes when yesterday had 0 calls.
        rest_now = datetime(2026, 12, 5, 18, 0).timestamp()
        today_calls = [call(rest_now - 60, 1), call(rest_now, 2)]
        name = today_calls[0]["model"]
        data = dict(history_ok=True, profiles={name: dict(n=2, values={})}, active=Counter({name: 2}))
        direct = observations.prepare(today_calls, ())
        d = daily.build(today_calls, (), rest_now, tracker.agg, tracker.CAPS, data, direct)
        html = answers.profiles(d, data)
        self.assertIn("Today so far", html)
        self.assertNotIn("— →", html)

    def test_plan_end_time_symmetry_transition_gap_and_public_statement(self):
        # 1. Symmetric end_time cutoff in compare_plans (older expires at 03:00 on Day 2).
        import report_views as views
        older_start = date(2026, 12, 1)
        newer_start = date(2026, 12, 5)
        calls = [
            call(datetime(2026, 12, 1, 10, 0).timestamp(), 1),
            call(datetime(2026, 12, 2, 2, 0).timestamp(), 2),   # before 03:00 on older Day 2
            call(datetime(2026, 12, 5, 10, 0).timestamp(), 3),
            call(datetime(2026, 12, 6, 2, 0).timestamp(), 4),   # before 03:00 on newer Day 2
            call(datetime(2026, 12, 6, 18, 0).timestamp(), 5),  # AFTER 03:00 on newer Day 2 -> must be excluded
        ]
        for c in calls:
            c["values"] = observations.metrics(c)
        older = dict(start=older_start, end=date(2026, 12, 2), end_time="03:00",
                     through=date(2026, 12, 2), recorded_from=older_start,
                     lo=datetime(2026, 12, 1, 0, 0).timestamp(),
                     hi=datetime(2026, 12, 2, 3, 0).timestamp())
        newer = dict(start=newer_start, end=date(2026, 12, 8), end_time="",
                     through=date(2026, 12, 8), recorded_from=newer_start,
                     lo=datetime(2026, 12, 5, 0, 0).timestamp(),
                     hi=datetime(2026, 12, 8, 23, 59, 59).timestamp())
        cmp = daily.compare_plans(older, newer, calls, [], datetime(2026, 12, 9, 12, 0).timestamp(), tracker.agg)
        self.assertEqual(cmp["samples"][0]["stats"]["calls"], 2)
        self.assertEqual(cmp["samples"][1]["stats"]["calls"], 2)
        self.assertEqual(cmp["until"], "03:00")

        # 2. Transition day is not included in a subsequent between-plans gap label.
        plans = [
            (datetime(2026, 11, 1, 0, 0), datetime(2026, 12, 1, 23, 59, 59), 500.0, True, False, False),
            (datetime(2026, 12, 4, 0, 0), datetime(2026, 12, 31, 23, 59, 59), 500.0, False, False, False),
        ]
        gap_calls = [
            call(datetime(2026, 12, 1, 12, 0).timestamp(), 10),  # transition day
            call(datetime(2026, 12, 2, 12, 0).timestamp(), 11),  # free gap day
            call(datetime(2026, 12, 5, 12, 0).timestamp(), 12),  # newer plan
        ]
        data = dict(history_ok=True, profiles={}, active=Counter())
        d = daily.build(gap_calls, (), datetime(2026, 12, 6, 12, 0).timestamp(),
                        tracker.agg, tracker.CAPS, data, observations.prepare(gap_calls, ()), plans)
        self.assertEqual(len(d["gaps"]), 1)
        self.assertEqual(d["gaps"][0]["start"], date(2026, 12, 2))
        self.assertEqual(d["gaps"][0]["end"], date(2026, 12, 3))

        # 3. INR difference formats sign before rupee symbol; public statement hides rupee hint.
        rec_html = answers.receipt(d, 85)
        self.assertNotIn("₹+", rec_html)
        self.assertNotIn("₹-", rec_html)
        pub_stmt = views.statement(tracker.agg(gap_calls), None, 85, 20.0, {}, public=True)
        self.assertNotIn("per rupee", pub_stmt)
        priv_stmt = views.statement(tracker.agg(gap_calls), None, 85, 20.0, {}, public=False)
        self.assertIn("per rupee", priv_stmt)

        # 4. Sparse by_day still computes accurate streaks & quiet days in rhythm().
        sparse = {
            "2026-12-01": dict(cost=5.0, calls=10),
            "2026-12-04": dict(cost=4.0, calls=8),
            "2026-12-05": dict(cost=3.0, calls=6),
        }
        rh = answers.rhythm(sparse, date(2026, 12, 5), today_excluded=False)
        self.assertIn("2d", rh)
        self.assertIn("3", rh)  # 3 active days, 2 quiet days (Dec 2 & 3)
