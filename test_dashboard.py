"""Offline tests for the decision views. Only synthetic counts are used."""
import unittest
from datetime import datetime, timedelta, timezone

import check_usage as tracker
import dashboard
import insights
import records


class ForecastTests(unittest.TestCase):
    now = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)

    def readings(self, window='5h'):
        key = 'gemini_' + window
        step = timedelta(minutes=15) if window == '5h' else timedelta(hours=12)
        return [dict(timestamp_local=(self.now - n * step).strftime('%Y-%m-%d %H:%M:%S'),
                     rate_id='r', quality='complete',
                     **{key + '_reset': 'same', key + '_rem': str(.2 + n * .1)})
                for n in (2, 1, 0)]

    def estimate(self, history, window='5h', reset=3600, left=.2):
        return insights.meter_forecast(history, 'gemini_' + window, 'same',
                                       self.now.timestamp() + reset, self.now, left, 'r')

    def test_constant_drain_and_no_log(self):
        rows = self.readings()
        self.assertAlmostEqual(self.estimate(rows), 1800)
        self.assertAlmostEqual(self.estimate(rows[:-1]), 1800)
        self.assertAlmostEqual(self.estimate(self.readings('weekly'), 'weekly'), insights.DAY)
        self.assertIsNone(self.estimate(rows[1:]))
        self.assertIsNone(self.estimate(rows, left=0))
        self.assertIsNone(self.estimate(rows, reset=-10))
        self.assertIsNone(self.estimate(rows, reset=6 * 3600))

    def test_reset_adjustment_incomplete_or_bad_reading_breaks_chain(self):
        for change in (dict(rate_id='other'), dict(quality='partial'), dict(gemini_5h_reset='old'),
                       dict(gemini_5h_rem='nan'), dict(gemini_5h_rem=.1), dict(timestamp_local='bad'),
                       dict(gemini_5h_rem=.4), dict(gemini_5h_rem=.2)):
            rows = self.readings()
            rows[1].update(change)
            self.assertIsNone(self.estimate(rows), change)

    def test_budget_final_hours_and_missing_reset(self):
        def target(seconds, left=.5):
            return dashboard.budget({'weekly': dict(seconds=seconds, left=left)}, 120)
        self.assertIn('$24.00 / day', target(2.5 * insights.DAY))
        self.assertIn('$60.00', target(300))
        self.assertNotIn('/ day', target(300))
        for seconds in (None, -1, 0, insights.WEEK + 1):
            self.assertEqual(target(seconds), '')
        self.assertEqual(target(300, 0), '')
        meters = {'weekly': dict(seconds=300, left=.5), '5h': dict(seconds=600, left=.1)}
        self.assertIn('$3.00', dashboard.budget(meters, 120, 30))

    def test_render_risk_and_exhaustion_take_priority(self):
        rows = self.readings()
        reset = (self.now + timedelta(hours=1)).isoformat()
        for row in rows:
            row['gemini_5h_reset'] = reset
        quota = dict(ok=True, gemini_5h=.2, gemini_5h_reset=reset, gemini_weekly=.4,
                     extra_pools=[dict(name='<script>', rem_5h=1)])
        def render(**kwargs):
            return tracker.render_html(self.now, 'test', quota, tracker.agg([]), 0, 0, 0, [], {}, {},
                                       rows, [], False, rate='r', **kwargs)
        self.assertIn('may run out in 30m', render())
        self.assertIn('&lt;script&gt;', render())
        self.assertNotIn('may run out', render(scan_ok=False))
        self.assertNotIn('may run out', render(unknown_pools={'gemini'}))
        quota['gemini_weekly'] = 0
        self.assertIn('weekly exhausted', render())
        quota.update(ok=False)
        self.assertIn('Live quota unavailable', render())
        self.assertNotIn('weekly exhausted', render())
        quota.update(reason='schema')
        self.assertIn('Live quota format changed', render())
        self.assertEqual(len(rows), 3)


class EvidenceTests(unittest.TestCase):
    def call(self, i, name, fresh=10000, cached=10000):
        c = tracker._build_call_record(i, 'private-id', False, name, '', {2: fresh, 5: cached, 3: 300})
        c['timed'] = True
        return c

    def test_same_pool_pricing_uses_identical_tokens(self):
        source = [self.call(i, 'Gemini 4 Neon') for i in range(10)]
        other = [self.call(i, 'Gemini 4 Hydrogen', 500000) for i in range(10)]
        def alternative(calls):
            return insights.model_usage(calls, tracker.agg, tracker.CAPS)[1]
        result = alternative(source + other)
        self.assertEqual(result['target'], 'Gemini 4 Hydrogen')
        self.assertAlmostEqual(result['saving'], tracker.agg(source)['cost'] / 2)
        self.assertAlmostEqual(result['share'], result['saving'] / tracker.CAPS['gemini_weekly'])
        self.assertIsNone(alternative(source + other[:-1]))
        for change in (dict(pool='3p'), dict(is_sub=True), dict(known_price=False), dict(timed=False)):
            self.assertIsNone(alternative(source + [dict(c, **change) for c in other]))

    def test_switching_requires_both_groups(self):
        calls = [self.call(i, name) for i, name in enumerate('AABBCCD')]
        self.assertIsNone(insights.switch_reuse(calls[:-1], tracker.agg))
        self.assertEqual(insights.switch_reuse(calls, tracker.agg), [(3, 50), (3, 50)])
        analysis = dict(switching=[(3, 50), (3, 50)])
        text = dashboard.performance(analysis, tracker.agg(calls))
        self.assertNotIn('consider keeping', text)
        self.assertNotIn('private-id', text)

    def test_spikes_require_a_separate_reliable_baseline(self):
        days = {f'2026-12-{i:02d}': dict(cost=5, calls=20) for i in range(1, 16)}
        today = '2026-12-15'
        self.assertIsNone(insights.daily_spike(days, today))
        days[today]['cost'] = 12
        self.assertEqual(insights.daily_spike(days, today), (today, 5))
        for i in range(2, 6):
            days[f'2026-12-{i:02d}']['cost'] = 0
        self.assertIsNone(insights.daily_spike(days, today))
        self.assertIsNone(insights.daily_spike({today: days[today]}, today))

    def test_stability_current_prices_and_repeated_single_window_shift(self):
        p = dict(pool='gemini', cap_5h=30, cap_weekly=120, ratio=4, rate_id='new', end='2026-12-12')
        odd = dict(p, cap_weekly=90, ratio=3)
        def state(points):
            shift = records.repeated_shifts(points, tracker.CAPS, 'new').get('gemini')
            return dashboard.stability(points, tracker.CAPS, shift)
        self.assertIn('Low confidence', state([p]))
        self.assertIn('high confidence', state([p]*5))
        self.assertIn('no consistent shift', state([p]*5+[odd]))
        self.assertIn('2 consecutive lower weekly', state([p]*5+[odd]*2))
        text = dashboard.limits([dict(key='gemini', name='Gemini', meters={})], tracker.CAPS,
                                [dict(p, rate_id='old')]*10+[odd], 'new', {}, (), None, 20, None, 85)
        self.assertIn('Low confidence', text)
        self.assertNotIn('high confidence', text)

    def test_usage_driver_and_unknown_price(self):
        old = [self.call(0, 'Gemini 4 Neon')]
        new = [self.call(1, 'Gemini 4 Neon', 100000)]
        week = dict(before=tracker.agg(old), totals=tracker.agg(new))
        today = '2026-12-10'
        days = {today: week['totals']}
        self.assertIn('fresh input per call', dashboard.usage(week, days, today, None, True, True))
        self.assertNotIn('largest effect', dashboard.usage(week, days, today, None, False, False))
        models = insights.model_usage([self.call(2, '<unknown>')], tracker.agg, tracker.CAPS)
        text = dashboard.models(dict(models=models), [], tracker.CAPS, False)
        self.assertIn('&lt;unknown&gt;', text)
        self.assertIn('Price unverified', text)
        self.assertNotIn('Fits this pace', text)

    def test_budget_pauses_only_for_affected_pool(self):
        meters = dict(weekly=dict(seconds=2*insights.DAY, left=.5, reset="in 2 days", eta=None))
        pools = [dict(key=k, name=n, meters=meters) for k, n in dashboard.POOLS.items()]
        def view(shifts=(), unknown=()):
            return dashboard.overview(pools, tracker.CAPS, {"ok": True}, {}, True,
                                      ("ok", "", ""), [], shifts, True, unknown)
        self.assertEqual(view().count("Daily target"), 2)
        for text in (view({"gemini": ("lower_wk", 2, {})}), view(unknown={"gemini"})):
            self.assertEqual(text.count("Daily target"), 1)
            self.assertNotIn("$30.00 / day", text)
            self.assertIn("$1.11 / day", text)
            self.assertEqual(text.count("50.0%"), 2)

    def test_full_report_separates_estimates_and_keeps_chat_ids_private(self):
        now = 2 * insights.WEEK
        calls = [self.call(0, 'Gemini 4 Hydrogen'), self.call(now-insights.WEEK, 'Gemini 4 Hydrogen')]
        calls += [self.call(now-i, name) for i in range(20, 0, -1)
                  for name in ('Gemini 4 Neon', 'Gemini 4 Hydrogen')]
        day = datetime.fromtimestamp(now).date().isoformat()
        def render():
            return tracker.render_html(datetime.fromtimestamp(now), 'local', {'ok': False},
                                       tracker.agg(calls), 20, 1, 0, [], {day: tracker.agg(calls[2:])},
                                       {}, [], [], False, all_calls=calls)
        doc = render()
        self.assertIn('Potential savings', doc)
        self.assertIn('peak 5h', doc)
        self.assertNotIn('private-id', doc)
        self.assertNotIn('What if', doc)
        calls[-1]['timed'] = False
        doc = render()
        self.assertNotIn('Potential savings', doc)
        self.assertNotIn('Fits this pace', doc)
        self.assertIn('Weekly comparison paused', doc)
        self.assertIn('Spike checks paused', doc)
