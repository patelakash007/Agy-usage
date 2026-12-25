import json
from datetime import datetime, timezone
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import insights
import dashboard
import records
import check_usage as tracker


class RecordsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(records, "ROOT", self.root))

    def rows(self):
        with (self.root / "daily_history.csv").open() as f:
            return list(csv.DictReader(f))

    def test_ten_day_gap(self):
        usage = {"calls": 1, "total": 30, "cost": .15}
        records.daily({"2026-12-01": usage}, "2026-12-01 10:00:00", "v1")
        records.daily({"2026-12-08": usage}, "2026-12-11 10:00:00", "v2")
        rows = self.rows()
        self.assertEqual(len(rows), 11)
        self.assertEqual([int(r["calls"]) for r in rows], [1]+[0]*6+[1]+[0]*3)
        self.assertEqual(rows[0]["rate_id"], "v1")
        self.assertFalse((self.root / "history.csv").exists())

    def test_preserve_prices_and_revisions(self):
        day = "2026-12-01"
        for version, count, cost in (("a",1,1), ("b",1,3), ("c",2,6)):
            records.daily({day: dict(calls=count, total=count, cost=cost)}, day+" 01:00:00", version)
            if version == "b":
                self.assertEqual(float(self.rows()[0]["cost"]), 1)
        self.assertEqual(len(self.rows()), 1)
        self.assertEqual(self.rows()[0]["calls"], "2")
        self.assertEqual(len(list(self.root.rglob("*.json"))), 1)

    def test_daily_history_updates_changed_token_split(self):
        day = "2026-12-01"
        records.daily({day: dict(calls=1, fresh_in=100, cache_read=100, out=100,
                                 thinking=20, visible=80, total=300, cache_hit_pct=50,
                                 cost=.00111, gemini_cost=.00111, cache_saved=.00009)},
                      day+" 01:00:00", "a")
        records.daily({day: dict(calls=1, fresh_in=120, cache_read=100, out=80,
                                 thinking=20, visible=60, total=300, cache_hit_pct=100*100/220,
                                 cost=.00093, gemini_cost=.00093, cache_saved=.00009)},
                      day+" 02:00:00", "b")
        row, = self.rows()
        self.assertEqual((row["fresh_in"], row["cache_read"], row["out"], row["visible"]),
                         ("120", "100", "80", "60"))
        self.assertEqual(row["cache_hit_pct"], f"{100*100/220:.8f}")
        self.assertEqual(row["cost"], "0.00093000")
        self.assertEqual(len(list(self.root.rglob("*.json"))), 1)

    def test_daily_history_handles_older_schema(self):
        day = "2026-12-01"
        old_row = dict(day=day, recorded=day+" 00:00:00", rate_id="old", calls="1",
                       fresh_in="10", cache_read="0", out="5", thinking="0", visible="5",
                       cache_hit_pct="0.00000000", cost="0.10000000",
                       gemini_cost="0.10000000", **{"3p_cost": "0.00000000", "cache_saved": "0.00000000"})
        records.save_csv(self.root/"daily_history.csv", [old_row])
        records.daily({day: dict(calls=1, total=15, fresh_in=10, cache_read=0, out=5,
                                 thinking=0, visible=5, cost=.1, gemini_cost=.1)},
                      day+" 01:00:00", "new")
        row, = self.rows()
        self.assertEqual(row["total"], "15")
        self.assertEqual(row["cost"], "0.10000000")

    def test_caps_and_exclusions(self):
        a = dict(timestamp_local="a", gemini_5h_reset="same", gemini_weekly_reset="same",
                 gemini_5h_rem=1, gemini_weekly_rem=1, lifetime_gemini_usd=20, rate_id="a")
        b = dict(a, timestamp_local="b", gemini_5h_rem=.9, gemini_weekly_rem=.975,
                 lifetime_gemini_usd=23)
        p, = records.comparisons([a, b])
        self.assertEqual((p["cap_5h"],p["cap_weekly"]), (30,120))
        for change in (dict(rate_id="b"),dict(quality="partial"),dict(gemini_5h_reset="new"),
                       dict(gemini_weekly_rem=1),dict(gemini_5h_rem=0),dict(lifetime_gemini_usd=10)):
            self.assertFalse(list(records.comparisons([a, dict(b, **change)])))
        self.assertIn("Waiting", records.trend_html([p], tracker.CAPS))

    def test_findings_keep_notes(self):
        f = self.root / "FINDINGS.md"
        f.write_text("My experiments")
        quota = dict.fromkeys(tracker.CAPS)
        for stamp in ("old", "new"):
            records.findings(stamp, "1", quota, tracker.agg([]), [], "today", [], [], [], "v", tracker.CAPS)
        self.assertEqual(f.read_text().count("My experiments"), 1)
        self.assertIn("Updated new", f.read_text())
        self.assertNotIn("Updated old", f.read_text())

    def test_public_findings_excludes_private_notes_and_fails_closed(self):
        private = "# Summary\nGenerated values\n<!-- end automatic summary -->\nPersonal note\n"
        self.assertEqual(records.public_findings(private),
                         "# Summary\nGenerated values\n<!-- end automatic summary -->\n")
        with self.assertRaises(ValueError):
            records.public_findings("Unmarked private notes")

    def test_public_csv_allows_only_aggregate_columns(self):
        path = self.root / "history.csv"
        path.write_text(
            "timestamp_local,notes,scope,model_ids,lifetime_calls\n"
            "today,private note,secret-workspace,model-a,3\n"
        )
        text = records.public_csv(path)
        self.assertEqual(text, "timestamp_local,model_ids,lifetime_calls\n"
                               "today,model-a,3\n")

    def test_unknown_price_blocks_limit_comparison(self):
        before = dict(timestamp_local="a", gemini_5h_reset="same",
                      gemini_weekly_reset="same", gemini_5h_rem=1,
                      gemini_weekly_rem=1, lifetime_gemini_usd=20,
                      lifetime_gemini_unpriced=0, rate_id="a")
        after = dict(before, timestamp_local="b", gemini_5h_rem=.9,
                     gemini_weekly_rem=.975, lifetime_gemini_usd=23,
                     lifetime_gemini_unpriced=1)
        self.assertFalse(list(records.comparisons([before, after])))

    def test_limit_chart_does_not_claim_a_cause_for_nonmatches(self):
        point = dict(pool="gemini", rate_id="r", cap_5h=20, cap_weekly=80,
                     ratio=4, end="2026-12-20 12:00")
        html = records.trend_html([point, dict(point, end="2026-12-21 12:00")], tracker.CAPS)
        self.assertIn("non-matches can reflect meter lag, off-device use, or a limit change", html)
        self.assertNotIn("meter lag explains most non-matches", html)


class AnalysisTests(unittest.TestCase):
    def call(self, ts=0, cid="a", name="Gemini 4 Neon (Medium)", fresh=100, cached=900):
        rec = tracker._build_call_record(ts,cid,False,name,"",{2:fresh,5:cached,3:100,9:40,10:60},100000)
        rec["timed"] = True
        return rec

    def test_weekly_cost_bridge_reconciles_volume_model_mix_and_input(self):
        old = self.call(fresh=200, cached=800)
        new = self.call(fresh=100, cached=1900)
        other = self.call(name="Gemini 4 Hydrogen")
        before, after = [old] * 10, [new] * 12 + [other] * 3
        result = insights.weekly_cost_bridge(before, after, tracker.agg)
        parts = dict(result["parts"])
        self.assertAlmostEqual(parts["Call count"], 5 * old["cost"])
        self.assertAlmostEqual(parts["Model mix"], 3 * (other["cost"] - old["cost"]))
        self.assertAlmostEqual(parts["Input size"], 12 * (old["cost_fresh"] + old["cost_cache"]))
        self.assertAlmostEqual(parts["Cache reuse"], -12 * 300 * (3 - .15) / 1e6)
        self.assertAlmostEqual(sum(parts.values()), result["delta"])
        reverse = insights.weekly_cost_bridge(after, before, tracker.agg)
        self.assertAlmostEqual(reverse["delta"], -result["delta"])
        self.assertAlmostEqual(sum(v for _, v in reverse["parts"]), reverse["delta"])
        self.assertIn("Cache reuse", dashboard.weekly_cost_chart(result))

    def test_weekly_cost_bridge_guards_and_output_only(self):
        old = self.call(fresh=0, cached=0)
        new = tracker._build_call_record(1, "private", False, old["model"], "",
                                         {2: 1000, 3: 500, 9: 200, 10: 300})
        new["timed"] = True
        result = insights.weekly_cost_bridge([old] * 10, [new] * 10, tracker.agg)
        parts = dict(result["parts"])
        self.assertEqual(parts["Cache reuse"], 0)
        self.assertGreater(parts["Thinking"], 0)
        self.assertGreater(parts["Replies"], 0)
        self.assertAlmostEqual(sum(parts.values()), result["delta"])
        for bad in ([new] * 9, [dict(new, timed=False)] * 10,
                    [dict(new, known_price=False)] * 10, [dict(new, cost=123)] * 10):
            self.assertIsNone(insights.weekly_cost_bridge([old] * 10, bad, tracker.agg))
        self.assertEqual(dashboard.weekly_cost_chart(None), "")

    def test_context_cost_breakdown_with_small_and_unknown_samples(self):
        short = self.call(fresh=2000, cached=1000)
        long = self.call(fresh=2500, cached=197500)
        group = [short] * 10 + [long] * 3 + [dict(long, known_price=False)]
        comparisons = insights.allowance_comparisons(group, [], [], False, tracker.agg, tracker.CAPS)
        first, last = comparisons[0]["context"]
        self.assertEqual((first["calls"], last["calls"]), (10, 3))
        self.assertEqual(last["key"], "marathon")
        self.assertAlmostEqual(last["fresh_cost"] + last["cache_cost"] + last["output_cost"], last["cost"])

    def test_switch_cost_skips_undated_or_simultaneous_followups(self):
        a = self.call(ts=1)
        b = self.call(ts=2, name="Gemini 4 Hydrogen", cached=0)
        for second in (dict(b, timed=False), dict(b, ts=1)):
            stats = insights.switch_impact_stats([a, second], tracker.agg)
            self.assertEqual(stats["switch_count"], 0)
            self.assertEqual(stats["est_extra_usd"], 0)
        self.assertGreater(insights.switch_impact_stats([a, b], tracker.agg)["est_extra_usd"], 0)

    def test_burst_risk_stays_visible_with_healthy_week(self):
        live = dict(ok=True, pools=[dict(name="Gemini", pool="gemini", rem_5h=.1,
                                         rem_weekly=.9, reset_5h_iso="1970-01-01T04:00:00Z",
                                         reset_weekly_iso="1970-01-05T00:00:00Z")])
        fc = insights.quota_forecast(live, tracker.CAPS, 0)
        self.assertEqual(fc["headline"]["wk_status"], "on_track")
        self.assertEqual(fc["headline"]["s5_status"], "at_risk")
        brief = insights.overview_brief(None, None, None, None, None, None, [], tracker.agg([]))
        self.assertIn("Refresh when connected", brief["actions"][0])

    def test_midnight_and_independent_quota_boundaries(self):
        start = datetime(2026, 12, 20).timestamp()
        now = start + 3600
        iso = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat()
        live = dict(ok=True, pools=[
            dict(pool="gemini", rem_5h=.6, reset_5h_iso=iso(now+17990),
                 rem_weekly=.7, reset_weekly_iso=iso(start-1+insights.WEEK)),
            dict(pool="3p", rem_5h=.8, reset_5h_iso=iso(now+17995), rem_weekly=1)])
        calls = [self.call(t) for t in (start-2, start-1, start, now-11, now-10, now, now+1)]
        calls += [dict(self.call(now), timed=False), dict(self.call(now-10), pool="3p")]
        result = insights.usage_periods(calls, now, live, [], tracker.agg, tracker.CAPS)[0]
        self.assertEqual(result["day"]["calls"], 5)
        self.assertEqual(result["lifetime"]["calls"], 9)
        gem, other = result["pools"]
        self.assertEqual(gem["5h"]["stats"]["calls"], 2)
        self.assertEqual(gem["weekly"]["stats"]["calls"], 5)
        self.assertEqual(other["5h"]["stats"]["calls"], 0)
        self.assertTrue(other["weekly"]["idle"])
        self.assertNotIn("stats", other["weekly"])
        self.assertEqual(insights.usage_periods(calls, start, None, [], tracker.agg, tracker.CAPS)[0]["day"]["calls"], 1)

    def test_no_rolling_fallback(self):
        for reset in ("", "invalid", "1970-01-01T00:01:00Z", "1970-01-02T00:00:00Z"):
            for ok in (True, False):
                live = dict(ok=ok, pools=[dict(pool="gemini", rem_5h=.3, reset_5h_iso=reset)])
                result = insights.usage_periods([self.call(60)], 60, live, [], tracker.agg, tracker.CAPS)[0]
                self.assertNotIn("stats", result["pools"][0]["5h"])
                self.assertIn("No usable reset time", dashboard.period_card(result))

    def test_weekly_matches_same_elapsed_time_and_pauses_on_partial_history(self):
        start = 2 * insights.WEEK
        now = start + 10
        iso = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat()
        calls = [self.call(t) for t in range(12)] + [self.call(start+t, fresh=2000) for t in range(11)]
        live = dict(ok=True, pools=[dict(pool="gemini", name="Gemini", rem_weekly=.9,
                                        reset_weekly_iso=iso(start+insights.WEEK))])
        history = [dict(timestamp_local=iso(20), gemini_weekly_reset=iso(insights.WEEK))]
        for ok in (True, False):
            analysis = insights.analyze(calls, {}, [], now, tracker.agg, tracker.CAPS,
                                        20, None, 85, history_ok=ok, live_quota=live, history=history)
            self.assertEqual(bool(analysis["comparisons"]), ok)
            self.assertEqual(analysis["week_viz"]["complete"], ok)
            if ok:
                pool = analysis["week_explain"]["pools"][0]
                self.assertTrue(pool["bridge"])
                self.assertEqual(pool["prior"]["calls"], 11)
                self.assertEqual(pool["recent"]["calls"], 11)

    def test_capacity_uses_separate_pool_budgets_and_single_model_chats(self):
        calls = [self.call(cid=f"private-{n // 2}") for n in range(10)]
        others = [self.call(name="Claude Opus 5.5", cid="other") for _ in range(12)]
        pools = insights.allowance_comparisons(calls + others, [], [], False, tracker.agg, tracker.CAPS)
        self.assertEqual([p["pool"] for p in pools], ["gemini", "3p"])
        for pool, sample in zip(pools, (calls, others)):
            key = pool["pool"]
            short, week = tracker.CAPS[key + "_5h"], tracker.CAPS[key + "_weekly"]
            self.assertEqual(len(pool["mix"]["windows"]), 2)
            for w, budget in zip(pool["mix"]["windows"], (short, week)):
                self.assertAlmostEqual(w["calls"], budget / sample[0]["cost"])
                self.assertAlmostEqual(w["tokens"], w["calls"] * sample[0]["total"])
        self.assertAlmostEqual(pools[0]["models"][0]["windows"][1]["chats"],
                               tracker.CAPS["gemini_weekly"] / (2 * calls[0]["cost"]))
        self.assertIsNone(pools[1]["models"][0]["windows"][0]["chats"])
        self.assertNotIn("private-", str(pools))

    def test_comparison_guards_and_helpers(self):
        calls = [dict(self.call(cid=f"run-{n // 2}"), is_sub=n >= 4) for n in range(10)]
        pool, = insights.allowance_comparisons(calls, [], calls, False, tracker.agg, tracker.CAPS)
        self.assertNotIn("efficiency", pool)
        self.assertEqual(pool["models"][0]["helpers"], 6)
        self.assertIsNone(pool["models"][0]["windows"][0]["chats"])
        split = insights.subagent_split_data(calls)
        self.assertEqual(split["sub_usage"], dict(tokens=6600, hit=90))
        for group in (calls[:9], [dict(c, known_price=False) for c in calls], []):
            pools = insights.allowance_comparisons(group, group, group, True, tracker.agg, tracker.CAPS)
            self.assertFalse(any("efficiency" in p for p in pools))
        self.assertFalse(insights.allowance_comparisons(calls, [], [], False, tracker.agg, {}))

    def test_constant_allowance_and_current_cache_only_without_overlap(self):
        old = [self.call(fresh=1000, cached=0) for _ in range(10)]
        new = [self.call() for _ in range(20)]
        pool, = insights.allowance_comparisons(old + new, old, new, True, tracker.agg, tracker.CAPS)
        self.assertAlmostEqual(pool["efficiency"]["call_change"], old[0]["cost"] / new[0]["cost"] - 1)
        self.assertEqual(pool["cache"]["overlap"], 0)
        stability = records.limit_stability([], tracker.CAPS)
        self.assertEqual(stability[0]["status"], "Needs more checks")

    def test_overview_equal_windows_and_quiet_days(self):
        now = 2 * insights.WEEK
        calls = [dict(self.call(t), cost=v) for t, v in
                 [(0, 50), (insights.WEEK, 2), (insights.WEEK + 1, 3),
                  (now - insights.DAY, 4), (now, 5), (now + 1, 100)]]
        prior, recent, *_ = insights.weekly(calls, now, tracker.agg)
        week = insights.overview_week(calls, prior, recent, now, tracker.CAPS, tracker.agg)
        self.assertEqual([d[1] for d in week["days"]], [3, 0, 0, 0, 0, 4, 5])
        self.assertEqual([d[2] for d in week["days"]], [0]*6+[2])
        self.assertEqual(week["totals"]["cost"], 12)
        self.assertEqual(week["pools"][0]["burst"], 5)

    def test_overview_missing_or_incomplete_history(self):
        calls = [self.call(1), dict(self.call(2), timed=False), dict(self.call(3), known_price=False)]
        week = insights.overview_week(calls, [], calls, 4, tracker.CAPS, tracker.agg)
        self.assertEqual(week["excluded"], 2)
        self.assertEqual(week["pools"][0]["cost"], calls[0]["cost"])
        self.assertFalse(week["days"])

    def test_overview_pool_and_chat_comparisons(self):
        prior = [dict(self.call(insights.WEEK, "unchanged"), cost=10)]
        recent = [dict(self.call(insights.WEEK+1, "unchanged"), cost=7),
                  dict(self.call(insights.WEEK+2, "secret-chat"), cost=10),
                  dict(self.call(insights.WEEK+3, "helper"), pool="3p", cost=2, is_sub=True)]
        week = insights.overview_week([self.call(0)]+prior+recent, prior, recent,
                                      2*insights.WEEK, tracker.CAPS, tracker.agg)
        self.assertEqual([p["cost"] for p in week["pools"]], [2, 17])
        wk = insights.weekly_summary([self.call(0)]+prior+recent, 2*insights.WEEK, tracker.agg, prior, recent, True)
        text = dashboard.weekly_visual(wk)
        self.assertIn("Without one chat, usage fell", text)
        self.assertNotIn("secret-chat", text)

    def test_overview_warning_is_visible_when_collapsed(self):
        view = dashboard.overview("banner-warn", "Offline", "Missing readings", "<li>Note</li>")
        self.assertIn("Missing readings", view)
        self.assertIn("<li>Note</li>", view)
        self.assertEqual(view.count("<details"), 0)

    def test_peak_boundaries_and_unknown_times(self):
        calls = [dict(self.call(t), cost=cost) for t, cost in
                 [(1, 10), (18000, 3), (18001, 5), (insights.WEEK+1, 7)]]
        calls += [dict(self.call(insights.WEEK+2), cost=200, timed=False),
                  dict(self.call(insights.WEEK+3), cost=200, known_price=False)]
        peaks = insights.usage_peaks(calls, tracker.CAPS)
        self.assertEqual([r["cost"] for r in peaks], [13, 18])

    def test_chat_span_is_separate_from_peak(self):
        cs = [dict(self.call(t, "private"), cost=15) for t in (100, 18100, 18101)]
        top = insights.top_chats_data(cs, tracker.CAPS)
        r = top["rows"][0]
        self.assertEqual((r["span"], r["peak"], r["cost"]), (18001, 30, 45))
        self.assertNotIn("private", str(top))

    def test_one_chat_across_both_weeks(self):
        prior = [dict(self.call(1, "private"), cost=2), dict(self.call(2, "others"), cost=8)]
        recent = [dict(self.call(insights.WEEK+1, "private"), cost=12),
                  dict(self.call(insights.WEEK+2, "others"), cost=1),
                  dict(self.call(insights.WEEK+3, "sub"), cost=3, is_sub=True)]
        week = insights.weekly_summary(prior+recent, 2*insights.WEEK, tracker.agg, prior, recent, True)
        self.assertEqual(week["pools"][0]["impact"], dict(before=2, after=12, rest_before=8, rest_after=4))
        text = dashboard.weekly_visual(week)
        self.assertIn("Without one chat, usage fell", text)
        self.assertNotIn("private", text)
        self.assertIsNone(insights.chat_contribution(prior, prior, 10, 10))
        self.assertIsNone(insights.chat_contribution(prior, recent[-1:], 10, 12))

    def test_weekly_model_timing_and_tool_samples(self):
        base = dict(self.call(100), ttft_s=2, gen_s=1)
        name = base["model"]
        stats = {"by_model": {name: {"prior": dict(turns=10, tools=15), "recent": dict(turns=20)}}}
        def compare(n):
            changes, _ = insights.model_tables(tracker.agg, [base]*n, [dict(base, gen_s=2)]*10,
                                                True, [(name, {})], stats)
            return changes
        ch = compare(10)
        self.assertEqual(ch[0][1]["speed"], 100.0)
        self.assertEqual(ch[0][2]["speed"], 50.0)
        self.assertEqual(ch[0][1]["tools"], 1.5)
        self.assertEqual(ch[0][2]["tools"], 0.0)
        self.assertIsNone(compare(9)[0][1]["speed"])

    def test_weekly_step_buckets(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp, patch.object(tracker, "AGY_DIR", tmp):
            folder = Path(tmp) / "conversations"
            folder.mkdir()
            db = sqlite3.connect(folder / "demo.db")
            db.executescript("""
                CREATE TABLE steps(idx INTEGER, step_type INTEGER, error_details BLOB, metadata BLOB);
                CREATE TABLE gen_metadata(idx INTEGER, data BLOB);
            """)
            now = 1700000000
            for i, age in enumerate((0, insights.WEEK-1, insights.WEEK, 2*insights.WEEK, -1)):
                t = now-age
                # Step field 1 is a timestamp, field 11 is model enum 1.
                ts = bytes([128 | ((t >> n) & 127) for n in (0, 7, 14, 21)] + [t >> 28])
                meta = b"\x0a\x06\x08" + ts + b"\x58\x01"
                db.execute("INSERT INTO steps VALUES(?,?,NULL,?)", (i, 132 if i==1 else 15, meta))
            db.commit()
            db.close()
            windows = {("gemini", "weekly"): dict(start=now-insights.WEEK+1,
                        old_start=now-2*insights.WEEK+1, old_stop=now-insights.WEEK)}
            _, _, diag = tracker.scan_all_calls({}, now, windows)
            data = diag["step_stats"]["by_model"]["Model #1"]
            self.assertEqual(data["recent"], {"turns": 1, "tools": 1})
            self.assertEqual(data["prior"], {"turns": 1})
            self.assertEqual(data["turns"], 4)

    def test_cache_reuse_is_bounded_by_previous_input(self):
        cs = [self.call(1), self.call(2, name="Gemini 4 Neon (High)", fresh=3000, cached=400),
              self.call(3, cid="new", fresh=5000, cached=0)]
        up = insights.cache_upside_data(cs, tracker.agg(cs))
        self.assertEqual(up["overlap"], 600)
        self.assertAlmostEqual(up["overlap_value"], 600 * 2.85 / 1e6)
        self.assertLessEqual(up["overlap_hit"], 100)

    def test_limit_summary_uses_current_rate(self):
        sample = dict(pool="gemini", end="2026-12-01 11:00", rate_id="new", cap_5h=30, cap_weekly=120, ratio=4)
        odd = dict(sample, cap_5h=15, cap_weekly=60)
        points = [dict(odd, rate_id="old"), sample, sample, odd]
        view = records.trend_html(points, tracker.CAPS, "new")
        self.assertIn("2 of 3 checks matched", view)
        self.assertIn("Typical $30.00", view)
        self.assertIn("No consistent shift", view)
        self.assertIn("2 consecutive", records.trend_html(points+[odd], tracker.CAPS, "new"))
        self.assertNotIn("Typical", records.trend_html(points, tracker.CAPS, "future"))

    def test_speed_tile_uses_qualified_count(self):
        c = dict(self.call(1), ttft_s=1, gen_s=2)
        sp = insights.speed_stats([c, c, dict(c, gen_s=None)])
        self.assertEqual(sp["n_speed"], 2)
        self.assertEqual(sp["n_calls"], 3)

    def test_cost_explanation_reconciles(self):
        old = tracker.agg([self.call()])
        new = tracker.agg([self.call(fresh=500),self.call(cached=0)])
        parts = dict(insights.drivers(old,new))
        self.assertAlmostEqual(sum(parts.values()),new["cost"]-old["cost"])
        self.assertAlmostEqual(parts["call volume"],old["cost"])
        self.assertAlmostEqual(parts["thinking per call"],0)

    def test_cache_improvement_keeps_output_and_uses_each_call_price(self):
        calls = [self.call(1), self.call(2, fresh=1300, cached=0),
                 self.call(3, name="Gemini 4 Hydrogen", fresh=1100, cached=500)]
        pool, = insights.allowance_comparisons(calls, [], calls, False, tracker.agg, tracker.CAPS)
        data = pool["cache"]
        self.assertEqual(data["overlap"], 1000 + 800)
        self.assertAlmostEqual(data["overlap_hit"], 100 * (1400 + 1800) / 3900)
        self.assertAlmostEqual(data["overlap_value"], (1000 * 2.85 + 800 * 1.425) / 1e6)
        self.assertAlmostEqual(data["cost"], tracker.agg(calls)["cost"])
        self.assertGreater(data["cost"] - data["overlap_value"],
                           sum(c["cost_visible"] + c["cost_thinking"] for c in calls))
        self.assertNotIn("scenarios", data)

    def test_cache_improvement_requires_adjacent_dated_calls_in_one_pool(self):
        calls = [self.call(1), self.call(2, name="Claude Opus 5.5"),
                 self.call(3, fresh=3000, cached=0)]
        pools = insights.allowance_comparisons(calls, [], calls, False, tracker.agg, tracker.CAPS)
        self.assertEqual(len(pools), 2)
        self.assertTrue(all(pool["cache"]["overlap"] == 0 for pool in pools))
        for prev in (dict(calls[0], timed=False), dict(calls[0], ts=3)):
            pair = [prev, calls[-1]]
            self.assertEqual(insights.cache_upside_data(pair, tracker.agg(pair))["overlap"], 0)

    def test_gaps_and_context(self):
        calls = [self.call(),self.call(30,cid="b"),self.call(300),self.call(600,name="Gemini Helium (High)"),
                 self.call(900)]
        calls[-1]["timed"] = False
        data = insights.reuse_groups(calls)
        self.assertEqual(len(data["Context ≥100k"]),5)
        self.assertEqual(len(data["5–15 min"]),1)
        self.assertEqual(len(data["After a model or effort switch"]),1)
        self.assertEqual(len(data["Unchanged model and effort"]),1)

    def test_peaks_and_partial_week(self):
        calls = [self.call(t) for t in (0,1,18000)]
        self.assertEqual(insights.max_count(calls,18000),2)
        self.assertFalse(insights.weekly(calls,18001,tracker.agg)[2])
        self.assertTrue(insights.weekly(calls,14*86400,tracker.agg)[2])

    def test_prevent_idle_cross_window_comparison(self):
        a = {"timestamp_local":"2026-12-01 10:00:00","3p_5h_rem":"1.00000000",
             "3p_weekly_rem":.9,"3p_weekly_reset":"a","lifetime_3p_usd":1}
        b = dict(a,timestamp_local="2026-12-01 15:00:00",lifetime_3p_usd=1.222)
        b.update({"3p_5h_rem":.9,"3p_weekly_rem":.85,"3p_5h_reset":"b"})
        self.assertFalse(list(records.comparisons([a,b])))
        self.assertFalse(tracker.detect_changes(a,b,quota={"ok":True})[2])
        b["timestamp_local"]="2026-12-01 11:00:00"
        self.assertEqual(len(list(records.comparisons([a,b]))),1)
        self.assertEqual(tracker.detect_changes(a,b,quota={"ok":True})[2],["3P"])

    def test_weekly_check_across_short_reset(self):
        a = dict(gemini_5h_rem=1,gemini_weekly_rem=1,gemini_weekly_reset="w",
                 gemini_5h_reset="x",lifetime_gemini_usd=100)
        b = dict(a,gemini_5h_reset="y",gemini_weekly_rem=.9,lifetime_gemini_usd=106)
        notes, alert, verified = tracker.detect_changes(a,b,quota={"ok":True})
        self.assertTrue(alert)
        self.assertFalse(verified)
        self.assertIn("weekly only"," ".join(notes))

    def test_discount_sensitivity(self):
        a = dict(gemini_5h_rem=1,gemini_weekly_rem=1,gemini_weekly_reset="w",
                 gemini_5h_reset="x",lifetime_gemini_usd=100,gemini_cache_usd=1,gemini_discount_usd=19)
        b = dict(a,gemini_weekly_rem=.975,gemini_5h_rem=.9,lifetime_gemini_usd=102.5,
                 gemini_cache_usd=2,gemini_discount_usd=38)
        notes, alert, verified = tracker.detect_changes(a,b,quota={"ok":True})
        self.assertTrue(alert)
        self.assertFalse(verified)
        self.assertIn("92.5%"," ".join(notes))

    def test_reprice_same_calls(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            old={"patterns":[["gemini 4 neon",[2,.15,15],"gemini"]],"exact":{}}
            records.save(root/"archive/rates/abc.json",json.dumps(old))
            msg=insights.repricing([self.call(fresh=1000000)],"abc","def",root)
            self.assertIn("+1.00 USD", msg)

    def test_empty_and_escaped(self):
        a=insights.analyze([],{},[],0,tracker.agg,tracker.CAPS,0,None,85)
        self.assertEqual(a["periods"]["day"]["calls"], 0)
        self.assertIsNone(insights.chat_fit_stats([], tracker.CAPS))

    def test_chat_fit_uses_real_distinct_chats(self):
        caps = {"gemini_5h": 30.0, "gemini_weekly": 120.0}
        three = insights._build_chat_fit("gemini", [(10, 8), (20, 18), (30, 25)], caps)
        tiers = three["tiers"]
        self.assertEqual([t["cost"] for t in tiers], [20, 30])
        self.assertEqual(len({t["cost"] for t in tiers}), len(tiers))
        four = insights._build_chat_fit("gemini", [(10, 8), (20, 18), (25, 20), (30, 25)], caps)
        self.assertEqual([t["cost"] for t in four["tiers"]], [20, 25, 30])
        self.assertEqual(len({t["cost"] for t in four["tiers"]}), 3)

    def test_unkeyed_scanner_tripwire(self):
        a = dict(timestamp_local="2026-12-01 10:00:00", lifetime_calls=10)
        b = dict(timestamp_local="2026-12-01 11:00:00", lifetime_calls=10)
        notes, alert, _ = tracker.detect_changes(
            a, b, quota={"ok": True}, scan_diag={"unkeyed_calls": 3})
        self.assertTrue(alert)
        self.assertIn("response ID", " ".join(notes))


class QuotaRegressionTests(unittest.TestCase):
    @staticmethod
    def sample(i, price=.06):
        return dict(timestamp_local=f"2026-12-12 10:{i:02}:00", rate_id="abc",
                    gemini_5h_rem=1-i*.004, gemini_weekly_rem=1-i*.001,
                    gemini_5h_reset="short", gemini_weekly_reset="week",
                    lifetime_gemini_usd=10+i*price)

    def check(self, rows):
        return tracker.detect_changes(rows[-2], rows[-1], quota={"ok": True}, history=rows[:-1])

    def test_ten_small_drops(self):
        rows = [self.sample(i) for i in range(11)]
        notes, alert, checked = self.check(rows)
        self.assertTrue(alert)
        self.assertFalse(checked)
        self.assertIn("$15.00/5h", " ".join(notes))
        points = list(records.comparisons(rows))
        self.assertEqual(len(points), 5)
        self.assertTrue(all((p["cap_5h"],p["cap_weekly"]) == (15,60) for p in points))
        self.assertEqual(self.check([self.sample(i,.12) for i in range(11)])[1:], (False,["Gemini"]))

    def test_reset_rate_partial_or_drop_breaks_chain(self):
        for change in (dict(rate_id="def"), dict(gemini_5h_reset="new"),
                       dict(gemini_weekly_reset="new"), dict(quality="partial"),
                       dict(lifetime_gemini_usd=9), dict(gemini_weekly_rem="")):
            rows = [self.sample(0),dict(self.sample(1),**change),self.sample(2)]
            self.assertFalse(list(records.comparisons(rows)))
            self.assertEqual(records.comparison_start(rows[:-1],rows[1],rows[-1],"gemini"),rows[1])

    def test_flat_meters(self):
        a = self.sample(0)
        rows = [dict(a, lifetime_gemini_usd=10+i*.06) for i in range(4)]
        self.assertFalse(self.check(rows[:2])[1])
        notes, alert, checked = self.check(rows)
        self.assertTrue(alert)
        self.assertFalse(checked)
        self.assertIn("stayed flat", " ".join(notes))
        self.assertFalse(list(records.comparisons(rows)))
        self.assertFalse(self.check([a,dict(a,lifetime_gemini_usd=15,gemini_5h_reset="new")])[1])

    def test_exhaustion_keeps_other_meter(self):
        a = self.sample(0)
        for field, other in (("gemini_5h_rem","weekly"),("gemini_weekly_rem","five-hour")):
            b = dict(self.sample(10,.12), **{field:0})
            notes, alert, checked = self.check([a,b])
            self.assertFalse(alert)
            self.assertFalse(checked)
            self.assertIn(other+" only", " ".join(notes))
            self.assertFalse(list(records.comparisons([a,b])))
            self.assertTrue(self.check([a,dict(b,lifetime_gemini_usd=10.6)])[1])
        both = dict(self.sample(10),gemini_weekly_rem=0,gemini_5h_rem=0)
        self.assertEqual(self.check([a,both])[1:],(False,[]))

    def test_chart_boundary(self):
        first = list(records.comparisons([self.sample(0),self.sample(2)]))[0]
        second = dict(first,rate_id="def")
        html = records.trend_html([first,second],tracker.CAPS)
        self.assertNotIn("<polyline",html)
        self.assertIn("New reference rates",html)
        self.assertIn("Price set",html)
        self.assertEqual(records.trend_html([first,first],tracker.CAPS).count("<polyline"),2)

    def test_bad_wire_data_is_not_silently_accepted(self):
        for tail in (b"\x12\x14\x01",b"\x11\x01",b"\x15\x00",b"\x00\x00",
                     b"\x0f", b"\x08"+b"\xff"*9+b"\x02"):
            with self.assertRaises(ValueError):
                tracker._decode_shallow(b"\x08\x05"+tail)
        self.assertEqual(tracker._decode_shallow(b"\x08\x05"),[(1,"v",5)])

    def test_bad_database_rows_counted(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp, patch.object(tracker,"AGY_DIR",tmp):
            folder = Path(tmp) / "conversations"
            folder.mkdir()
            db = sqlite3.connect(folder / "demo.db")
            db.executescript("""
                CREATE TABLE steps(idx INTEGER, metadata BLOB);
                CREATE TABLE gen_metadata(idx INTEGER, data BLOB);
                INSERT INTO steps VALUES(0, X'0805121401');
                INSERT INTO gen_metadata VALUES(0, X'0A03220180');
            """)
            db.close()
            calls, _, diag = tracker.scan_all_calls({})
            self.assertEqual(calls,[])
            self.assertEqual(diag["row_errors"],2)
            self.assertTrue(tracker.detect_changes(None,{},quota={"ok":True},scan_diag=diag)[1])

    def test_unkeyed_call_not_double_counted(self):
        import sqlite3
        def varint(n):
            out = bytearray()
            while True:
                b = n & 0x7F
                n >>= 7
                if n:
                    out.append(b | 0x80)
                else:
                    out.append(b)
                    return bytes(out)
        def pb_varint(fn, val):
            return varint((fn << 3) | 0) + varint(val)
        def pb_bytes(fn, data):
            return varint((fn << 3) | 2) + varint(len(data)) + data

        # Usage blob with NO field 7 (rid): enum=1532 (Neon High), in=1000, out=200, cache=5000
        usage_dup = pb_varint(1, 1532) + pb_varint(2, 1000) + pb_varint(3, 200) + pb_varint(5, 5000)
        usage_only = pb_varint(1, 1532) + pb_varint(2, 300) + pb_varint(3, 50) + pb_varint(5, 0)
        step_meta_dup = pb_bytes(9, usage_dup)
        step_meta_only = pb_bytes(9, usage_only)
        inner = pb_bytes(4, usage_dup) + pb_bytes(19, b"gemini-4-neon") + pb_bytes(21, b"Gemini 4 Neon (High)")
        gm_data = pb_bytes(1, inner)

        with tempfile.TemporaryDirectory() as tmp, patch.object(tracker, "AGY_DIR", tmp):
            folder = Path(tmp) / "conversations"
            folder.mkdir()
            db = sqlite3.connect(folder / "conv1.db")
            db.executescript("""
                CREATE TABLE steps(idx INTEGER, metadata BLOB);
                CREATE TABLE gen_metadata(idx INTEGER, data BLOB);
            """)
            db.execute("INSERT INTO steps VALUES(0, ?)", (step_meta_dup,))
            db.execute("INSERT INTO steps VALUES(1, ?)", (step_meta_only,))
            db.execute("INSERT INTO gen_metadata VALUES(0, ?)", (gm_data,))
            db.commit()
            db.close()
            calls, _, diag = tracker.scan_all_calls({})
            self.assertEqual(len(calls), 2)
            self.assertEqual(diag["steps_only_calls"], 1)
            self.assertEqual(sum(c["fresh_in"] for c in calls), 1300)

    def test_quota_increase_in_same_window_is_not_cut_alert(self):
        a = dict(timestamp_local="2026-12-15 01:00:00", rate_id="abc",
                 gemini_5h_rem=0.80, gemini_weekly_rem=0.90,
                 gemini_5h_reset="short", gemini_weekly_reset="week",
                 lifetime_gemini_usd=100.0)
        b = dict(a, timestamp_local="2026-12-15 01:10:00",
                 gemini_5h_rem=0.95, gemini_weekly_rem=0.89,
                 lifetime_gemini_usd=100.5)
        notes, alert, verified = tracker.detect_changes(a, b, quota={"ok": True}, history=[a])
        self.assertFalse(alert)
        self.assertFalse(verified)
        self.assertIn("early reset or quota adjustment", " ".join(notes))

    def test_verdict_distinguishes_isolated_vs_repeated_shifts(self):
        quota = {"ok": True}
        # Opposite-direction hiccups (like Dec 15) should NOT escalate to repeated shift warning.
        mixed = [
            dict(pool="gemini", rate_id="r1", cap_5h=10.7, cap_weekly=188.0, ratio=17.5),
            dict(pool="gemini", rate_id="r1", cap_5h=34.8, cap_weekly=128.1, ratio=3.68),
        ]
        level, title, _ = records.verdict(quota, True, [], mixed, tracker.CAPS, rate_id="r1")
        self.assertEqual(level, "info")
        self.assertIn("No confirmed limit change", title)

        # Two consecutive same-direction lower caps SHOULD escalate to warn.
        repeated = [
            dict(pool="gemini", rate_id="r1", cap_5h=20.0, cap_weekly=80.0, ratio=4.0),
            dict(pool="gemini", rate_id="r1", cap_5h=19.5, cap_weekly=78.0, ratio=4.0),
        ]
        level2, title2, _ = records.verdict(quota, True, [], repeated, tracker.CAPS, rate_id="r1")
        self.assertEqual(level2, "warn")
        self.assertIn("Repeated limit shift", title2)

        # Two consecutive single-limit increases should also be caught symmetrically.
        higher_5h = [
            dict(pool="gemini", rate_id="r1", cap_5h=40.0, cap_weekly=120.0, ratio=3.0),
            dict(pool="gemini", rate_id="r1", cap_5h=42.0, cap_weekly=120.0, ratio=2.86),
        ]
        level3, title3, _ = records.verdict(quota, True, [], higher_5h, tracker.CAPS, rate_id="r1")
        self.assertEqual(level3, "warn")
        self.assertIn("Repeated limit shift", title3)

    def test_workload_is_model_neutral(self):
        calls = [
            tracker._build_call_record(i * 70000, "c", False, "Gemini 4 Hydrogen (High)", "gemini-4-hydrogen",
                                       {2: 50000, 5: 450000, 3: 5000})
            for i in range(12)
        ]
        for c in calls:
            c["timed"] = True
        ms = tracker.agg(calls)
        ms["pool"], ms["known_price"] = "gemini", True
        html, notes = insights.workload(calls, {"2026-12-01": ms, "2026-12-09": ms},
                                        tracker.CAPS, [("Gemini 4 Hydrogen (High)", ms)], calls, 12 * 70000)
        self.assertTrue(any("Gemini 4 Hydrogen (High)" in n for n in notes))
        self.assertIn("Your most-used models", html)

    def test_cloud_agent_does_not_poison_next_phone_check(self):
        # Check 0 -> Check 1: Cloud Agent drains 10% of 5h / 2.5% of weekly with $0 on phone.
        # Check 1 -> Check 2: Normal $3 phone work drains another 10% / 2.5%.
        # Must NOT combine Check 0 -> Check 2 into a false $15/5h halved-cap reading.
        c0 = dict(timestamp_local="2026-12-15 01:00:00", rate_id="r1",
                  gemini_5h_rem=1.0, gemini_weekly_rem=1.0,
                  gemini_5h_reset="s1", gemini_weekly_reset="w1", lifetime_gemini_usd=100.0)
        for phone_noise in (0.0, 0.02):
            c1 = dict(c0, timestamp_local="2026-12-15 01:15:00",
                      gemini_5h_rem=0.90, gemini_weekly_rem=0.975,
                      lifetime_gemini_usd=100.0 + phone_noise)
            c2 = dict(c1, timestamp_local="2026-12-15 01:30:00",
                      gemini_5h_rem=0.80, gemini_weekly_rem=0.950,
                      lifetime_gemini_usd=103.0 + phone_noise)
            pts = list(records.comparisons([c0, c1, c2]))
            self.assertEqual(len(pts), 1)
            self.assertEqual((pts[0]["start"], pts[0]["end"]), (c1["timestamp_local"], c2["timestamp_local"]))
            self.assertAlmostEqual(pts[0]["cap_5h"], 30.0, places=2)
            self.assertAlmostEqual(pts[0]["cap_weekly"], 120.0, places=2)
            notes, alert, verified = tracker.detect_changes(c1, c2, quota={"ok": True}, history=[c0, c1])
            self.assertFalse(alert, notes)
            self.assertEqual(verified, ["Gemini"])

        # Small real 3P phone calls ($0.03 + $0.03) should still accumulate normally.
        p0 = dict(timestamp_local="2026-12-15 01:00:00", rate_id="r1",
                  **{"3p_5h_rem": 1.0, "3p_weekly_rem": 1.0, "3p_5h_reset": "s1", "3p_weekly_reset": "w1", "lifetime_3p_usd": 10.0})
        p1 = dict(p0, timestamp_local="2026-12-15 01:10:00",
                  **{"3p_5h_rem": 1.0 - 0.03/2.22, "3p_weekly_rem": 1.0 - 0.03/4.45, "lifetime_3p_usd": 10.03})
        p2 = dict(p0, timestamp_local="2026-12-15 01:20:00",
                  **{"3p_5h_rem": 1.0 - 0.06/2.22, "3p_weekly_rem": 1.0 - 0.06/4.45, "lifetime_3p_usd": 10.06})
        p_pts = list(records.comparisons([p0, p1, p2]))
        self.assertEqual(len(p_pts), 1)
        self.assertAlmostEqual(p_pts[0]["cap_5h"], 2.22, places=2)

    def test_split_cloud_agent_drops_do_not_skew_estimates(self):
        def row(i, drop_pct, usd):
            return dict(
                timestamp_local=f"2026-12-15 02:{i:02}:00", rate_id="r1",
                gemini_5h_rem=1.0 - drop_pct / 100.0,
                gemini_weekly_rem=1.0 - drop_pct / 400.0,
                gemini_5h_reset="s1", gemini_weekly_reset="w1",
                lifetime_gemini_usd=100.0 + usd,
            )

        # 1. Pure split Cloud Agent drops (0.4% / $0.01 x3) followed by normal phone usage (+1.2% / +$0.36).
        seq = [row(0, 0.0, 0.0), row(1, 0.4, 0.01), row(2, 0.8, 0.02), row(3, 1.2, 0.03), row(4, 2.4, 0.39)]
        notes_mid, alert_mid, ver_mid = self.check(seq[:-1])
        self.assertTrue(alert_mid)
        self.assertFalse(ver_mid)
        self.assertIn("Cloud Agent", " ".join(notes_mid))
        self.assertFalse(list(records.comparisons(seq[:-1])))

        notes_end, alert_end, ver_end = self.check(seq)
        self.assertFalse(alert_end, notes_end)
        self.assertEqual(ver_end, ["Gemini"])
        pts = list(records.comparisons(seq))
        self.assertEqual(len(pts), 1)
        self.assertAlmostEqual(pts[0]["cap_5h"], 30.0, places=2)
        self.assertAlmostEqual(pts[0]["cap_weekly"], 120.0, places=2)

        # 2. Normal small phone check -> split Cloud Agent -> normal phone check.
        mixed = [row(0, 0.0, 0.0), row(1, 0.3, 0.09), row(2, 0.7, 0.10), row(3, 1.1, 0.11), row(4, 2.3, 0.47)]
        pts_m = list(records.comparisons(mixed))
        self.assertEqual(len(pts_m), 1)
        self.assertEqual((pts_m[0]["start"], pts_m[0]["end"]), (mixed[3]["timestamp_local"], mixed[4]["timestamp_local"]))
        self.assertAlmostEqual(pts_m[0]["cap_5h"], 30.0, places=2)
        notes_m, alert_m, ver_m = self.check(mixed)
        self.assertFalse(alert_m, notes_m)
        self.assertEqual(ver_m, ["Gemini"])

        # 3. Delayed meter catch-up (flat meter with phone spend, then meter drops with $0 spend) still accumulates.
        lag = [row(0, 0.0, 0.0), row(1, 0.0, 0.30), row(2, 1.0, 0.30)]
        pts_lag = list(records.comparisons(lag))
        self.assertEqual(len(pts_lag), 1)
        self.assertAlmostEqual(pts_lag[0]["cap_5h"], 30.0, places=2)
        notes_lag, alert_lag, ver_lag = self.check(lag)
        self.assertFalse(alert_lag, notes_lag)
        self.assertEqual(ver_lag, ["Gemini"])

        # 3P-only verified verdict should mention Claude & GPT, not Gemini.
        _, _, sub_3p = records.verdict({"ok": True}, False, ["3P"], [], tracker.CAPS)
        self.assertIn("Claude & GPT", sub_3p)
        self.assertNotIn("Gemini", sub_3p)

        # 4. Genuine 50% nerf split across tiny steps ($15/5h: 0.2% / $0.03 per step) is still caught.
        nerf = [row(i, i * 0.2, i * 0.03) for i in range(4)]
        pts_n = list(records.comparisons(nerf))
        self.assertEqual(len(pts_n), 1)
        self.assertAlmostEqual(pts_n[0]["cap_5h"], 15.0, places=2)
        notes_n, alert_n, ver_n = self.check(nerf)
        self.assertTrue(alert_n)
        self.assertFalse(ver_n)
        self.assertIn("$15.00/5h", " ".join(notes_n))

    def test_plain_english_weekly_and_tiny_sample_filter(self):
        # Need earliest call <= now - 2*WEEK for complete=True; place prior call inside (now-2*WEEK, now-WEEK]
        anchor = tracker._build_call_record(0, "a0", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 100000, 5: 900000, 3: 10000})
        old_c = tracker._build_call_record(1000, "a", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 100000, 5: 900000, 3: 10000})
        new_c1 = tracker._build_call_record(7*86400 + 1000, "b", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 200000, 5: 1800000, 3: 20000})
        new_c2 = tracker._build_call_record(7*86400 + 2000, "b", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 200000, 5: 1800000, 3: 20000})
        for c in (anchor, old_c, new_c1, new_c2):
            c["timed"] = True
        _, _, complete, summary, _ = insights.weekly([anchor, old_c, new_c1, new_c2], 14*86400 + 500, tracker.agg)
        self.assertTrue(complete)
        self.assertIn("more calls", summary[0])
        self.assertIn("on average", summary[0])

        # Single model switch (n=1) should not clutter cache headline facts.
        s1 = tracker._build_call_record(100, "c", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 1000, 5: 9000, 3: 100})
        s2 = tracker._build_call_record(120, "c", False, "Gemini 4 Neon (Medium)", "gemini-4-neon", {2: 1000, 5: 0, 3: 100})
        s1["timed"] = s2["timed"] = True
        _, facts = insights.cache_panel([s1, s2], tracker.agg([s1, s2]), tracker.agg)
        self.assertFalse(any("After a model or effort switch" in f for f in facts))

    def test_v02_visual_insights(self):
        import dashboard
        # Multi-turn chats: one small, one heavy, plus a sub-agent (excluded from chat fit).
        c1 = tracker._build_call_record(100, "chat1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 50000, 5: 0, 3: 2000})
        c2 = tracker._build_call_record(130, "chat1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 10000, 5: 450000, 3: 2000})
        c3 = tracker._build_call_record(600, "chat1", False, "Gemini 4 Neon (Medium)", "gemini-4-neon", {2: 80000, 5: 0, 3: 2000})
        c4 = tracker._build_call_record(900, "chat2", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 200000, 5: 0, 3: 10000})
        c5 = tracker._build_call_record(950, "chat2", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 50000, 5: 900000, 3: 10000})
        sub = tracker._build_call_record(960, "sub1", True, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 50000, 5: 100000, 3: 2000})
        calls = [c1, c2, c3, c4, c5, sub]
        for c in calls:
            c["timed"] = True

        fit = insights.chat_fit_stats(calls, tracker.CAPS)
        self.assertEqual(fit["chat_count"], 2)
        self.assertEqual(len(fit["tiers"]), 2)
        self.assertGreater(fit["tiers"][0]["fit_wk"], fit["tiers"][1]["fit_wk"])

        up = insights.cache_upside_data(calls, tracker.agg(calls))
        self.assertNotIn("rows", up)
        self.assertGreaterEqual(up["overlap_hit"], up["hit"])
        miss_keys = {p["key"] for p in up["miss_parts"]}
        self.assertTrue({"first_turn", "model_switch", "new_turn"}.issubset(miss_keys))
        ce_html = dashboard.cache_efficiency_card(
            tracker.agg(calls), up, insights.cache_gap_stats(calls, tracker.agg),
            insights.switch_impact_stats(calls, tracker.agg),
        )
        self.assertIn("Cache efficiency (observed)", ce_html)
        self.assertNotIn("What if you reached", ce_html)

        # Empty-input safety for visuals
        self.assertIsNone(insights.chat_fit_stats([], tracker.CAPS))
        self.assertIsNone(insights.cache_upside_data([], tracker.agg([])))
        self.assertIn("first recorded calls", dashboard.cache_efficiency_card(tracker.agg([]), None, [], None))
        self.assertIn("Waiting for a live weekly reset", dashboard.weekly_visual(insights.weekly_summary([], 0, tracker.agg)))

    def test_v02_edge_cases(self):
        import dashboard
        # 1. Mixed-pool chat (4 Claude calls + 1 tiny Gemini call) picks Claude & GPT (not the 1-call Gemini snippet).
        mixed = [
            tracker._build_call_record(i * 60, "mix", False, "Claude Sonnet 5.5", "claude-sonnet-5-5", {2: 1000, 5: 9000, 3: 500})
            for i in range(4)
        ]
        mixed.append(tracker._build_call_record(300, "mix", False, "Gemini 4 Hydrogen", "gemini-4-hydrogen", {2: 100, 5: 0, 3: 50}))
        self.assertIsNone(insights.chat_fit_stats(mixed, tracker.CAPS, pool="gemini"))
        fit_mix = insights.chat_fit_stats(mixed, tracker.CAPS)
        self.assertEqual(fit_mix["pool"], "3p")
        self.assertEqual(fit_mix["pool_label"], "Claude & GPT")
        self.assertEqual(fit_mix["cap_5h"], tracker.CAPS["3p_5h"])

        # 2. A first call alone never supports an improvement estimate.
        c97 = tracker._build_call_record(100, "h1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 30000, 5: 970000, 3: 2000})
        up97 = insights.cache_upside_data([c97], tracker.agg([c97]))
        self.assertEqual(up97["overlap_hit"], 97.0)

        c995 = tracker._build_call_record(100, "h2", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 5000, 5: 995000, 3: 2000})
        up995 = insights.cache_upside_data([c995], tracker.agg([c995]))
        self.assertEqual(up995["overlap_hit"], 99.5)

        # 3. Weekly visual with 0 calls in prior week shows "—" instead of "$0.000" / "0.0%" and single-column grid.
        anchor = tracker._build_call_record(0, "a0", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 1000, 5: 9000, 3: 100})
        new_c = tracker._build_call_record(14 * 86400, "b1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 10000, 5: 90000, 3: 1000})
        wk_html = dashboard.weekly_visual(insights.weekly_summary([anchor, new_c], 14 * 86400 + 60, tracker.agg))
        self.assertIn("wk-grid-one", wk_html)
        self.assertIn("— → $", wk_html)
        self.assertNotIn("$0.000", wk_html)
        self.assertNotIn(". · ", wk_html)

    def test_v04_charts(self):
        import dashboard
        # Daily spend chart with spike highlight and reference budget line
        days = [
            ("2026-12-10", {"cost": 10.0, "total": 10_000_000, "calls": 100, "cache_hit_pct": 88.0}),
            ("2026-12-11", {"cost": 0.0, "total": 0, "calls": 0, "cache_hit_pct": 0.0}),
            ("2026-12-12", {"cost": 35.0, "total": 50_000_000, "calls": 400, "cache_hit_pct": 96.0}),
        ]
        dsc_html = dashboard.daily_spend_chart(days, spike_days={"2026-12-12"}, daily_budget=17.14)
        self.assertIn("Unusual spike day", dsc_html)
        self.assertIn("$17/D REF", dsc_html)
        self.assertEqual(dashboard.daily_spend_chart([]), "")

    def test_v041_chart_polish_and_edge_cases(self):
        import dashboard
        # 1. 14-day spend chart avoids adjacent last-2 X labels and keeps REF pill in top header strip.
        days14 = [
            (f"2026-12-{d:02d}", {"cost": 12.0 + (d % 4), "total": 20_000_000, "calls": 100, "cache_hit_pct": 90.0 + (d % 5)})
            for d in range(1, 15)
        ]
        dsc14 = dashboard.daily_spend_chart(days14, daily_budget=17.14)
        self.assertIn(">12-14</text>", dsc14)
        self.assertNotIn(">12-13</text>", dsc14)
        self.assertIn('y="4.5" width="84"', dsc14)

        # 2. trend_html outlier suppresses colliding $0 tick, shows date ticks, preserves polyline count.
        p1 = dict(pool="gemini", end="2026-12-01 10:00", rate_id="r1", cap_5h=500.0, cap_weekly=120.0, ratio=4.0)
        p2 = dict(pool="gemini", end="2026-12-15 10:00", rate_id="r1", cap_5h=30.0, cap_weekly=120.0, ratio=4.0)
        th = records.trend_html([p1, p2], tracker.CAPS)
        self.assertEqual(th.count("<polyline"), 2)
        self.assertIn(">12-01</text>", th)
        self.assertIn(">12-15</text>", th)
        # In the 5h chart (first svg), $0 is suppressed because ref ($30) sits near bottom of $560 scale.
        first_svg = th.split("</svg>")[0]
        self.assertNotIn(">$0</text>", first_svg)
        self.assertIn(">$30</text>", first_svg)

    def test_v05_insights_and_trim(self):
        import dashboard
        c_q = tracker._build_call_record(1700000000, "secret-cid-1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 10000, 5: 10000, 3: 500})
        c_m = tracker._build_call_record(1700000100, "secret-cid-2", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 10000, 5: 60000, 3: 1000})
        c_d = tracker._build_call_record(1700000200, "secret-cid-2", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 10000, 5: 130000, 3: 2000})
        c_x = tracker._build_call_record(1700000300, "secret-cid-3", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 20000, 5: 250000, 3: 5000})
        c_sub = tracker._build_call_record(1700000400, "secret-sub-1", True, "Gemini 4 Hydrogen (High)", "gemini-4-hydrogen", {2: 5000, 5: 20000, 3: 1000})
        calls = [c_q, c_m, c_d, c_x, c_sub]
        for c in calls:
            c["timed"] = True

        # Top chats: excludes subagents, never leaks conversation IDs.
        tc = insights.top_chats_data(calls, tracker.CAPS)
        self.assertEqual(tc["total_chats"], 3)
        self.assertEqual(len(tc["rows"]), 3)
        self.assertNotIn("secret-cid", str(tc))
        self.assertNotIn("secret-sub", str(tc))

        # Subagent split: main + subagent counts & clean 0-subagent handling.
        sp = insights.subagent_split_data(calls)
        self.assertEqual((sp["main_calls"], sp["sub_calls"]), (4, 1))
        self.assertEqual(insights.subagent_split_data([c_q])["sub_calls"], 0)

        # Context depth: all 4 buckets populated, peak >= 270k.
        cd = insights.context_depth_data(calls)
        self.assertEqual([t["calls"] for t in cd["tiers"]], [2, 1, 1, 1])
        self.assertEqual(cd["peak_ctx"], 270000)

        # Tab 4 trimming: duplicate cache table & extra month/week dropdowns removed.
        cache_html, _ = insights.cache_panel(calls, tracker.agg(calls), tracker.agg)
        self.assertNotIn("What if my cache hit rate changed?", cache_html)
        self.assertIn("Cache reuse after breaks", cache_html)
        val_html, _ = insights.value_panel({"2026-12-16": tracker.agg(calls)}, tracker.agg(calls), 100.0, tracker.CAPS, None, 85)
        self.assertIn("Daily totals", val_html)
        self.assertNotIn("Totals by month", val_html)
        self.assertNotIn("Totals by week", val_html)

        # Empty-input safety
        self.assertIsNone(insights.top_chats_data([], tracker.CAPS))
        self.assertIsNone(insights.subagent_split_data([]))
        self.assertIsNone(insights.context_depth_data([]))

    def test_v051_audit_fixes(self):
        import dashboard
        # 1. Separate chats never imply overlap, even if their prices differ.
        hi = tracker._build_call_record(100, "c1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 50000, 5: 950000, 3: 5000})
        lo = tracker._build_call_record(200, "c2", False, "Gemini 3.5 Flash Lite", "gemini-3.5-flash-lite", {2: 500000, 5: 500000, 3: 5000})
        hi["timed"] = lo["timed"] = True
        up = insights.cache_upside_data([hi, lo], tracker.agg([hi, lo]))
        self.assertEqual(up["overlap_value"], 0.0)
        self.assertEqual(up["overlap_hit"], up["hit"])

        # 2. Warm 10-min follow-up with 95% cache reuse is new_turn, NOT cold_break.
        w1 = tracker._build_call_record(1000, "warm", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 50000, 5: 0, 3: 1000})
        w2 = tracker._build_call_record(1600, "warm", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 25000, 5: 475000, 3: 1000})
        w1["timed"] = w2["timed"] = True
        up_w = insights.cache_upside_data([w1, w2], tracker.agg([w1, w2]))
        miss_keys = {p["key"] for p in up_w["miss_parts"]}
        self.assertIn("new_turn", miss_keys)
        self.assertNotIn("cold_break", miss_keys)

        # 3. Mixed-pool top chat computes pct_5h from its own pool spend and labels the pool.
        m_cl = tracker._build_call_record(100, "mix", False, "Claude Opus 5.5", "claude-opus-5-5", {2: 375000, 5: 0, 3: 0})   # $1.50
        m_gm = tracker._build_call_record(200, "mix", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 333333, 5: 0, 3: 0})  # $1.00
        m_cl["timed"] = m_gm["timed"] = True
        tc_m = insights.top_chats_data([m_cl, m_gm], tracker.CAPS)
        self.assertEqual(tc_m["rows"][0]["pool_label"], "Claude & GPT")
        self.assertAlmostEqual(tc_m["rows"][0]["pct_5h"], 100 * 1.5 / tracker.CAPS["3p_5h"])

        # 4. SVG reference pill lives in top header strip (y="5.0", above plot pt=26).
        days = [
            ("2026-12-10", {"cost": 10.0, "total": 10_000_000, "calls": 100, "cache_hit_pct": 88.0}),
            ("2026-12-11", {"cost": 35.0, "total": 50_000_000, "calls": 400, "cache_hit_pct": 96.0}),
        ]
        self.assertIn('y="4.5" width="84"', dashboard.daily_spend_chart(days, daily_budget=17.14))

        # 6. trend_html legacy -> first hash does not trigger false "Reference rates changed" notice.
        p_leg = dict(pool="gemini", end="2026-12-12 10:00", rate_id="legacy", cap_5h=30.0, cap_weekly=120.0, ratio=4.0)
        p_new = dict(pool="gemini", end="2026-12-15 10:00", rate_id="9c0ba90f3b53f93d", cap_5h=30.0, cap_weekly=120.0, ratio=4.0)
        th_leg = records.trend_html([p_leg, p_new], tracker.CAPS)
        self.assertNotIn("Reference rates changed.", th_leg)
        self.assertNotIn("<table", th_leg)
        self.assertIn("Recent readings", th_leg)
        self.assertIn(">Legacy</span>", th_leg)
        self.assertIn(">Set 1</span>", th_leg)
        self.assertIn("latest $30.00", th_leg)

    def test_v06_speed_and_tools(self):
        import dashboard
        # 1. _parse_pb_dur handles both >=1s and sub-second (<1s) protobuf Durations.
        def varint(n):
            out = bytearray()
            while True:
                b = n & 0x7F
                n >>= 7
                if n: out.append(b | 0x80)
                else:
                    out.append(b)
                    return bytes(out)
        pb_v = lambda fn, v: varint((fn << 3) | 0) + varint(v)
        self.assertAlmostEqual(tracker._parse_pb_dur(pb_v(2, 450_000_000)), 0.45, places=3)
        self.assertAlmostEqual(tracker._parse_pb_dur(pb_v(1, 5) + pb_v(2, 250_000_000)), 5.25, places=3)

        # 2. Speed stats & visual (fastest model ranked first, dual trend SVG, top-margin badges).
        calls = []
        base_ts = 1765000000
        for d in range(3):
            for i in range(4):
                c1 = tracker._build_call_record(
                    base_ts + d * 86400 + i * 60, f"c{d}", False, "Gemini 4 Neon (High)", "gemini-4-neon",
                    {2: 5000, 5: 45000 + d * 80000, 3: 400}, ctx_used=50000 + d * 80000, ctx_limit=512000,
                    ttft_s=5.0 - d * 0.5, gen_s=2.0,
                )
                c1["timed"] = True
                calls.append(c1)
        for i in range(5):
            c2 = tracker._build_call_record(
                base_ts + i * 60, "cf", False, "Gemini 3.8 Flash (High)", "gemini-3.8-flash",
                {2: 2000, 5: 10000, 3: 500}, ctx_used=12000, ctx_limit=512000, ttft_s=2.0, gen_s=1.0,
            )
            c2["timed"] = True
            calls.append(c2)

        sp = insights.speed_stats(calls)
        self.assertEqual(sp["n_calls"], 17)
        self.assertEqual(sp["models"][0]["model"], "Gemini 3.8 Flash (High)")
        self.assertAlmostEqual(sp["models"][0]["med_tps"], 500.0, places=1)
        self.assertEqual(sp["trend_model"], "Gemini 4 Neon (High)")
        self.assertEqual(len(sp["trend_days"]), 3)

        # 3. Tools stats (effort, reliability, per-model ratio).
        step_stats = {
            "total_steps": 100,
            "user_prompts": 10,
            "ai_turns": 30,
            "tool_calls": 45,
            "compactions": 2,
            "error_steps": 1,
            "tool_durs": [0.5, 0.8, 1.2, 2.5],
            "by_model": {
                "Gemini 4 Neon (High)": {"turns": 20, "tools": 30, "errors": 1, "tool_durs": [0.6, 0.9]},
                "Claude Sonnet 5.5": {"turns": 10, "tools": 15, "errors": 0, "tool_durs": [0.4]},
            },
            "by_day": {
                "2026-12-14": {"prompts": 4, "turns": 12, "tools": 18, "errors": 0},
                "2026-12-15": {"prompts": 6, "turns": 18, "tools": 27, "errors": 1},
            },
        }
        tl = insights.tools_stats(step_stats)
        self.assertAlmostEqual(tl["tools_per_turn"], 1.5, places=2)
        self.assertAlmostEqual(tl["turns_per_prompt"], 3.0, places=2)
        self.assertAlmostEqual(tl["success_pct"], 99.0, places=1)

        # Empty-input safety
        self.assertIsNone(insights.speed_stats([]))
        self.assertIsNone(insights.tools_stats(None))

        # Top-8 speed race prioritizes most-used models (a rare fast model must not evict top daily model).
        many = []
        for i in range(10):
            # 10 distinct models: model 0 has 50 calls (slower), models 1..9 have 6 calls each (faster)
            n_calls = 50 if i == 0 else 6
            out_tok = 200 if i == 0 else 400 + i * 20
            for j in range(n_calls):
                rec = tracker._build_call_record(
                    base_ts + j * 10, f"m{i}", False, f"Model {i}", f"model-{i}",
                    {2: 1000, 5: 10000, 3: out_tok}, ttft_s=2.0, gen_s=1.0,
                )
                rec["timed"] = True
                many.append(rec)
        sp_many = insights.speed_stats(many)
        self.assertIn("Model 0", [m["model"] for m in sp_many["models"]])
        self.assertEqual(len(sp_many["models"]), 8)

    def test_overview_live_quota_and_tokens(self):
        import dashboard
        # Token volume vs cost mix card (Advanced diagnostic) + empty guard
        stats = {
            "calls": 100, "total": 10_000_000, "cache_read": 8_500_000,
            "fresh_in": 1_000_000, "thinking": 400_000, "visible": 100_000,
            "cache_hit_pct": 89.5, "cost": 10.0, "cost_cache": 1.0,
            "cost_fresh": 3.0, "cost_thinking": 4.8, "cost_visible": 1.2,
        }
        tk_html = dashboard.token_cost_mix_card(stats)
        self.assertIn("10.00M tokens", tk_html)
        self.assertIn("8.50M", tk_html)
        self.assertEqual(dashboard.token_cost_mix_card({"calls": 0, "total": 0, "cost": 0}), "")

    def test_v131_resilience_and_render_smoke(self):
        from datetime import datetime
        # 1. Cache improvement must NOT trigger false alert; cache drop MUST alert & get clean verdict
        base = dict(gemini_5h_reset="a", gemini_weekly_reset="b", gemini_5h_rem=1.0, gemini_weekly_rem=1.0,
                    lifetime_gemini_usd=0.0, lifetime_cache_hit_pct="90.00", last_7d_cache_hit_pct="90.00",
                    last_7d_tokens=2_000_000)
        better = dict(base, lifetime_cache_hit_pct="94.50", last_7d_cache_hit_pct="96.00")
        notes_ok, alert_ok, _ = tracker.detect_changes(base, better, quota={"ok": True}, history=[base])
        self.assertFalse(alert_ok)
        self.assertNotIn("cache", " ".join(notes_ok).lower())

        worse = dict(base, lifetime_cache_hit_pct="86.00", last_7d_cache_hit_pct="84.00")
        notes_drop, alert_drop, _ = tracker.detect_changes(base, worse, quota={"ok": True}, history=[base])
        self.assertTrue(alert_drop)
        lvl, title, _ = records.verdict({"ok": True}, alert_drop, [], [], tracker.CAPS, changes=notes_drop)
        self.assertEqual(lvl, "info")
        self.assertIn("Something changed", title)

        # 2. Unknown 3P model pauses only 3P; Gemini still verifies normally
        prev = dict(gemini_5h_reset="a", gemini_weekly_reset="b", gemini_5h_rem=1.0, gemini_weekly_rem=1.0,
                    lifetime_gemini_usd=0.0, quality="complete")
        cur = dict(prev, gemini_5h_rem=0.9, gemini_weekly_rem=0.975, lifetime_gemini_usd=3.0)
        notes_p, alert_p, ver_p = tracker.detect_changes(
            prev, cur, unknown_models={"DeepSeek V4"}, quota={"ok": True}, unknown_pools={"3p"}
        )
        self.assertIn("Gemini", ver_p)
        self.assertIn("Skipping Claude & GPT", " ".join(notes_p))

        # 3. Compatible repeated_shifts streak (lower followed by lower_wk still triggers warning)
        pts = [
            dict(pool="gemini", rate_id="r1", cap_5h=27.0, cap_weekly=80.0, ratio=2.96, end="2026-12-16 01:00"),
            dict(pool="gemini", rate_id="r1", cap_5h=29.0, cap_weekly=80.0, ratio=2.76, end="2026-12-16 05:00"),
        ]
        rep = records.repeated_shifts(pts, tracker.CAPS, "r1")
        self.assertIn("gemini", rep)
        self.assertEqual(rep["gemini"][1], 2)

        # 4. Schema-change verdict is distinct from offline
        lvl_s, title_s, _ = records.verdict({"ok": False, "reason": "schema"}, True, [], [], tracker.CAPS)
        self.assertEqual(lvl_s, "warn")
        self.assertIn("format changed", title_s)

        # 6. chat_fit_stats uses peak 5h burst for 5h fit on multi-day marathon chats
        c_day1 = tracker._build_call_record(1_700_000_000, "m1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 1000000, 5: 0, 3: 500000})
        c_day2 = tracker._build_call_record(1_700_000_000 + 86400, "m1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 1000000, 5: 0, 3: 500000})
        c_day1["timed"] = c_day2["timed"] = True
        fit = insights.chat_fit_stats([c_day1, c_day2], tracker.CAPS)
        self.assertAlmostEqual(fit["tiers"][0]["fit_5h"], tracker.CAPS["gemini_5h"] / c_day1["cost"], places=2)
        self.assertAlmostEqual(fit["tiers"][0]["fit_wk"], tracker.CAPS["gemini_weekly"] / (c_day1["cost"] + c_day2["cost"]), places=2)

        # 7. End-to-end render_html smoke test (5 core tabs + Advanced + clutter removed)
        calls = [c_day1, c_day2]
        stats = tracker.agg(calls)
        by_day = {"2026-12-16": stats}
        by_model = [("Gemini 4 Neon (High)", dict(stats, pool="gemini", known_price=True, rates=(3.0, 0.15, 15.0)))]
        quota = dict(ok=True, reason="", gemini_5h=0.5, gemini_5h_reset="", gemini_weekly=0.75, gemini_weekly_reset="",
                     **{"3p_5h": 1.0, "3p_5h_reset": "", "3p_weekly": 0.8, "3p_weekly_reset": ""},
                     extra_pools=[{"name": "Video", "rem_5h": 0.9, "reset_5h": "", "rem_weekly": None, "reset_weekly": ""}])
        daily_stats = dict(active_days=1, rest_days=0, today_excluded=False, mean_cal_usd=stats["cost"],
                           med_cal_usd=stats["cost"], peak_day="12-16", peak_usd=stats["cost"])
        analysis = insights.analyze(calls, by_day, by_model, 1_700_090_000, tracker.agg, tracker.CAPS, 200.0, None, 85)
        doc = tracker.render_html(
            datetime(2026, 12, 16, 12, 0), "1.5.32", quota, stats, by_model, by_day,
            daily_stats, [], [], False, verified=["Gemini"], trends="", analysis=analysis,
        )
        self.assertNotIn("<script", doc.lower())
        self.assertNotIn("feTurbulence", doc)
        for forbidden in ("<table", "<details", "<summary", "<select", "24-hour rhythm", "day-of-week rhythm",
                          "what if you reached", "yearly view", "cumulative api value", "cost per 1m tokens"):
            self.assertNotIn(forbidden, doc.lower())
        self.assertIn('id="theme-flip"', doc)
        self.assertNotIn('id="t-advanced"', doc)
        self.assertIn('class="tabs-rail"', doc)
        self.assertEqual(doc.count('<label for="t-'), 6)  # 6 clean tabs only (Advanced hidden)
        for sec in ("overview", "quota", "value", "activity", "models", "changes"):
            self.assertIn(f'id="{sec}"', doc)
        self.assertNotIn('id="advanced"', doc)
        for label in ("Day", "5-hour quota", "Weekly quota", "Lifetime", "12 AM"):
            self.assertIn(label, doc)
        for label in ("Last 7 days", "Rolling 7d", "30 days", "30-day", "Monthly pace"):
            self.assertNotIn(label, doc)
        self.assertIn("Cache efficiency (observed)", doc)

    def test_gemini_helium_pricing_and_fallback(self):
        for label, slug in (
            ("Gemini Helium (High)", "gemini-4-helium"),
            ("Gemini 4 Helium (XHigh)", "gemini-4-helium"),
            ("Gemini Helium (Medium)", "gemini-helium"),
        ):
            rates, pool, known = tracker.get_model_price_and_pool(label, slug)
            self.assertEqual((rates, pool, known), ((1.50, 0.075, 7.50), "gemini", True))
        # Hypothetical newer variant should still flag as unpriced
        _, pool, known = tracker.get_model_price_and_pool("Gemini Helium 2 (High)", "gemini-helium-2")
        self.assertEqual((pool, known), ("gemini", False))
        self.assertEqual(tracker.MODEL_ENUM_FALLBACK[1556], ("Gemini Helium (High)", "gemini-4-helium"))

    def test_review_fixes_regressions(self):
        import re
        import sqlite3
        import subprocess

        # 1. agy-watch publish guard matches offline, schema-change, and incomplete-scan banners, and help mentions --inr-per-usd
        script = (Path(__file__).resolve().parent / "agy-watch").read_text(encoding="utf-8")
        m = re.search(r'grep -Eq "([^"]+)"', script)
        self.assertIsNotNone(m)
        pat = m.group(1)
        for title in ("Live quota unavailable", "Live quota format changed"):
            banner = dashboard.overview("banner-warn", title, "detail", "")
            self.assertRegex(banner, pat)
        ok_banner = dashboard.overview("banner-ok", "Everything looks normal", "Live quota format changed note", "")
        self.assertNotRegex(ok_banner, pat)
        self.assertIn("<span>Local history scan was incomplete</span>", script)
        help_out = subprocess.run(["sh", str(Path(__file__).resolve().parent / "agy-watch"), "--help"],
                                  capture_output=True, text=True, check=True).stdout
        self.assertIn("--inr-per-usd", help_out)

        # 2. _off_device scales thresholds with custom caps instead of hardcoded defaults
        custom_caps = dict(gemini_5h=60.0, gemini_weekly=240.0, **{"3p_5h": 4.0, "3p_weekly": 8.0})
        self.assertTrue(records._off_device((0.002, 0.0005, 0.03), "gemini", custom_caps))
        self.assertFalse(records._off_device((0.002, 0.0005, 0.03), "gemini", tracker.CAPS))

        # 3. model_tables aligns with speed_stats when valid wait/speed exist on untimed calls
        base = dict(tracker._build_call_record(100, "a", False, "Gemini 4 Neon (Medium)", "",
                                               {2: 100, 5: 900, 3: 100, 9: 40, 10: 60}),
                    timed=False, ttft_s=1.5, gen_s=2.0)
        changes, _ = insights.model_tables(tracker.agg, [base] * 10, [dict(base, gen_s=1.0)] * 10,
                                           True, [(base["model"], {})])
        self.assertEqual(changes[0][1]["wait"], 1.5)
        self.assertEqual(changes[0][1]["speed"], 50.0)
        self.assertEqual(changes[0][2]["speed"], 100.0)

        # 4. scan_all_calls fallback timestamp uses loop position, not sparse SQLite gen_metadata.idx
        def varint(n):
            out = bytearray()
            while True:
                b = n & 0x7F
                n >>= 7
                if n:
                    out.append(b | 0x80)
                else:
                    out.append(b)
                    return bytes(out)

        def field_bytes(fn, data):
            return varint((fn << 3) | 2) + varint(len(data)) + data

        def field_varint(fn, val):
            return varint((fn << 3) | 0) + varint(val)

        with tempfile.TemporaryDirectory() as tmp, patch.object(tracker, "AGY_DIR", tmp):
            folder = Path(tmp) / "conversations"
            folder.mkdir()
            db = sqlite3.connect(folder / "demo.db")
            db.executescript("""
                CREATE TABLE steps(idx INTEGER, step_type INTEGER, error_details BLOB, metadata BLOB);
                CREATE TABLE gen_metadata(idx INTEGER, data BLOB);
            """)
            u_blob = field_varint(2, 100) + field_varint(3, 50)
            s_meta_0 = field_bytes(1, field_varint(1, 1700001000)) + field_bytes(9, u_blob)
            s_meta_1 = field_bytes(1, field_varint(1, 1700002000)) + field_bytes(9, u_blob)
            gm_data = field_bytes(1, field_bytes(4, u_blob) + field_bytes(21, b"Gemini 4 Neon"))
            db.execute("INSERT INTO steps VALUES(10, 15, NULL, ?)", (s_meta_0,))
            db.execute("INSERT INTO steps VALUES(20, 15, NULL, ?)", (s_meta_1,))
            db.execute("INSERT INTO gen_metadata VALUES(10, ?)", (gm_data,))
            db.execute("INSERT INTO gen_metadata VALUES(20, ?)", (gm_data,))
            db.commit()
            db.close()
            scanned, _, diag = tracker.scan_all_calls({}, 1700003000)
            self.assertEqual(diag["row_errors"], 0)
            self.assertEqual([c["ts"] for c in scanned], [1700001000, 1700002000])
            self.assertEqual([c["timed"] for c in scanned], [False, False])

    def test_unbiased_pool_and_model_handling(self):
        # 1. chat_fit_stats ranks by most-used pool and exposes other qualifying pools in flat <details>.
        g_chat = [tracker._build_call_record(i * 60, "g1", False, "Gemini 4 Neon", "gemini-4-neon", {2: 1000, 5: 9000, 3: 500}) for i in range(2)]
        p_chat = [tracker._build_call_record(i * 60, "p1", False, "Claude Sonnet 5.5", "claude-sonnet-5-5", {2: 1000, 5: 9000, 3: 500}) for i in range(5)]
        fit = insights.chat_fit_stats(g_chat + p_chat, tracker.CAPS)
        self.assertEqual(fit["pool"], "3p")
        self.assertEqual(len(fit["other_pools"]), 1)
        self.assertEqual(fit["other_pools"][0]["pool"], "gemini")

        # 2. idle_start works symmetrically for Gemini when Gemini sits idle at 100%.
        g_idle = dict(timestamp_local="2026-12-01 10:00:00", gemini_5h_rem="1.0", gemini_5h_reset="",
                      gemini_weekly_rem="0.9", gemini_weekly_reset="w", lifetime_gemini_usd="10")
        g_used = dict(g_idle, timestamp_local="2026-12-01 12:00:00", gemini_5h_rem="0.9", gemini_5h_reset="s",
                      gemini_weekly_rem="0.875", lifetime_gemini_usd="13")
        self.assertTrue(records.idle_start(g_idle, g_used, "gemini"))
        self.assertIsNotNone(records._interval(g_idle, g_used, "gemini"))

        # 3. A low hit rate alone does not establish possible extra reuse.
        p_low = [tracker._build_call_record(100, "p1", False, "Claude Sonnet 5.5", "claude-sonnet-5-5", {2: 40000, 5: 60000, 3: 1000})]
        up = insights.cache_upside_data(p_low, tracker.agg(p_low))
        self.assertEqual(up["hit"], 60.0)
        self.assertEqual(up["overlap_value"], 0)

        # 4. top_chats_data highlights the pool pressed closest to its 5h limit on mixed chats.
        c_cl = tracker._build_call_record(100, "mix", False, "Claude Opus 5.5", "claude-opus-5-5", {2: 500000, 5: 0, 3: 0})  # $2.00 = 90% of $2.22
        c_gm = tracker._build_call_record(120, "mix", False, "Gemini 4 Neon", "gemini-4-neon", {2: 1000000, 5: 0, 3: 0})   # $3.00 = 10% of $30
        c_cl["timed"] = c_gm["timed"] = True
        tc = insights.top_chats_data([c_cl, c_gm], tracker.CAPS)
        self.assertEqual(tc["rows"][0]["pool"], "3p")
        self.assertAlmostEqual(tc["rows"][0]["pct_5h"], 100 * 2.0 / tracker.CAPS["3p_5h"])

        # 5. daily_spend_chart uses the provided budget_label instead of hardcoding Gemini.
        days = [("2026-12-10", {"cost": 10.0, "total": 10_000_000, "calls": 100, "cache_hit_pct": 88.0})]
        chart = dashboard.daily_spend_chart(days, daily_budget=17.78, budget_label="Combined daily ref budget")
        self.assertIn("Combined daily ref budget ($17.78/d)", chart)
        self.assertNotIn("Gemini daily", chart)

        # 6. speed_stats chooses ctx_model from ttft_calls, not only >=20-token speed_calls.
        short_ttft = [
            dict(tracker._build_call_record(i, "c", False, "Short Model", "short", {2: 100, 5: 0, 3: 10}),
                 timed=True, ttft_s=1.0, gen_s=0.5)
            for i in range(25)
        ]
        long_speed = [
            dict(tracker._build_call_record(100 + i, "c", False, "Long Model", "long", {2: 100, 5: 0, 3: 100}),
                 timed=True, ttft_s=2.0, gen_s=1.0)
            for i in range(6)
        ]
        sp = insights.speed_stats(short_ttft + long_speed)
        self.assertEqual(sp["trend_model"], "Long Model")
        self.assertEqual(sp["ctx_model"], "Short Model")

        # 7. findings computes cap ratios dynamically instead of hardcoding 4:1 / 2:1.
        custom = dict(gemini_5h=20.0, gemini_weekly=100.0, **{"3p_5h": 2.0, "3p_weekly": 6.0})
        with tempfile.TemporaryDirectory() as tmp, patch.object(records, "ROOT", Path(tmp)):
            records.findings("2026-12-18 12:00:00", "1.0", {"ok": True}, tracker.agg([]), [], "2026-12-18", [], [], [], "r1", custom)
            txt = (Path(tmp) / "FINDINGS.md").read_text(encoding="utf-8")
            self.assertIn("(5:1)", txt)
            self.assertIn("(3:1)", txt)

    def test_v2_decision_focused_insights(self):
        from datetime import datetime, timedelta, timezone
        now_dt = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
        now_ts = now_dt.timestamp()

        # 1. Quota exhaustion forecasts & safe daily budgets (at-risk, idle, <24h, too-early, offline)
        lq = {
            "ok": True,
            "pools": [
                {
                    "pool": "gemini", "name": "Gemini",
                    "rem_5h": 0.40, "reset_5h": "in 3h", "reset_5h_iso": (now_dt + timedelta(hours=3)).isoformat(),
                    "rem_weekly": 0.20, "reset_weekly": "in 2d", "reset_weekly_iso": (now_dt + timedelta(days=2)).isoformat(),
                },
                {
                    "pool": "3p", "name": "Claude & GPT",
                    "rem_5h": 1.0, "reset_5h": "Full · idle", "reset_5h_iso": "",
                    "rem_weekly": 1.0, "reset_weekly": "Full · idle", "reset_weekly_iso": "",
                },
            ],
        }
        fc = insights.quota_forecast(lq, tracker.CAPS, now_ts)
        self.assertTrue(fc["ok"])
        g_fc, p_fc = fc["pools"]
        # 80% used in 5 days = 16%/d -> 20% left lasts 1.25d < 2d -> at_risk; safe daily = $24 / 2d = $12/d
        self.assertEqual(g_fc["wk_status"], "at_risk")
        self.assertEqual(g_fc["safe_mode"], "daily")
        self.assertAlmostEqual(g_fc["safe_daily_usd"], 12.0, places=2)
        self.assertEqual(g_fc["s5_status"], "at_risk")
        self.assertEqual(p_fc["wk_status"], "idle")
        self.assertEqual(p_fc["safe_mode"], "idle")
        self.assertEqual(fc["headline"]["pool"], "gemini")

        # <24h reset must NOT extrapolate into a misleading /day rate
        lq_short = {
            "ok": True,
            "pools": [{
                "pool": "gemini", "name": "Gemini",
                "rem_5h": 0.98, "reset_5h": "in 4h 50m", "reset_5h_iso": (now_dt + timedelta(hours=4, minutes=50)).isoformat(),
                "rem_weekly": 0.98, "reset_weekly": "in 10h", "reset_weekly_iso": (now_dt + timedelta(hours=10)).isoformat(),
            }],
        }
        fc_short = insights.quota_forecast(lq_short, tracker.CAPS, now_ts)
        self.assertEqual(fc_short["pools"][0]["safe_mode"], "under_24h")
        self.assertEqual(fc_short["pools"][0]["wk_status"], "early")
        self.assertIn("Too early", fc_short["pools"][0]["wk_note"])
        self.assertFalse(insights.quota_forecast({"ok": False, "pools": []}, tracker.CAPS, now_ts)["ok"])

        # 2. Unusual consumption / spending spike detection + privacy & <5 days guard
        few_days = {f"2026-12-0{d}": dict(cost=10.0, calls=100, cache_hit_pct=90.0) for d in range(1, 5)}
        self.assertFalse(insights.spending_spikes(few_days, [])["ready"])

        normal_days = {f"2026-12-{d:02d}": dict(cost=10.0, calls=100, cache_hit_pct=92.0) for d in range(1, 7)}
        spike_day = "2026-12-07"
        spike_ts = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc).timestamp()
        spike_calls = [
            dict(tracker._build_call_record(spike_ts + i * 10, "secret-spike-chat", False, "Gemini 4 Neon (High)",
                                            "gemini-4-neon", {2: 100000, 5: 0, 3: 50000}), timed=True)
            for i in range(40)
        ]
        normal_days[spike_day] = tracker.agg(spike_calls)
        sp = insights.spending_spikes(normal_days, spike_calls, daily_budget=17.78)
        self.assertTrue(sp["ready"])
        self.assertIn(spike_day, sp["spike_days"])
        self.assertEqual(len(sp["spikes"]), 1)
        self.assertIn("Gemini 4 Neon (High)", sp["spikes"][0]["reason"])
        self.assertNotIn("secret-spike-chat", sp["spikes"][0]["reason"])

        # 3. Model-switching trade-offs & mid-chat switch penalty (model-neutral & insufficient-evidence guard)
        heavy_calls = [
            dict(tracker._build_call_record(now_ts - 86400 - i * 60, f"h{i//5}", False, "Gemini 4 Neon (High)",
                                            "gemini-4-neon", {2: 50000, 5: 450000, 3: 5000}, ttft_s=5.0, gen_s=2.0), timed=True)
            for i in range(30)
        ]
        light_calls = [
            dict(tracker._build_call_record(now_ts - 86400 - i * 60, f"l{i//5}", False, "Gemini 4 Hydrogen (High)",
                                            "gemini-4-hydrogen", {2: 50000, 5: 450000, 3: 5000}, ttft_s=2.5, gen_s=1.0), timed=True)
            for i in range(15)
        ]
        anchor_call = dict(heavy_calls[0], ts=now_ts - 8 * 86400)
        all_m_calls = [anchor_call] + heavy_calls + light_calls
        by_model = [
            ("Gemini 4 Neon (High)", dict(tracker.agg([anchor_call] + heavy_calls), pool="gemini", known_price=True, rates=(3.0, 0.15, 15.0))),
            ("Gemini 4 Hydrogen (High)", dict(tracker.agg(light_calls), pool="gemini", known_price=True, rates=(1.5, 0.075, 7.5))),
        ]
        to = insights.model_tradeoffs(all_m_calls, by_model, heavy_calls + light_calls, tracker.CAPS, now_ts)
        self.assertTrue(to["ready"])
        self.assertEqual(to["anchor"], "Gemini 4 Neon (High)")
        self.assertEqual(to["alternatives"][0]["model"], "Gemini 4 Hydrogen (High)")
        self.assertAlmostEqual(to["alternatives"][0]["pct_cheaper"], 50.0, places=1)
        self.assertGreater(to["alternatives"][0]["est_wk_save"], 0.0)
        to_html = dashboard.model_tradeoffs_card(to)
        self.assertIn("-50% / call", to_html)
        self.assertIn("Est. savings", to_html)

        # Single-model history must cleanly report insufficient evidence
        to_one = insights.model_tradeoffs(heavy_calls, by_model[:1], heavy_calls, tracker.CAPS, now_ts)
        self.assertFalse(to_one["ready"])
        self.assertIn("Needs more data", dashboard.model_tradeoffs_card(to_one))

        # Mid-chat switch impact (needs >=5 same & >=3 switches)
        sw_seq = []
        t0 = now_ts - 3600
        for i in range(6):
            sw_seq.append(dict(tracker._build_call_record(t0 + i * 30, "same-chat", False, "Gemini 4 Neon (High)",
                                                          "gemini-4-neon", {2: 5000, 5: 95000, 3: 500}), timed=True))
        for i in range(3):
            sw_seq.append(dict(tracker._build_call_record(t0 + 1000 + i * 100, f"sw{i}", False, "Gemini 4 Neon (High)",
                                                          "gemini-4-neon", {2: 5000, 5: 95000, 3: 500}), timed=True))
            sw_seq.append(dict(tracker._build_call_record(t0 + 1030 + i * 100, f"sw{i}", False, "Gemini 4 Neon (Medium)",
                                                          "gemini-4-neon", {2: 95000, 5: 5000, 3: 500}), timed=True))
        sw_st = insights.switch_impact_stats(sw_seq, tracker.agg)
        self.assertTrue(sw_st["ready"])
        self.assertGreater(sw_st["hit_drop_pts"], 80.0)
        self.assertGreater(sw_st["est_extra_usd"], 0.0)

        # 4. Limit stability & confidence assessment
        good_pt = dict(pool="gemini", end="2026-12-18 10:00", rate_id="r1", cap_5h=30.0, cap_weekly=120.0, ratio=4.0)
        low_pt = dict(pool="gemini", end="2026-12-18 11:00", rate_id="r1", cap_5h=18.0, cap_weekly=72.0, ratio=4.0)
        stab_hi = records.limit_stability([good_pt] * 10, tracker.CAPS, rate_id="r1")
        self.assertEqual((stab_hi[0]["status"], stab_hi[0]["confidence"]), ("Stable", "High"))
        self.assertEqual((stab_hi[1]["status"], stab_hi[1]["confidence"]), ("Needs more checks", "Low"))

        stab_warn = records.limit_stability([good_pt, low_pt, low_pt], tracker.CAPS, rate_id="r1")
        self.assertEqual((stab_warn[0]["status"], stab_warn[0]["level"]), ("Repeated shift", "warn"))

    def test_bonus_refill_detection_and_baseline_buff_nerf(self):
        import answers
        # 1. Direct visible bonus refill (same weekly reset, % left jumps up)
        prev_3p = {
            "timestamp_local": "2026-12-21 02:25:51", "quality": "complete",
            "3p_5h_rem": "0.4665", "3p_weekly_rem": "0.7332",
            "3p_5h_reset": "2026-12-21T01:30:54Z", "3p_weekly_reset": "2026-12-27T20:30:54Z",
            "lifetime_3p_usd": "11.8260",
        }
        cur_3p = {
            "timestamp_local": "2026-12-25 00:18:15", "quality": "complete",
            "3p_5h_rem": "0.9724", "3p_weekly_rem": "0.9862",
            "3p_5h_reset": "2026-12-24T23:37:16Z", "3p_weekly_reset": "2026-12-27T20:30:54Z",
            "lifetime_3p_usd": "13.2837",
        }
        r_direct = records.detect_bonus_refill(prev_3p, cur_3p, "3p", 2.22, 4.45)
        self.assertIsNotNone(r_direct)
        self.assertEqual(r_direct["kind"], "direct")
        self.assertTrue(r_direct["full_reset"])
        self.assertAlmostEqual(r_direct["pct"], 1.0 - 0.7332, places=4)

        # 2. Silent bonus refill (same weekly reset, 5h reset happened, weekly drop < 5h used)
        prev_g = {
            "timestamp_local": "2026-12-25 00:22:38", "quality": "complete",
            "gemini_5h_rem": "0.98347521", "gemini_weekly_rem": "0.99586880",
            "gemini_5h_reset": "2026-12-24T23:36:59Z", "gemini_weekly_reset": "2026-12-31T18:36:59Z",
            "lifetime_gemini_usd": "311.2130",
        }
        cur_g = {
            "timestamp_local": "2026-12-25 10:36:47", "quality": "complete",
            "gemini_5h_rem": "0.91417950", "gemini_weekly_rem": "0.97854489",
            "gemini_5h_reset": "2026-12-25T07:51:23Z", "gemini_weekly_reset": "2026-12-31T18:36:59Z",
            "lifetime_gemini_usd": "313.8393",
        }
        r_silent = records.detect_bonus_refill(prev_g, cur_g, "gemini", 30.0, 120.0)
        self.assertIsNotNone(r_silent)
        self.assertEqual(r_silent["kind"], "silent")
        self.assertTrue(r_silent["full_reset"])
        self.assertAlmostEqual(r_silent["usd"], 0.4957, places=2)

        # Must suppress the false implied-cap alert in _check_pool_window
        notes = []
        alert, _ = tracker._check_pool_window(
            notes, "Gemini", prev_g, cur_g,
            "gemini_5h_rem", "gemini_weekly_rem", "gemini_5h_reset", "gemini_weekly_reset",
            "lifetime_gemini_usd", 30.0, 120.0,
        )
        self.assertFalse(alert)
        self.assertTrue(any("bonus quota refill" in n.lower() for n in notes))

        # Tiny rounding noise must NOT trigger a bonus refill
        tiny_after = dict(prev_g, gemini_weekly_rem="0.99590000")
        self.assertIsNone(records.detect_bonus_refill(prev_g, tiny_after, "gemini", 30.0, 120.0))

        # 3. Baseline comparison: Tracking -> Steady -> Nerf -> Buff
        base = [dict(pool="gemini", end=f"2026-12-1{i} 10:00", cap_5h=30.0, cap_weekly=120.0) for i in range(1, 5)]
        self.assertEqual(records.baseline_comparison(base, tracker.CAPS, "2026-12-25")[0]["status"], "Tracking")
        steady = base + [dict(pool="gemini", end=f"2026-12-2{i} 10:00", cap_5h=30.5, cap_weekly=122.0) for i in (5, 6)]
        self.assertEqual(records.baseline_comparison(steady, tracker.CAPS, "2026-12-25")[0]["status"], "Holding steady")
        nerf = base + [dict(pool="gemini", end=f"2026-12-2{i} 10:00", cap_5h=20.0, cap_weekly=80.0) for i in (5, 6)]
        self.assertEqual(records.baseline_comparison(nerf, tracker.CAPS, "2026-12-25")[0]["status"], "Possible nerf")
        buff = base + [dict(pool="gemini", end=f"2026-12-2{i} 10:00", cap_5h=40.0, cap_weekly=160.0) for i in (5, 6)]
        res_buff = records.baseline_comparison(buff, tracker.CAPS, "2026-12-25")
        self.assertEqual(res_buff[0]["status"], "Possible buff")
        self.assertFalse(res_buff[0]["mixed_rates"])
        stab = [dict(pool="gemini", cur_count=2, matched_cur=2, med_5h_cur=40.0, med_wk_cur=160.0)]
        html = answers.baseline_and_resets(res_buff, [r_direct, r_silent], stability=stab)
        self.assertIn("Buff or nerf since 25 Dec 2026?", html)
        self.assertIn("Possible buff", html)
        self.assertIn("2/2 matched", html)
        self.assertIn("ratio 4.00×", html)
        self.assertIn("Bonus quota resets", html)
        self.assertIn("2 detected", html)

        # Mixed price-table IDs are surfaced honestly without dropping baseline history
        mixed = ([dict(pool="gemini", end=f"2026-12-1{i} 10:00", cap_5h=30.0, cap_weekly=120.0, ratio=4.0, rate_id="old") for i in range(1, 3)]
                 + [dict(pool="gemini", end=f"2026-12-2{i} 10:00", cap_5h=30.0, cap_weekly=120.0, ratio=4.0, rate_id="new") for i in (5, 6)])
        res_mixed = records.baseline_comparison(mixed, tracker.CAPS, "2026-12-25")
        self.assertTrue(res_mixed[0]["mixed_rates"])
        self.assertIn("multiple price-table updates", answers.baseline_and_resets(res_mixed, []))

        # Active repeated-shift streak overrides a green "Holding steady" baseline pill
        stab_streak = [dict(
            pool="gemini", cur_count=7, matched_cur=4, med_5h_cur=30.0, med_wk_cur=120.0,
            streak=("lower", 2, dict(cap_5h=13.77, cap_weekly=61.50)),
        )]
        streak_html = answers.baseline_and_resets(res_mixed, [], stability=stab_streak)
        self.assertIn("Repeated shift", streak_html)
        self.assertIn("Recent streak", streak_html)
        self.assertIn("2 lower in a row", streak_html)
        self.assertNotIn("pill-mint\">Holding steady", streak_html)

        # Ratio shifted surfaces its own pill instead of staying "Tracking"
        ratio_pts = base + [dict(pool="gemini", end=f"2026-12-2{i} 10:00", cap_5h=20.0, cap_weekly=160.0) for i in (5, 6)]
        res_ratio = records.baseline_comparison(ratio_pts, tracker.CAPS, "2026-12-25")
        self.assertEqual(res_ratio[0]["status"], "Ratio shifted")
        self.assertIn("pill-sun\">Ratio shifted", answers.baseline_and_resets(res_ratio, []))

        # Cap trend chart passed to render_html appears on the Quota tab
        trend_snippet = records.trend_html(mixed, tracker.CAPS, rate_id="new")
        rendered = tracker.render_html(
            datetime(2026, 12, 25, 12, 0), "1.6.4", {"ok": False, "reason": "offline", "detail": ""},
            tracker.agg([]), [], {}, {"active_days": 0, "rest_days": 0, "today_excluded": False,
                                      "mean_cal_usd": 0.0, "med_cal_usd": 0.0, "peak_day": "12-25", "peak_usd": 0.0},
            [], [], False, trends=trend_snippet,
        )
        self.assertIn("Recent readings", rendered)

        # Public report env blocks payment flags even if called directly
        with patch.dict("os.environ", {"AGY_PUBLIC_REPORT": "1"}):
            with self.assertRaises(SystemExit):
                tracker.parse_args(["--paid-inr", "489"])
            with self.assertRaises(SystemExit):
                tracker.parse_args(["--total-paid-inr", "978"])

        # --baseline validation
        self.assertEqual(tracker.parse_args(["--baseline", "2026-12-25"]).baseline, "2026-12-25")
        with self.assertRaises(SystemExit):
            tracker.parse_args(["--baseline", "not-a-date"])

    def test_cache_vs_overall_baseline_replaces_zero_cache_stretch(self):
        now_ts = datetime(2026, 12, 25, 12, 0).timestamp()
        # 1M input tokens at Gemini Neon ($3.00 fresh / $0.15 cache / $15.00 out):
        # At 92% overall baseline: expected input cost = 0.08*3 + 0.92*0.15 = $0.378
        # Better chat (96% cache): actual input cost = 0.04*3 + 0.96*0.15 = $0.264 -> saved $0.114
        # Worse chat (80% cache):  actual input cost = 0.20*3 + 0.80*0.15 = $0.720 -> extra $0.342
        better = dict(tracker._build_call_record(
            now_ts, "c1", False, "Gemini 4 Neon (High)", "gemini-4-neon",
            {2: 40_000, 5: 960_000, 3: 1_000}), timed=True)
        worse = dict(tracker._build_call_record(
            now_ts - 86400, "c2", False, "Gemini 4 Neon (High)", "gemini-4-neon",
            {2: 200_000, 5: 800_000, 3: 1_000}), timed=True)
        cmp_better = insights.cache_vs_baseline([better], 92.0)
        self.assertAlmostEqual(cmp_better["diff_pts"], 4.0, places=2)
        self.assertAlmostEqual(cmp_better["saved_usd"], 0.114, places=3)
        cmp_worse = insights.cache_vs_baseline([worse], 92.0)
        self.assertAlmostEqual(cmp_worse["diff_pts"], -12.0, places=2)
        self.assertAlmostEqual(cmp_worse["saved_usd"], -0.342, places=3)

        stats = tracker.agg([better, worse])
        card = dashboard.cache_efficiency_card(
            stats, None, None, None,
            cache_vs_overall=dict(overall_pct=92.0, today=cmp_better, week=cmp_worse),
        )
        self.assertNotIn("budget stretch", card)
        self.assertIn("overall average", card)
        self.assertIn("less than at your 92.0% average", card)
        self.assertIn("more than at your 92.0% average", card)
        _, reuse_facts = insights.cache_panel([better, worse], stats, tracker.agg)
        self.assertFalse(any("stretched" in f for f in reuse_facts))
        self.assertTrue(any("Overall input cache hit rate" in f for f in reuse_facts))
        top = insights.top_chats_data([better, worse], tracker.CAPS, baseline_pct=92.0)
        self.assertEqual(top["rows"][0]["cache_vs"]["baseline_pct"], 92.0)

    def test_repo_review_fixes(self):
        # 1. Empty new rate_id keeps watching an active streak from the prior price set,
        #    and clears once a normal check arrives at the new rate_id.
        old_low = [
            dict(pool="gemini", rate_id="old", cap_5h=17.0, cap_weekly=51.0, ratio=3.0, end="2026-12-25 22:48"),
            dict(pool="gemini", rate_id="old", cap_5h=14.0, cap_weekly=61.0, ratio=4.3, end="2026-12-25 22:54"),
        ]
        rep = records.repeated_shifts(old_low, tracker.CAPS, rate_id="new")
        self.assertIn("gemini", rep)
        self.assertEqual(rep["gemini"][1], 2)
        stab = records.limit_stability(old_low, tracker.CAPS, rate_id="new")
        self.assertEqual(stab[0]["status"], "Repeated shift")
        self.assertIn("previous price set", stab[0]["summary"])
        recovered = old_low + [
            dict(pool="gemini", rate_id="new", cap_5h=30.0, cap_weekly=120.0, ratio=4.0, end="2026-12-25 23:30"),
        ]
        self.assertNotIn("gemini", records.repeated_shifts(recovered, tracker.CAPS, rate_id="new"))

        # 2. A 5h-only limit cut must NOT be reported as a silent weekly bonus refill.
        before_cut = {
            "timestamp_local": "2026-12-25 00:00:00", "quality": "complete", "rate_id": "r1",
            "gemini_5h_rem": "0.90", "gemini_weekly_rem": "0.70",
            "gemini_5h_reset": "2026-12-25T02:00:00Z", "gemini_weekly_reset": "2026-12-31T18:00:00Z",
            "lifetime_gemini_usd": "100.00",
        }
        # New 5h window: user spends $5 on phone. Weekly drops $5 ($5/$120 = 0.04167 -> 0.65833),
        # but 5h cap was cut to $15 so 5h drops 33.33% (-> 0.66667, looks like $10 at $30 ref).
        after_cut = {
            "timestamp_local": "2026-12-25 06:00:00", "quality": "complete", "rate_id": "r1",
            "gemini_5h_rem": "0.66666667", "gemini_weekly_rem": "0.65833333",
            "gemini_5h_reset": "2026-12-25T10:00:00Z", "gemini_weekly_reset": "2026-12-31T18:00:00Z",
            "lifetime_gemini_usd": "105.00",
        }
        self.assertIsNone(records.detect_bonus_refill(before_cut, after_cut, "gemini", 30.0, 120.0))

        # 3. Tiny negative baseline diff formats as 0.0%, never -0.0%.
        pts = (
            [dict(pool="gemini", end=f"2026-12-1{i} 10:00", cap_5h=30.0002, cap_weekly=120.002) for i in range(1, 4)]
            + [dict(pool="gemini", end=f"2026-12-2{i} 10:00", cap_5h=29.9999, cap_weekly=119.999) for i in (5, 6)]
        )
        b_res = records.baseline_comparison(pts, tracker.CAPS, "2026-12-25")[0]
        self.assertNotIn("-0.0%", b_res["verdict"])
        self.assertIn("0.0% 5h, 0.0% weekly", b_res["verdict"])

        # 4. spending_spikes excludes undated calls (timed=False) from spike-day attribution.
        from datetime import timezone
        normal_days = {f"2026-12-{d:02d}": dict(cost=10.0, calls=100, cache_hit_pct=92.0) for d in range(1, 7)}
        spike_ts = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc).timestamp()
        timed_calls = [
            dict(tracker._build_call_record(spike_ts + i, "c_real", False, "Gemini 4 Neon (High)",
                                            "gemini-4-neon", {2: 100000, 5: 0, 3: 50000}), timed=True)
            for i in range(30)
        ]
        undated_calls = [
            dict(tracker._build_call_record(spike_ts + 500 + i, "c_undated", False, "Claude Opus 5.5 (High)",
                                            "claude-opus-5-5", {2: 500000, 5: 0, 3: 100000}), timed=False)
            for i in range(20)
        ]
        normal_days["2026-12-07"] = tracker.agg(timed_calls)
        sp = insights.spending_spikes(normal_days, timed_calls + undated_calls, daily_budget=17.78)
        self.assertIn("Gemini 4 Neon (High)", sp["spikes"][0]["reason"])
        self.assertNotIn("Claude Opus", sp["spikes"][0]["reason"])

        # 5. FINDINGS.md uses "### Most-used models" heading instead of stale pace-fit heading.
        with tempfile.TemporaryDirectory() as tmp, patch.object(records, "ROOT", Path(tmp)):
            records.findings(
                "2026-12-25 23:00:00", "1.6.4", {"ok": True}, tracker.agg([]), [],
                "2026-12-25", [], [], [], "r1", tracker.CAPS,
                model_lines=["Gemini Helium (High) · 10 calls in active weekly quotas"],
            )
            txt = (Path(tmp) / "FINDINGS.md").read_text(encoding="utf-8")
            self.assertIn("### Most-used models", txt)
            self.assertNotIn("Will my usual pace fit each model?", txt)

    def test_repo_audit_edge_cases(self):
        import dashboard
        import observations
        from datetime import timezone

        # 1. Direct bonus refill still detected even when a local DB hiccup marked quality=partial.
        b = dict(timestamp_local="2026-12-25 10:00:00", quality="partial",
                 gemini_weekly_reset="2027-01-01T00:00:00Z", gemini_weekly_rem="0.50",
                 gemini_5h_reset="2026-12-25T15:00:00Z", gemini_5h_rem="0.50")
        a = dict(b, timestamp_local="2026-12-25 11:00:00", quality="complete", gemini_weekly_rem="1.00")
        hit = records.detect_bonus_refill(b, a, "gemini", 30.0, 120.0)
        self.assertIsNotNone(hit)
        self.assertTrue(hit["full_reset"])

        # 2. Missing 5h reset time on a spent meter yields s5_status='unknown', not 'idle'.
        now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc).timestamp()
        fc = insights.quota_forecast(
            dict(ok=True, pools=[dict(
                pool="gemini", name="Gemini",
                rem_5h=0.45, reset_5h="—", reset_5h_iso="",
                rem_weekly=0.80, reset_weekly="Jan 01", reset_weekly_iso="2027-01-01T00:00:00Z",
            )]),
            tracker.CAPS, now,
        )
        self.assertEqual(fc["pools"][0]["s5_status"], "unknown")

        # 3. All-unpriced calls return saved_usd=None in cache_vs_baseline and pause dollar diff in weekly_explanations.
        u = dict(tracker._build_call_record(now - 60, "u1", False, "Future Model", "future-model",
                                            {2: 50000, 5: 50000, 3: 1000}), timed=True)
        cv = insights.cache_vs_baseline([u], 90.0)
        self.assertIsNone(cv["saved_usd"])
        we = insights.weekly_explanations([u], [u], True, tracker.agg, tracker.CAPS)
        self.assertIn("unpriced", we["headline"].lower())
        self.assertFalse(we["pools"][0]["priced"])

        # 4. daily_spend_chart hides the budget legend entry when daily_budget <= 0.
        days = [("2026-12-25", {"cost": 5.0, "total": 1000, "calls": 10, "cache_hit_pct": 90.0})]
        self.assertNotIn("$0.00/d", dashboard.daily_spend_chart(days, daily_budget=0.0))

        # 5. usage_periods checks global earliest record, not per-pool first call.
        wk_end = now + 3 * 86400
        old_end = wk_end - 7 * 86400
        live = dict(ok=True, pools=[
            dict(pool="gemini", name="Gemini", rem_5h=1.0, reset_5h="", reset_5h_iso="",
                 rem_weekly=0.9, reset_weekly="", reset_weekly_iso=datetime.fromtimestamp(wk_end, tz=timezone.utc).isoformat()),
            dict(pool="3p", name="Claude & GPT", rem_5h=1.0, reset_5h="", reset_5h_iso="",
                 rem_weekly=0.9, reset_weekly="", reset_weekly_iso=datetime.fromtimestamp(wk_end, tz=timezone.utc).isoformat()),
        ])
        hist = [dict(
            timestamp_local=datetime.fromtimestamp(old_end - 3600).strftime("%Y-%m-%d %H:%M:%S"),
            **{"3p_weekly_reset": datetime.fromtimestamp(old_end, tz=timezone.utc).isoformat()},
        )]
        early_gem = dict(tracker._build_call_record(old_end - 10 * 86400, "g0", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 1000, 5: 0, 3: 100}), timed=True)
        later_3p_old = dict(tracker._build_call_record(old_end - 6 * 86400, "c0", False, "Claude Opus 5.5 (High)", "claude-opus-5-5", {2: 1000, 5: 0, 3: 100}), timed=True)
        later_3p_new = dict(tracker._build_call_record(now - 3600, "c1", False, "Claude Opus 5.5 (High)", "claude-opus-5-5", {2: 1000, 5: 0, 3: 100}), timed=True)
        periods, _, _, _, _, _ = insights.usage_periods([early_gem, later_3p_old, later_3p_new], now, live, hist, tracker.agg, tracker.CAPS, True)
        p3 = next(p for p in periods["pools"] if p["key"] == "3p")
        self.assertIn("previous", p3["weekly"])
        self.assertEqual(p3["weekly"]["previous"]["calls"], 1)

        # 6. journal deduplicates Bonus reset events across cap updates.
        with tempfile.TemporaryDirectory() as tmp, patch.object(records, "ROOT", Path(tmp)):
            d1 = dict(alerts=[], cautions=[], timeline=[
                ("2026-12-25 10:00", "Bonus reset", "Gemini · full refill (est. +$40.00 / +33.3%, weekly reset unchanged)")
            ])
            observations.journal(d1, now, save=True)
            d2 = dict(alerts=[], cautions=[], timeline=[
                ("2026-12-25 10:00", "Bonus reset", "Gemini · full refill (est. +$45.00 / +33.3%, weekly reset unchanged)")
            ])
            observations.journal(d2, now, save=True)
            self.assertEqual(sum(k == "Bonus reset" for _, k, _ in d2["timeline"]), 1)

    def test_december_review_fixes(self):
        # 1. Cross-pool model switches do not count as wasted prompt cache.
        gem = dict(tracker._build_call_record(100.0, "c1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 5000, 5: 10000, 3: 500}), timed=True)
        cld = dict(tracker._build_call_record(120.0, "c1", False, "Claude Opus 5.5 (High)", "claude-opus-5-5", {2: 12000, 5: 0, 3: 500}), timed=True)
        grp = insights.reuse_groups([gem, cld])
        self.assertEqual(grp["After a model or effort switch"], [])
        self.assertEqual(insights.switch_impact_stats([gem, cld], tracker.agg)["switch_count"], 0)

        # 2. Direct bonus refill enforces a small dollar floor on 3P ($4.45/wk).
        before = dict(timestamp_local="2026-12-25 10:00:00", **{"3p_5h_reset": "a", "3p_weekly_reset": "w", "3p_5h_rem": 0.9, "3p_weekly_rem": 0.800})
        after_wiggle = dict(before, timestamp_local="2026-12-25 10:05:00", **{"3p_weekly_rem": 0.803})
        after_real = dict(before, timestamp_local="2026-12-25 10:05:00", **{"3p_weekly_rem": 0.850})
        self.assertIsNone(records.detect_bonus_refill(before, after_wiggle, "3p", 2.22, 4.45))
        self.assertIsNotNone(records.detect_bonus_refill(before, after_real, "3p", 2.22, 4.45))

        # 3. public_findings strips any INR line defensively.
        raw = "# Report\n\n- Lifetime API value: $100\n- At ₹85/USD, value is ₹8,500.\n\n<!-- end automatic summary -->\n\nPrivate note\n"
        pub = records.public_findings(raw)
        self.assertNotIn("₹", pub)
        self.assertNotIn("Private note", pub)
        self.assertIn("$100", pub)

        # 4. cache_vs_baseline keeps hit_pct and saved_usd on the same priced call set.
        unpriced = dict(tracker._build_call_record(140.0, "c2", False, "Future X", "future-x", {2: 1000, 5: 99000, 3: 100}), timed=True)
        priced = dict(tracker._build_call_record(150.0, "c2", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 50000, 5: 50000, 3: 100}), timed=True)
        cmp = insights.cache_vs_baseline([unpriced, priced], 80.0)
        self.assertAlmostEqual(cmp["hit_pct"], 50.0, places=3)
        self.assertLess(cmp["saved_usd"], 0.0)

        # 5. repricing survives corrupt JSON safely.
        with tempfile.TemporaryDirectory() as tmp:
            rdir = Path(tmp) / "archive" / "rates"
            rdir.mkdir(parents=True)
            (rdir / "abcdef0123456789.json").write_text("{broken", encoding="utf-8")
            self.assertEqual(insights.repricing([priced], "abcdef0123456789", "1111111111111111", Path(tmp)),
                             "Previous rate file unreadable.")

        # 6. Past reset timestamp does not fabricate a full 7-day elapsed forecast.
        past_iso = datetime.fromtimestamp(1000.0, tz=timezone.utc).isoformat()
        fc = insights.quota_forecast(dict(ok=True, pools=[
            dict(pool="gemini", name="Gemini", rem_5h=0.5, reset_5h="", reset_5h_iso=past_iso,
                 rem_weekly=0.5, reset_weekly="", reset_weekly_iso=past_iso),
        ]), tracker.CAPS, 2000.0)
        self.assertEqual(fc["pools"][0]["wk_status"], "unknown")
        self.assertEqual(fc["pools"][0]["s5_status"], "unknown")

        # 7. model_tradeoffs_card uses accurate anchor wording and cycle label.
        to_html = dashboard.model_tradeoffs_card(dict(
            ready=True, pool_label="Gemini", anchor="Gemini 4 Neon (High)", anchor_avg=0.05,
            anchor_rates=(3.0, 0.3, 12.0), anchor_calls=100,
            alternatives=[dict(
                model="Gemini Helium (High)", calls=50, avg_cost=0.02, pct_cheaper=60.0,
                rates=(1.0, 0.1, 4.0), list_ratio=0.33, med_tps=None, tps_ratio=None,
                med_ttft=None, ttft_delta=None, est_wk_save=None, est_wk_cap_pct=None, shift_calls=0,
            )],
        ))
        self.assertIn("Need 20 calls on Gemini 4 Neon (High)", to_html)
        self.assertIn("in/cache/out", to_html)
