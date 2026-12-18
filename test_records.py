import json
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


class AnalysisTests(unittest.TestCase):
    def call(self, ts=0, cid="a", name="Gemini 4 Neon (Medium)", fresh=100, cached=900):
        rec = tracker._build_call_record(ts,cid,False,name,"",{2:fresh,5:cached,3:100,9:40,10:60},100000)
        rec["timed"] = True
        return rec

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
        self.assertIn("75%", dashboard.week_pattern(week))

    def test_overview_missing_or_incomplete_history(self):
        summary = insights.analyze([], {}, [], 0, tracker.agg, tracker.CAPS, 0, None, 85)
        empty = dashboard.overview_cards(summary, tracker.agg([]), 0, None, 85, "")
        self.assertIn("No recorded calls", empty)
        self.assertNotIn("0.0×", empty)
        calls = [self.call(1), dict(self.call(2), timed=False), dict(self.call(3), known_price=False)]
        week = insights.overview_week(calls, [], calls, 4, tracker.CAPS, tracker.agg)
        self.assertEqual(week["excluded"], 2)
        self.assertEqual(week["pools"][0]["cost"], calls[0]["cost"])
        self.assertNotIn("vs prior", dashboard.week_pattern(week))
        self.assertFalse(week["days"])
        self.assertNotIn("below", dashboard.week_limits(week))

    def test_overview_pool_and_chat_comparisons(self):
        prior = [dict(self.call(insights.WEEK, "unchanged"), cost=10)]
        recent = [dict(self.call(insights.WEEK+1, "unchanged"), cost=7),
                  dict(self.call(insights.WEEK+2, "secret-chat"), cost=10),
                  dict(self.call(insights.WEEK+3, "helper"), pool="3p", cost=2, is_sub=True)]
        week = insights.overview_week([self.call(0)]+prior+recent, prior, recent,
                                      2*insights.WEEK, tracker.CAPS, tracker.agg)
        self.assertEqual([p["cost"] for p in week["pools"]], [2, 17])
        self.assertIn("Claude &amp; GPT was $0.22 below", dashboard.week_limits(week))
        text = dashboard.week_pattern(week)
        self.assertIn("One chat drove the rise", text)
        self.assertIn("$10.00 to $9.00", text)
        self.assertNotIn("secret-chat", text)

    def test_overview_model_and_plan(self):
        a = dict(self.call(1), model="<top>", ttft_s=2, gen_s=1)
        b = dict(a, ts=insights.WEEK+1, ttft_s=1, total=a["total"]*2)
        group = [self.call(0)] + [a]*10 + [b]*10
        stats = tracker.agg(group)
        analysis = insights.analyze(group, {}, [("<top>", dict(tracker.agg(group[1:]), pool="gemini", known_price=True))], 2*insights.WEEK,
                                    tracker.agg, tracker.CAPS, 20, 500, 85)
        text = dashboard.overview_cards(analysis, stats, 20, 500, 85, "")
        self.assertIn("&lt;top&gt;", text)
        self.assertIn("100% more tokens", text)
        self.assertIn("1.00s", text)
        self.assertIn("3.4× your ₹500", text)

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
        self.assertEqual(dashboard.peak_visual([]), "")
        self.assertIn("43.3%", dashboard.peak_visual(peaks))

    def test_chat_span_is_separate_from_peak(self):
        cs = [dict(self.call(t, "private"), cost=15) for t in (100, 18100, 18101)]
        top = insights.top_chats_data(cs, tracker.CAPS)
        r = top["rows"][0]
        self.assertEqual((r["span"], r["peak"], r["cost"]), (18001, 30, 45))
        self.assertNotIn("private", dashboard.top_chats_visual(top))
        for c in cs:
            c["timed"] = False
        self.assertIn("Peak unavailable", dashboard.top_chats_visual(insights.top_chats_data(cs, tracker.CAPS)))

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
            return dashboard.model_changes_visual(changes)
        self.assertIn("100 → 50", compare(10))
        self.assertIn("1.50 → 0.00", compare(10))
        self.assertNotIn("Tokens/sec", compare(9))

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
            _, _, diag = tracker.scan_all_calls({}, now)
            data = diag["step_stats"]["by_model"]["Model #1"]
            self.assertEqual(data["recent"], {"turns": 1, "tools": 1})
            self.assertEqual(data["prior"], {"turns": 1})
            self.assertEqual(data["turns"], 4)

    def test_cache_reuse_is_bounded_by_previous_input(self):
        cs = [self.call(1), self.call(2, name="Gemini 4 Neon (High)", fresh=3000, cached=400),
              self.call(3, cid="new", fresh=5000, cached=0)]
        up = insights.cache_upside_data(cs, tracker.agg(cs), tracker.CAPS)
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
        text = dashboard.speed_section_visual(insights.speed_stats([c, c, dict(c, gen_s=None)]))
        self.assertIn("2 measured calls", text)
        self.assertIn("Median of 3 calls", text)

    def test_cost_explanation_reconciles(self):
        old = tracker.agg([self.call()])
        new = tracker.agg([self.call(fresh=500),self.call(cached=0)])
        parts = dict(insights.drivers(old,new))
        self.assertAlmostEqual(sum(parts.values()),new["cost"]-old["cost"])
        self.assertAlmostEqual(parts["call volume"],old["cost"])
        self.assertAlmostEqual(parts["thinking per call"],0)

    def test_cache_repricing(self):
        calls = [self.call(), self.call(name="Gemini 4 Hydrogen")]
        prices = dict(insights.cache_scenarios(calls))
        self.assertAlmostEqual(prices[0],tracker.agg(calls)["cost_uncached"])
        self.assertAlmostEqual(prices[90],tracker.agg(calls)["cost"])
        self.assertAlmostEqual(prices[100],(.15+.075)*.001+(15+7.5)*.0001)

    def test_gaps_and_context(self):
        calls = [self.call(),self.call(30,cid="b"),self.call(300),self.call(600,name="Claude Opus 5.5"),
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
        self.assertIn("No observations",a["score"])
        self.assertNotIn("<script>",insights.table(["Name"],[["<script>"]]))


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
        fit_html = dashboard.chat_fit_visual(fit)
        self.assertIn("How many chats fit in one limit?", fit_html)

        up = insights.cache_upside_data(calls, tracker.agg(calls), tracker.CAPS)
        self.assertEqual(len(up["rows"]), 4)
        self.assertGreater(up["rows"][-1]["stretch"], 1.0)
        miss_keys = {p["key"] for p in up["miss_parts"]}
        self.assertTrue({"first_turn", "model_switch", "new_turn"}.issubset(miss_keys))
        up_html = dashboard.cache_upside_visual(up)
        self.assertIn("How far better caching stretches your quota", up_html)
        self.assertNotIn("Without cache", up_html)

        # Empty-input safety for all new visuals
        self.assertIsNone(insights.chat_fit_stats([], tracker.CAPS))
        self.assertIsNone(insights.cache_upside_data([], tracker.agg([]), tracker.CAPS))
        self.assertEqual(dashboard.chat_fit_visual(None), "")
        self.assertEqual(dashboard.cache_upside_visual(None), "")
        self.assertIn("Two full weeks", dashboard.weekly_visual(insights.weekly_summary([], 0, tracker.agg)))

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

        # 2. High cache hit (>=97% and >=99.5%) must only show targets strictly better than current.
        c97 = tracker._build_call_record(100, "h1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 30000, 5: 970000, 3: 2000})
        up97 = insights.cache_upside_data([c97], tracker.agg([c97]), tracker.CAPS)
        self.assertEqual([r["pct"] for r in up97["rows"][1:]], [98.0, 99.0])
        self.assertNotIn("96%", dashboard.cache_upside_visual(up97))

        c995 = tracker._build_call_record(100, "h2", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 5000, 5: 995000, 3: 2000})
        up995 = insights.cache_upside_data([c995], tracker.agg([c995]), tracker.CAPS)
        self.assertEqual(len(up995["rows"]), 1)
        self.assertIn("Already near ceiling", dashboard.cache_upside_visual(up995))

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
        # Weekday chart
        wd_html = dashboard.weekday_rhythm([10, 20, 5, 15, 30, 12, 8], [100, 200, 50, 150, 300, 120, 80])
        self.assertIn("Day-of-week rhythm", wd_html)
        self.assertIn("Busiest: Fri", wd_html)
        self.assertEqual(dashboard.weekday_rhythm([0]*7, [0]*7), "")

        # Model mix donut + ranked bars
        mix_html = dashboard.model_mix_visual([("Model A", 80.0, 500, 1000, 2000), ("Model B", 20.0, 100, 500, 500)], 100.0, 600)
        self.assertIn("TOP MODEL", mix_html)
        self.assertIn("80%", mix_html)

        # Dual daily spend + cache trend & cost per 1M efficiency chart
        days = [
            ("2026-12-10", {"cost": 10.0, "total": 10_000_000, "calls": 100, "cache_hit_pct": 88.0}),
            ("2026-12-11", {"cost": 0.0, "total": 0, "calls": 0, "cache_hit_pct": 0.0}),
            ("2026-12-12", {"cost": 25.0, "total": 50_000_000, "calls": 400, "cache_hit_pct": 96.0}),
        ]
        dsc_html = dashboard.daily_spend_cache_chart(days, daily_budget=17.14)
        self.assertIn("Cache % trend", dsc_html)
        self.assertIn("88%–96%", dsc_html)
        eff_html = dashboard.cost_efficiency_chart(days)
        self.assertIn("Cost per 1M tokens over time", eff_html)
        self.assertIn("Best $0.50", eff_html)
        self.assertEqual(dashboard.daily_spend_cache_chart([]), "")
        self.assertEqual(dashboard.cost_efficiency_chart(days[:1]), "")

    def test_v041_chart_polish_and_edge_cases(self):
        import dashboard
        # 1. Cumulative chart honors plan_cost in title and paints PLAN pill after polyline.
        cum_html = dashboard.cumulative_value_chart([("2026-12-01", 30.0), ("2026-12-02", 80.0)], plan_cost=40.0)
        self.assertIn("vs. $40/mo plan", cum_html)
        self.assertGreater(cum_html.index("$40 PLAN"), cum_html.index("<polyline"))

        # 2. 14-day spend/cache chart avoids adjacent last-2 X labels and paints CAP pill on top.
        days14 = [
            (f"2026-12-{d:02d}", {"cost": 12.0 + (d % 4), "total": 20_000_000, "calls": 100, "cache_hit_pct": 90.0 + (d % 5)})
            for d in range(1, 15)
        ]
        dsc14 = dashboard.daily_spend_cache_chart(days14, daily_budget=17.14)
        self.assertIn(">12-14</text>", dsc14)
        self.assertNotIn(">12-13</text>", dsc14)
        self.assertGreater(dsc14.index("$17/D CAP"), dsc14.rindex("<polyline"))

        # 3. Cost efficiency chart paints AVG pill after polyline.
        eff = dashboard.cost_efficiency_chart(days14)
        self.assertGreater(eff.index("AVG $"), eff.index("<polyline"))

        # 4. Weekday chart distinguishes tiny sub-$1 spend from $0.
        wd = dashboard.weekday_rhythm([0.0, 0.30, 12.0, 0.0, 5.0, 0.0, 0.0], [0, 3, 120, 0, 50, 0, 0])
        self.assertIn(">&lt;$1</text>", wd)
        self.assertIn(">$0</text>", wd)

        # 5. Model mix: 5 models shown directly (no "Other (1)"); singular wording; zero-thinking omits empty bar.
        five = [(f"M{i}", 10.0 - i, 10, 0, 100) for i in range(5)]
        mix5 = dashboard.model_mix_visual(five, sum(x[1] for x in five), 50)
        self.assertIn("M4", mix5)
        self.assertNotIn("Other (1)", mix5)
        mix1 = dashboard.model_mix_visual([("Solo", 5.0, 1, 0, 100)], 5.0, 1)
        self.assertIn("1 model · 1 call", mix1)
        self.assertNotIn("width:0.0%;background:var(--purple)", mix1)

        # 6. trend_html outlier suppresses colliding $0 tick, shows date ticks, preserves polyline count.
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
        tc_html = dashboard.top_chats_visual(tc)
        self.assertIn("Your biggest chats (anonymous)", tc_html)
        self.assertNotIn("secret-cid", tc_html)
        self.assertNotIn("secret-sub", tc_html)

        # Subagent split: main + subagent counts & clean 0-subagent handling.
        sp = insights.subagent_split_data(calls)
        self.assertEqual((sp["main_calls"], sp["sub_calls"]), (4, 1))
        sp_html = dashboard.subagent_split_visual(sp)
        self.assertIn("Main chats vs. subagents", sp_html)
        sp_main_only = dashboard.subagent_split_visual(insights.subagent_split_data([c_q]))
        self.assertIn("Main chats only", sp_main_only)
        self.assertNotIn("background:var(--lav)\"></div>", sp_main_only)

        # Context depth: all 4 buckets populated, peak >= 270k.
        cd = insights.context_depth_data(calls)
        self.assertEqual([t["calls"] for t in cd["tiers"]], [2, 1, 1, 1])
        self.assertEqual(cd["peak_ctx"], 270000)
        cd_html = dashboard.context_depth_visual(cd)
        self.assertIn("How deep your chats get", cd_html)
        self.assertIn("Peak 270.0K", cd_html)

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
        self.assertEqual(dashboard.top_chats_visual(None), "")
        self.assertEqual(dashboard.subagent_split_visual(None), "")
        self.assertEqual(dashboard.context_depth_visual(None), "")

    def test_v051_audit_fixes(self):
        import dashboard
        # 1. Mixed expensive+cheap models: proportional cache upside is strictly cheaper than cur_cost.
        hi = tracker._build_call_record(100, "c1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 50000, 5: 950000, 3: 5000})
        lo = tracker._build_call_record(200, "c2", False, "Gemini 3.5 Flash Lite", "gemini-3.5-flash-lite", {2: 500000, 5: 500000, 3: 5000})
        hi["timed"] = lo["timed"] = True
        up = insights.cache_upside_data([hi, lo], tracker.agg([hi, lo]), tracker.CAPS)
        self.assertGreater(len(up["rows"]), 1)
        for row in up["rows"][1:]:
            self.assertLess(row["cost"], up["cur_cost"])
            self.assertGreater(row["stretch"], 1.0)

        # 2. Warm 10-min follow-up with 95% cache reuse is new_turn, NOT cold_break.
        w1 = tracker._build_call_record(1000, "warm", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 50000, 5: 0, 3: 1000})
        w2 = tracker._build_call_record(1600, "warm", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 25000, 5: 475000, 3: 1000})
        w1["timed"] = w2["timed"] = True
        up_w = insights.cache_upside_data([w1, w2], tracker.agg([w1, w2]), tracker.CAPS)
        miss_keys = {p["key"] for p in up_w["miss_parts"]}
        self.assertIn("new_turn", miss_keys)
        self.assertNotIn("cold_break", miss_keys)

        # 3. Weekday rhythm with uneven weekday counts ranks by daily average, not raw total.
        wd_avg = dashboard.weekday_rhythm([24, 15, 15, 20, 15, 10, 10], [200, 100, 100, 180, 100, 80, 80], wd_days=[3, 3, 3, 2, 3, 3, 3])
        self.assertIn("Busiest: Thu", wd_avg)
        self.assertIn("adjusted for uneven weeks", wd_avg)

        # 4. Mixed-pool top chat computes pct_5h from its own pool spend and labels the pool.
        m_cl = tracker._build_call_record(100, "mix", False, "Claude Opus 5.5", "claude-opus-5-5", {2: 375000, 5: 0, 3: 0})   # $1.50
        m_gm = tracker._build_call_record(200, "mix", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 333333, 5: 0, 3: 0})  # $1.00
        m_cl["timed"] = m_gm["timed"] = True
        tc_m = insights.top_chats_data([m_cl, m_gm], tracker.CAPS)
        self.assertEqual(tc_m["rows"][0]["pool_label"], "Claude & GPT")
        self.assertAlmostEqual(tc_m["rows"][0]["pct_5h"], 100 * 1.5 / tracker.CAPS["3p_5h"])
        self.assertIn("of Claude &amp; GPT 5h", dashboard.top_chats_visual(tc_m))

        # 5. SVG reference pills live in top header strip (y="5.0", above plot pt=26).
        days = [
            ("2026-12-10", {"cost": 10.0, "total": 10_000_000, "calls": 100, "cache_hit_pct": 88.0}),
            ("2026-12-11", {"cost": 35.0, "total": 50_000_000, "calls": 400, "cache_hit_pct": 96.0}),
        ]
        self.assertIn('y="5.0" width="72"', dashboard.daily_spend_cache_chart(days, daily_budget=17.14))
        self.assertIn('y="5.0" width="66"', dashboard.cost_efficiency_chart(days))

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
        sp_html = dashboard.speed_section_visual(sp)
        self.assertIn("Model speed race", sp_html)
        self.assertIn("Speed &amp; wait time over time", sp_html)
        self.assertIn('y="5.0" width="76"', sp_html)
        self.assertIn("Does bigger chat context slow down start time?", sp_html)
        self.assertIn("512.0K max window", sp_html)

        # 3. Tools stats & visual (funnel, per-model ratio, daily trend SVG with top-margin AVG badge).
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
        tl_html = dashboard.tools_section_visual(tl)
        self.assertIn("Tools per AI turn", tl_html)
        self.assertIn("Tool calls per AI turn by model", tl_html)
        self.assertIn("Tool intensity over time", tl_html)
        self.assertIn('y="5.0" width="76"', tl_html)

        # Empty-input safety
        self.assertIsNone(insights.speed_stats([]))
        self.assertIsNone(insights.tools_stats(None))
        self.assertIn("No timing data", dashboard.speed_section_visual(None))
        self.assertIn("No step or tool history", dashboard.tools_section_visual(None))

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

    def test_v081_plan_value_and_subsidy(self):
        import dashboard
        html = dashboard.plan_value_visual(
            tracker.CAPS, 400.0, monthly_pace_pools=(382.0, 18.0), paid_inr=489, fx=85, plan_cost=20.0
        )
        self.assertIn("What your plan gives", html)
        self.assertIn("~$32.22", html)
        self.assertIn("~$124.45", html)
        self.assertIn("~$533", html)
        self.assertIn("20.0×", html)
        self.assertIn("$380/mo subsidised · 95% covered", html)
        self.assertIn("26.7×", html)
        self.assertIn("₹489/mo", html)
        self.assertIn("Gemini pool", html)
        self.assertIn("Claude &amp; GPT pool", html)
        self.assertNotIn("uncached work", html.lower())

        # Edge cases: zero pace, below-plan pace, empty caps
        zero_html = dashboard.plan_value_visual(tracker.CAPS, 0.0)
        self.assertIn("waiting for local usage", zero_html)
        low_html = dashboard.plan_value_visual(tracker.CAPS, 10.0)
        self.assertIn("below $20/mo list price", low_html)
        self.assertEqual(dashboard.plan_value_visual(None, 0.0), "")

    def test_overview_live_quota_and_tokens(self):
        import dashboard
        lq = {
            "ok": True,
            "pools": [
                {"name": "Gemini", "rem_5h": 0.333, "reset_5h": "Dec 17, 03:37 (in 35m)",
                 "rem_weekly": 0.408, "reset_weekly": "Dec 21, 03:07 (in 4d 0h)"},
                {"name": "Claude & GPT", "rem_5h": 1.0, "reset_5h": "Full (idle)",
                 "rem_weekly": 0.621, "reset_weekly": "Dec 18, 23:31 (in 1d 20h)"},
            ],
        }
        lq_html = dashboard.live_quota_card(lq)
        self.assertIn("Live quota left", lq_html)
        self.assertIn("Gemini is lowest: 33.3% left (5h).", lq_html)
        self.assertIn("Dec 17, 03:37 (in 35m)", lq_html)
        self.assertIn("Full (idle)", lq_html)
        self.assertIn("62.1%", lq_html)

        # High quota & offline fallback & None
        plenty = dashboard.live_quota_card({
            "ok": True,
            "pools": [{"name": "Gemini", "rem_5h": 0.92, "reset_5h": "in 4h", "rem_weekly": 0.88, "reset_weekly": "in 6d"}],
        })
        self.assertIn("Plenty of live quota left", plenty)
        offline = dashboard.live_quota_card({"ok": False, "pools": []})
        self.assertIn("Unavailable", offline)
        self.assertEqual(dashboard.live_quota_card(None), "")

        # Tokens card: full breakdown + empty guard
        stats = {
            "calls": 100, "total": 10_000_000, "cache_read": 8_500_000,
            "fresh_in": 1_000_000, "thinking": 400_000, "visible": 100_000,
            "cache_hit_pct": 89.5,
        }
        tk_html = dashboard.tokens_card(stats, {"totals": {"total": 4_200_000}})
        self.assertIn("10.00M", tk_html)
        self.assertIn("4.20M in 7d", tk_html)
        self.assertIn("8.50M", tk_html)
        self.assertIn("80%</strong> of output was thinking", tk_html)
        self.assertEqual(dashboard.tokens_card({"calls": 0, "total": 0}), "")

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

        # 5. notice_summary routes cache, missing DBs, and flat meters cleanly without double-filing cache as limit
        ns = records.notice_summary([
            {"timestamp_local": "2026-12-16 10:00", "alerts": "Lifetime cache hit rate dropped -3.50 pts"},
            {"timestamp_local": "2026-12-16 11:00", "alerts": "Warning: 1 local conversation DB(s) failed to open/read."},
            {"timestamp_local": "2026-12-16 12:00", "alerts": "Gemini meters stayed flat"},
        ])
        self.assertIn("Cache changes · 1 check", ns)
        self.assertIn("Missing records · 1 check", ns)
        self.assertIn("Limit or meter differences · 1 check", ns)
        self.assertNotIn("Other notices", ns)

        # 6. chat_fit_stats uses peak 5h burst for 5h fit on multi-day marathon chats
        c_day1 = tracker._build_call_record(1_700_000_000, "m1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 1000000, 5: 0, 3: 500000})
        c_day2 = tracker._build_call_record(1_700_000_000 + 86400, "m1", False, "Gemini 4 Neon (High)", "gemini-4-neon", {2: 1000000, 5: 0, 3: 500000})
        c_day1["timed"] = c_day2["timed"] = True
        fit = insights.chat_fit_stats([c_day1, c_day2], tracker.CAPS)
        self.assertAlmostEqual(fit["tiers"][0]["fit_5h"], tracker.CAPS["gemini_5h"] / c_day1["cost"], places=2)
        self.assertAlmostEqual(fit["tiers"][0]["fit_wk"], tracker.CAPS["gemini_weekly"] / (c_day1["cost"] + c_day2["cost"]), places=2)

        # 7. End-to-end render_html smoke test
        calls = [c_day1, c_day2]
        stats = tracker.agg(calls)
        by_day = {"2026-12-16": stats}
        by_model = [("Gemini 4 Neon (High)", dict(stats, pool="gemini", known_price=True))]
        quota = dict(ok=True, reason="", gemini_5h=0.5, gemini_5h_reset="", gemini_weekly=0.75, gemini_weekly_reset="",
                     **{"3p_5h": 1.0, "3p_5h_reset": "", "3p_weekly": 0.8, "3p_weekly_reset": ""},
                     extra_pools=[{"name": "Video", "rem_5h": 0.9, "reset_5h": "", "rem_weekly": None, "reset_weekly": ""}])
        daily_stats = dict(active_days=1, rest_days=0, today_excluded=False, mean_cal_usd=stats["cost"],
                           med_cal_usd=stats["cost"], peak_day="12-16", peak_usd=stats["cost"])
        analysis = insights.analyze(calls, by_day, by_model, 1_700_090_000, tracker.agg, tracker.CAPS, 200.0, None, 85)
        doc = tracker.render_html(
            datetime(2026, 12, 16, 12, 0), "1.5.32", quota, stats, 200.0, 1, 0, by_model, by_day,
            daily_stats, [], [], False, verified=["Gemini"], trends="", analysis=analysis, all_calls=calls,
        )
        self.assertNotIn("<script", doc.lower())
        self.assertNotIn("feTurbulence", doc)
        for forbidden in ("<table", "<details", "<summary", "<select"):
            self.assertNotIn(forbidden, doc.lower())
        self.assertIn('id="theme-flip"', doc)
        self.assertIn('class="tabs-rail"', doc)
        self.assertIn('class="kpi-strip"', doc)
        self.assertLess(doc.index("card live-quota"), doc.index("card pulse"))
        for sec in ("quota", "changes", "models", "value", "speed", "tools", "limits"):
            self.assertIn(f'id="{sec}"', doc)
        self.assertIn("Live quota left", doc)
        self.assertIn("Tokens processed", doc)
        self.assertIn("Video", doc)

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

        # 1. agy-watch publish guard matches both offline and schema-change banners, and help mentions --inr-per-usd
        script = (Path(__file__).resolve().parent / "agy-watch").read_text(encoding="utf-8")
        m = re.search(r'grep -Eq "([^"]+)"', script)
        self.assertIsNotNone(m)
        pat = m.group(1)
        for title in ("Live quota unavailable", "Live quota format changed"):
            banner = dashboard.overview("banner-warn", title, "detail", "")
            self.assertRegex(banner, pat)
        ok_banner = dashboard.overview("banner-ok", "Everything looks normal", "Live quota format changed note", "")
        self.assertNotRegex(ok_banner, pat)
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

        # 4. plan_value_visual handles a zero pool cap without dividing by zero
        zero_caps = dict(tracker.CAPS, **{"3p_5h": 0.0, "3p_weekly": 0.0})
        pv = dashboard.plan_value_visual(zero_caps, 50.0, monthly_pace_pools=(40.0, 10.0))
        self.assertIn("Gemini pool", pv)
        self.assertNotIn("Claude &amp; GPT pool", pv)

        # 5. scan_all_calls fallback timestamp uses loop position, not sparse SQLite gen_metadata.idx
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
        fit_html = dashboard.chat_fit_visual(fit)
        self.assertIn("Claude &amp; GPT", fit_html)
        self.assertIn("Also compare Gemini", fit_html)

        # 2. idle_start works symmetrically for Gemini when Gemini sits idle at 100%.
        g_idle = dict(timestamp_local="2026-12-01 10:00:00", gemini_5h_rem="1.0", gemini_5h_reset="",
                      gemini_weekly_rem="0.9", gemini_weekly_reset="w", lifetime_gemini_usd="10")
        g_used = dict(g_idle, timestamp_local="2026-12-01 12:00:00", gemini_5h_rem="0.9", gemini_5h_reset="s",
                      gemini_weekly_rem="0.875", lifetime_gemini_usd="13")
        self.assertTrue(records.idle_start(g_idle, g_used, "gemini"))
        self.assertIsNotNone(records._interval(g_idle, g_used, "gemini"))

        # 3. cache_upside_data uses active pool's caps and realistic milestones for lower hit rates.
        p_low = [tracker._build_call_record(100, "p1", False, "Claude Sonnet 5.5", "claude-sonnet-5-5", {2: 40000, 5: 60000, 3: 1000})]
        up = insights.cache_upside_data(p_low, tracker.agg(p_low), tracker.CAPS)
        self.assertAlmostEqual(up["rows"][0]["eff_5h"], tracker.CAPS["3p_5h"])
        self.assertAlmostEqual(up["rows"][0]["eff_wk"], tracker.CAPS["3p_weekly"])
        self.assertEqual([r["pct"] for r in up["rows"][1:]], [75.0, 95.0, 99.0])

        # 4. top_chats_data highlights the pool pressed closest to its 5h limit on mixed chats.
        c_cl = tracker._build_call_record(100, "mix", False, "Claude Opus 5.5", "claude-opus-5-5", {2: 500000, 5: 0, 3: 0})  # $2.00 = 90% of $2.22
        c_gm = tracker._build_call_record(120, "mix", False, "Gemini 4 Neon", "gemini-4-neon", {2: 1000000, 5: 0, 3: 0})   # $3.00 = 10% of $30
        c_cl["timed"] = c_gm["timed"] = True
        tc = insights.top_chats_data([c_cl, c_gm], tracker.CAPS)
        self.assertEqual(tc["rows"][0]["pool"], "3p")
        self.assertAlmostEqual(tc["rows"][0]["pct_5h"], 100 * 2.0 / tracker.CAPS["3p_5h"])

        # 5. daily_spend_cache_chart uses the provided budget_label instead of hardcoding Gemini.
        days = [("2026-12-10", {"cost": 10.0, "total": 10_000_000, "calls": 100, "cache_hit_pct": 88.0})]
        chart = dashboard.daily_spend_cache_chart(days, daily_budget=17.78, budget_label="Combined daily budget")
        self.assertIn("Combined daily budget ($17.78/d)", chart)
        self.assertNotIn("Gemini daily budget", chart)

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
