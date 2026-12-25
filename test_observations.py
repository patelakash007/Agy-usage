"""Offline fixtures contain made-up bytes, never local conversation data."""
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

import check_usage as tracker
import dashboard
import insights
import observations as obs
import records
import report_views as views


def varint(num):
    buf = bytearray()
    while num > 127:
        buf.append((num & 127) | 128)
        num >>= 7
    return bytes(buf + bytes([num]))


def field(key, value):
    if isinstance(value, int):
        return varint(key << 3) + varint(value)
    return varint((key << 3) + 2) + varint(len(value)) + value


def call(ts, i, thinking=30):
    c = tracker._build_call_record(ts, f"private-chat-{i%3}", False, "Gemini 4 Neon (High)",
                                   "gemini-4-neon", {2: 100, 3: 100, 5: 300, 9: thinking, 10: 100-thinking},
                                   ttft_s=1, gen_s=2)
    c.update(timed=True, stage=1, preceding="Terminal", gap="near", run=i+1, failed=False)
    c["values"] = obs.metrics(c)
    return c


class Structure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack, self.parents = [], []

    def handle_starttag(self, tag, attrs):
        if tag == "div":
            name = dict(attrs).get("class", "")
            if name.startswith("period-panel"):
                self.parents.append(self.stack[-1])
            self.stack.append(name)

    def handle_endtag(self, tag):
        if tag == "div":
            self.stack.pop()


class ObservationTests(unittest.TestCase):
    def test_real_schema_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tracker, "AGY_DIR", tmp), patch.object(records, "ROOT", Path(tmp)):
            folder = Path(tmp) / "conversations"
            folder.mkdir()
            db = sqlite3.connect(folder / "secret-chat.db")
            db.executescript("""
                CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, error_details BLOB,
                                   metadata BLOB, step_payload BLOB);
                CREATE TABLE gen_metadata(idx INTEGER, data BLOB);
                CREATE TABLE executor_metadata(data BLOB);
            """)
            usage = field(1, 1532)+field(2, 100)+field(3, 100)+field(9, 30)+field(7, b"secret-response")
            split = field(1, field(2, 7)+field(4, 88))+field(1, field(2, 2)+field(4, 12))+field(2, 100)
            ctx = field(1, 100)+field(3, split)+field(4, 512000)
            inner = (field(1, b"secret-instructions")+field(4, usage)+field(9, field(10, ctx))
                     +field(14, 2)+field(21, b"Gemini 4 Neon (High)"))
            gen = field(1, inner)+field(4, b"secret-run")+field(8, varint(2134578)+varint(8))
            base = field(12, b"secret-run")
            steps = [(14, field(1, field(1, 100)), field(19, b"secret-message")),
                     (15, field(7, field(1, 102))+field(9, usage),
                      field(20, field(1, b"secret-answer")+field(11, field(1, 2)))),
                     (132, field(1, field(1, 103))+field(32, field(1, 104))+field(8, field(1, 107))
                      +field(7, field(1, 105))+field(4, field(2, b"run_command")+field(3, b"secret-args")), None)]
            for i, (kind, meta, blob) in enumerate(steps):
                db.execute("INSERT INTO steps VALUES(?,?,3,NULL,?,?)", (i, kind, base+meta, blob))
            db.execute("INSERT INTO gen_metadata VALUES(1,?)", (gen,))
            db.execute("INSERT INTO executor_metadata VALUES(?)", (field(1, 2),))
            db.commit()
            db.close()
            calls, n, diag = tracker.scan_all_calls({}, 112)
            self.assertEqual((n, len(calls), diag["row_errors"], diag["db_errors"]), (1, 1, 0, 0))
            c = calls[0]
            self.assertEqual(c["think_s"], 2)
            self.assertEqual(c["context"], {"Messages": 88, "Tool definitions": 12})
            self.assertEqual(diag["step_stats"]["tool_durs"], [3])
            periods = insights.usage_periods(calls, 112, None, [], tracker.agg, tracker.CAPS)[0]
            data = obs.build(calls, diag, {}, periods, [], 112, "1.0", "r")
            totals = data["activity"]["lifetime"]
            self.assertEqual((totals["linked"], totals["linked_tools"], totals["retries"]), (1, 1, 2))
            self.assertEqual(totals["duration"], 7)
            self.assertEqual(data["exits"]["User cancelled"], 1)
            self.assertEqual(data["queue"], 1)
            self.assertEqual(data["sets"], 1)
            obs.journal(data, 112, save=True)
            text = (Path(tmp)/"archive"/"changes.json").read_text()
            rendered = views.activity_panel(totals)+views.evidence(data)+views.changes(data)+views.context(data)
            self.assertIn("Terminal", rendered)
            self.assertNotIn("Depends on sample", rendered)
            self.assertNotIn("cannot measure answer quality", rendered)
            self.assertNotIn("actual savings are unknown", views.statement(tracker.agg(calls), None, 85, 20, {}))
            self.assertNotIn("cannot isolate the cost", rendered)
            self.assertNotIn("secret", text + rendered + repr(data))
            self.assertNotIn("2134578", text + rendered)
            self.assertNotIn("run_command", text + rendered)

    def test_period_markup_is_flat(self):
        calls = [call(100, 0)]
        reset = datetime.fromtimestamp(105).isoformat()
        live = dict(ok=True, pools=[dict(pool="gemini", rem_5h=.9, rem_weekly=.8,
                                         reset_5h_iso=reset, reset_weekly_iso=reset)])
        periods = insights.usage_periods(calls, 101, live, [], tracker.agg, tracker.CAPS)[0]
        steps = [dict(kind=132, run=1, sub=False, ts=100, state=3, failed=False, category="Terminal")]
        a = obs.activity(calls, steps, set())
        panel = views.activity_panel(a)
        parser = Structure()
        parser.feed(dashboard.period_card(periods, {k: panel for k in
                    ("day", "lifetime", ("gemini", "5h"), ("gemini", "weekly"))}))
        self.assertEqual(parser.parents, ["card usage-periods"]*4)
        self.assertEqual(parser.stack, [])

    def test_assignments_ignore_order_and_missing(self):
        first = tracker._assignment([(8, "b", b"\x01\x02")])
        self.assertEqual(first, tracker._assignment([(8, "v", 2), (8, "v", 1)]))
        self.assertIsNone(tracker._assignment([]))
        group = [dict(call(100+i, 0), assignment=v) for i, v in enumerate([first, None, first, b"other"])]
        sets, changes = obs.assignments(group)
        self.assertEqual((len(sets), sum(changes.values())), (2, 1))
        group[-1]["slug"] = "different"
        self.assertFalse(obs.assignments(group)[1])

    def test_no_ambiguous_or_helper_attribution(self):
        calls = [call(100, i) for i in range(4)]
        calls[2]["is_sub"] = True
        steps = [dict(kind=14, run=n, sub=False, ts=99, state=3, failed=False) for n in [1, 1, 2, 3]]
        keys = obs.prepare(calls, steps)
        a = obs.activity(calls, steps, keys)
        self.assertEqual(a["linked"], 1)
        self.assertAlmostEqual(a["linked_cost"]+a["unlinked_cost"], tracker.agg(calls)["cost"])
        self.assertIsNone(a["duration"])
        self.assertEqual(obs.activity(calls, [], keys)["linked"], 0)

    def test_missing_measurements(self):
        self.assertFalse(tracker._context_split(field(2, 100), 100))
        self.assertFalse(tracker._context_split(b"\x80", 100))
        self.assertIsNone(tracker._optional_time(b"\x80"))
        c = call(100, 0)
        c.update(split_known=False, known_price=False)
        for key in ("Thinking time", "Reasoning tokens", "API value"):
            self.assertIsNone(obs.metrics(c)[key])
        tracker._enrich(c, [(8, "b", b"\x80")], [(1, "v", 1)], {}, {}, {})
        self.assertIsNone(c["assignment"])

    def test_matching_excludes_outcome_and_controls_work(self):
        a = [call(i, i, 20) for i in range(12)]
        b = [call(i+100, i, 70) for i in range(12)]
        result = obs.compare(a, b)
        self.assertEqual(result["Reasoning tokens"]["new"], 70)
        self.assertNotIn("Thinking time", result)
        self.assertFalse(list(obs.signals(result)))
        for key, value in [("preceding", "Web research"), ("stage", 2), ("slug", "different"),
                           ("gap", "break"), ("is_sub", True), ("failed", True), ("timed", False)]:
            self.assertFalse(obs.compare(a, [dict(c, **{key: value}) for c in b]))
        self.assertFalse(obs.compare(a, b[:9]))
        self.assertFalse(obs.compare(a, [dict(c, cid="same") for c in b]))
        for c in b:
            c.update(cache_read=0)
            c["values"] = obs.metrics(c)
        self.assertEqual(list(obs.compare(a, b)), ["Input reused"])

    def test_no_overlapping_cycles_or_undated_calls(self):
        group = [call(1, 1), call(18100, 2)]
        results = obs.near_limits(group, [18001, 19000, 36001], "5h", 1)
        self.assertEqual([end for end, _ in results], [18001, 36001])
        group[1]["timed"] = False
        periods = insights.usage_periods(group, 18200, None, [], tracker.agg, tracker.CAPS)[0]
        data = obs.build(group, {}, {}, periods, [], 18200, "1", "r")
        self.assertEqual(data["timed"], 1)
        self.assertEqual(data["activity"]["lifetime"]["calls"], 2)

    def test_journal_preview_and_deduplication(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(records, "ROOT", Path(tmp)):
            path = Path(tmp)/"archive"/"changes.json"
            def report():
                return dict(alerts=[("Model", "Speed", "-25%")], timeline=[])
            obs.journal(report(), 1)
            self.assertFalse(path.exists())
            obs.journal(report(), 1, save=True)
            obs.journal(report(), 60, save=True)
            self.assertEqual(len(json.loads(path.read_text())["events"]), 1)
            path.write_text("unreadable")
            obs.journal(report(), 70, save=True)
            self.assertEqual(path.read_text(), "unreadable")

    def test_version_and_price_timeline(self):
        timeline = []
        history = [dict(timestamp_local=datetime.fromtimestamp(i*600).isoformat(), cli_version=v, rate_id=v)
                   for i, v in enumerate(("1", "1", "2", "2"), 1)]
        self.assertEqual(obs.versions(history, 3000, "2", "2", timeline),
                         [["1", 600, 1200], ["2", 1800, 3000]])
        self.assertEqual([x[1] for x in timeline], ["Pricing", "CLI"])

    def test_message_capacity_requires_single_model_sample(self):
        group = [call(i, i) for i in range(10)]
        runs = set(range(1, 11))
        model = group[0]["model"]
        self.assertFalse(obs.message_samples(group[:-1], runs))
        self.assertIn(("gemini", model), obs.message_samples(group, runs))
        group.append(dict(group[-1], model="Another model"))
        sample = obs.message_samples(group, runs)
        self.assertNotIn(("gemini", model), sample)
        self.assertEqual(sample["gemini", None][0], 10)
        group[-1]["known_price"] = False
        self.assertFalse(obs.message_samples(group, runs))

    def test_highlights_require_multiple_days_and_directions(self):
        sample = dict(days=[2, 2], chats=[3, 3], groups=3, agreeing=2, old=100, new=75)
        self.assertEqual(list(obs.signals({"Speed": sample})), [("Speed", "-25%")])
        for adjustment in (dict(days=[1, 2]), dict(chats=[2, 4]), dict(agreeing=1), dict(new=85)):
            self.assertFalse(list(obs.signals({"Speed": dict(sample, **adjustment)})))

    def test_rank_by_active_calls_and_fill_from_lifetime(self):
        now = 2*insights.WEEK
        reset = datetime.fromtimestamp(now+insights.WEEK-15).isoformat()
        live = dict(ok=True, pools=[dict(pool="gemini", rem_weekly=.9, reset_weekly_iso=reset)])
        calls = [dict(call(i, i), model=m) for i, m in enumerate("AAAAABBBCC")]
        calls += [dict(call(now-i, i), model="New") for i in range(2)]
        periods = insights.usage_periods(calls, now, live, [], tracker.agg, tracker.CAPS)[0]
        data = obs.build(calls, {}, {}, periods, [], now, "1", "rates")
        self.assertEqual(list(data["profiles"]), ["New", "A", "B"])
        self.assertIn("no linked step records", views.activity_panel(data["activity"]["gemini", "weekly"]))
        self.assertIn("No recorded steps", views.activity_panel(obs.activity([], [], set())))

    def test_repeated_day_in_journal_updates_counts(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(records, "ROOT", Path(tmp)):
            for n in (1, 3):
                data = dict(alerts=[], timeline=[("2026-01-02", "Experiments", f"Model · {n} changes")])
                obs.journal(data, 100, save=True)
            self.assertEqual(data["timeline"], [("2026-01-02", "Experiments", "Model · 3 changes")])

    def test_unmatched_cycles_and_missing_data_suppress_alerts(self):
        group = [call(100+i, i) for i in range(30)]
        periods = insights.usage_periods(group, 200, None, [], tracker.agg, tracker.CAPS, False)[0]
        data = obs.build(group, {}, {}, periods, [], 200, "1", "rates")
        self.assertFalse(data["alerts"])
        self.assertIn("Comparisons are paused", views.changes(data))
        self.assertNotIn("weekly", next(iter(data["investigations"].values())))
        self.assertNotIn("Typical linked message", views.activity_panel(data["activity"]["lifetime"]))

    def test_one_large_chat_cannot_drive_a_weekly_alert(self):
        def batch(day, thinking):
            return [dict(call((day+i%4)*86400, i, thinking), cid=f"c{i%7}", stage=i%2)
                    for i in range(100)]
        before = batch(2, 80)
        after = batch(10, 80) + [dict(c, cid="dominant") for c in batch(10, 10) * 3]
        self.assertIn("Reasoning tokens", dict(obs.signals(obs.compare(before, after))))
        result = obs.reviewed(before, after)
        self.assertTrue(result["Reasoning tokens"]["fragile"])
        self.assertFalse(list(obs.signals(result)))
        text = views.caution(dict(cautions=[("M", "Reasoning tokens", -87.5)],
                                  investigations={"M": {"weekly": result}}))
        self.assertIn("300 calls", text)
        self.assertIn("+0.0%", text)
        self.assertNotIn("dominant", text)
        robust = obs.reviewed(before, batch(10, 40))
        self.assertEqual(dict(obs.signals(robust))["Reasoning tokens"], "-50%")

    def test_speed_and_latency_have_specific_controls(self):
        a = [call(i, i) for i in range(20)]
        b = [dict(c, ts=c["ts"]+43200, out=3000) for c in a]
        comparison = obs.compare(a, b)
        self.assertNotIn("Speed", comparison)
        self.assertNotIn("First token", comparison)
        self.assertIn("Reasoning tokens", comparison)

    def test_transition_study_counts_one_switch_per_chat(self):
        group = []
        for i in range(4):
            for assignment, amount in [(b"first",20), (b"second",60), (b"first",20), (b"second",80)]:
                for _ in range(10):
                    group.append(dict(call(len(group), i, amount), cid=str(i), assignment=assignment))
        study = obs.switch_study(group, [("1",0,9), ("2",10,150)])
        self.assertEqual(study["chats"], 4)
        self.assertEqual(study["upgrades"], 1)
        self.assertEqual(study["results"]["Reasoning tokens"]["persisted"], (4, 4))
        self.assertEqual(study["results"]["Reasoning tokens"]["reversed"], (4, 4))
        self.assertEqual(study["results"]["Reasoning tokens"]["delta"], 40)
        self.assertNotIn("b'first'", views.study_card(study))

    def test_payment_comparison_requires_total_and_uses_tighter_quota(self):
        stats = tracker.agg([call(0, 1)])
        stats["cost"] = 20
        self.assertNotIn("×", views.statement(stats, 500, 80, 20, {}))
        total_only = views.statement(stats, None, 80, 20, dict(total_paid=1000))
        self.assertIn("₹1.60", total_only)
        self.assertIn("₹80 per dollar", total_only)
        self.assertIn("₹1,600 lifetime", total_only)
        data = dict(messages={("gemini", None): (30, .5)})
        forecast = dict(pools=[dict(pool="gemini", name="Gemini", rem_5h_usd=10, rem_wk_usd=4)])
        self.assertIn("About 8 typical messages", views.room_left(data, forecast))
        forecast["pools"][0]["rem_5h_usd"] = None
        self.assertFalse(views.room_left(data, forecast))

    def test_interrupted_retry_is_counted_once(self):
        calls = [dict(call(0, 1), retries=2)]
        events = [dict(run=2, kind=132, sub=False, failed=False, state=6)]
        totals = obs.activity(calls, events, set())
        self.assertEqual(totals["affected"], 1)
        self.assertEqual(totals["affected_cost"], calls[0]["cost"])

    def test_steady_metrics_are_not_marked_fragile_unless_coverage_or_outlier_masks_shift(self):
        def batch(day, thinking, cache=300):
            out = []
            for i in range(60):
                c = tracker._build_call_record(
                    (day + i % 3) * 86400, f"c{i % 6}", False, "Gemini 4 Neon (High)",
                    "gemini-4-neon", {2: 100, 3: 100, 5: cache, 9: thinking, 10: 100 - thinking},
                    ttft_s=1, gen_s=2,
                )
                c.update(timed=True, stage=i % 2, preceding="Terminal", gap="near", run=i + 1, failed=False)
                c["values"] = obs.metrics(c)
                out.append(c)
            return out

        before = batch(2, 50, cache=300)
        after = batch(10, 51, cache=295)
        result = obs.reviewed(before, after)
        self.assertTrue(result["Reasoning tokens"]["steady"])
        self.assertFalse(result["Reasoning tokens"]["fragile"])
        self.assertTrue(result["Input reused"]["steady"])
        self.assertFalse(result["Input reused"]["fragile"])
        html = views.comparison(result, ("Earlier", "Now"))
        self.assertIn("Steady", html)
        self.assertNotIn("Depends on sample", html)
        self.assertIn("Earlier", html)
        self.assertIn("Now", html)

        # If a dominant chat masks a real >=20% shift, it must still flag fragile.
        shifted = batch(10, 80) + [dict(c, cid="mask") for c in batch(10, 35) * 2]
        masked = obs.reviewed(before, shifted)
        self.assertTrue(masked["Reasoning tokens"]["fragile"])

    def test_caution_explains_coverage_shift_and_shows_all_in_changes(self):
        data = {
            "cautions": [("M1", "Thinking time", -25.0), ("M2", "Speed", -30.0)],
            "investigations": {
                "M1": {"weekly": {"Thinking time": {"checks": [], "coverage": [0.8, 0.3]}}},
                "M2": {"weekly": {"Speed": {"checks": [("Later · busiest day", 40, -5.0)], "coverage": [1.0, 1.0]}}},
            },
        }
        one = views.caution(data, limit=1)
        self.assertIn("80% to 30%", one)
        self.assertNotIn("M2", one)
        all_cautions = views.caution(data, limit=None)
        self.assertIn("80% to 30%", all_cautions)
        self.assertIn("busiest day", all_cautions)

    def test_overview_brief_uses_changes_tab_name_and_plugin_tools_map(self):
        stats = {"calls": 10, "cost": 1.0, "cache_hit_pct": 90.0}
        brief = insights.overview_brief(
            {"ok": True, "pools": [], "headline": None}, None, None, None, None,
            [{"level": "warn", "label": "Gemini", "streak": ("down", 2)}], [], stats,
        )
        self.assertTrue(any("Review Changes" in a for a in brief["actions"]))
        self.assertFalse(any("Limits" in a for a in brief["actions"]))
        calm = insights.overview_brief({"ok": True, "pools": [], "headline": None}, None, None, None, None, [], [], stats)
        self.assertTrue(any("See Changes" in a for a in calm["actions"]))
        self.assertFalse(any("Limits" in a for a in calm["actions"]))
        self.assertEqual(tracker.TOOL_TYPES[b"list_plugin_accounts"], "Plugins")
        self.assertEqual(tracker.TOOL_TYPES[b"search_marketplace"], "Plugins")
        self.assertEqual(tracker.TOOL_TYPES[b"define_subagent"], "Delegate")

    def test_build_can_skip_unused_experiment_comparisons(self):
        group = [dict(call(100 + i, i), assignment=b"a" if i < 12 else b"b") for i in range(24)]
        periods = insights.usage_periods(group, 200, None, [], tracker.agg, tracker.CAPS)[0]
        fast = obs.build(group, {}, {}, periods, [], 200, "1", "rates", include_experiments=False)
        inv = next(iter(fast["investigations"].values()))
        self.assertNotIn("experiment", inv)
        self.assertNotIn("study", inv)
