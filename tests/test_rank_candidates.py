import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('ranker', Path(__file__).resolve().parents[1]/'scripts/rank_candidates.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
NOW = datetime(2026, 11, 4, tzinfo=timezone.utc)


def post(age=600, views=1000):
    return {'url': 'https://x.com/test/status/123', 'published_at': (NOW-timedelta(seconds=age)).isoformat(),
            'ai_relevant': True, 'observations': [{'observed_at': NOW.isoformat(), 'views': views}]}


class ReplyTests(unittest.TestCase):
    def test_reply_or_view_gate_and_unknown_counts(self):
        for views, replies, expected in [(999, 5, True), (None, 5, True),
                                          (1000, None, True), (500, None, True),
                                          (499, 4, False), (499, 5, True), (999, 4, True),
                                          (None, None, False), (0, 5, True)]:
            p=post(views=views)
            p['observations'][0]['replies']=replies
            result=m.evaluate(p,NOW)
            self.assertEqual(result['eligible'],expected, (views, replies))
            if expected:
                self.assertEqual(result['views'],views)
                self.assertEqual(result['replies'],replies)

    def test_english_ai_skips_when_replies_over_30(self):
        p = post(views=5000)
        p['language'] = 'en'
        p['observations'][0]['replies'] = 31
        r = m.evaluate(p, NOW, topic='ai')
        self.assertFalse(r['eligible'])
        self.assertEqual(r['reason'], 'en_ai_replies_over_30')
        p['observations'][0]['replies'] = 30
        self.assertTrue(m.evaluate(p, NOW, topic='ai')['eligible'])
        # Social English is not capped the same way.
        p['observations'][0]['replies'] = 40
        p['social_relevant'] = True
        self.assertTrue(m.evaluate(p, NOW, topic='social')['eligible'])
        # Chinese AI is not capped.
        p['language'] = 'zh'
        p['ai_relevant'] = True
        self.assertTrue(m.evaluate(p, NOW, topic='ai')['eligible'])

    def test_invalid_reply_counts_cannot_pass(self):
        for replies in [True, -1, '10', 10.5]:
            p=post(views=None);p['observations'][0]['replies']=replies
            self.assertFalse(m.evaluate(p,NOW)['eligible'])

    def test_under_three_hours_and_view_boundaries(self):
        self.assertTrue(m.evaluate(post(age=10799), NOW)['eligible'])
        self.assertFalse(m.evaluate(post(age=10800), NOW)['eligible'])
        self.assertTrue(m.evaluate(post(views=500), NOW)['eligible'])
        self.assertFalse(m.evaluate(post(views=499), NOW)['eligible'])
        self.assertFalse(m.evaluate(post(views=None), NOW)['eligible'])

    def test_single_sample_does_not_claim_growth(self):
        r=m.evaluate(post(), NOW)
        self.assertEqual(r['growth_status'], 'single_snapshot')
        self.assertIsNone(r['observed_growth_per_minute'])

    def test_two_samples_compute_delta_not_total_average(self):
        p=post(views=1600)
        p['observations'].insert(0, {'observed_at': (NOW-timedelta(minutes=3)).isoformat(), 'views': 1000})
        r=m.evaluate(p, NOW)
        self.assertEqual(r['observed_growth_per_minute'], 200)
        self.assertEqual(r['view_gain'], 600)

    def test_future_and_stale_samples_rejected(self):
        p=post()
        p['observations'][0]['observed_at']=(NOW+timedelta(seconds=1)).isoformat()
        self.assertFalse(m.evaluate(p,NOW)['eligible'])
        p['observations'][0]['observed_at']=(NOW-timedelta(minutes=6)).isoformat()
        self.assertFalse(m.evaluate(p,NOW)['eligible'])

    def test_duplicates_jitter_and_no_send(self):
        r=m.build_queue([post(),post()],NOW)
        self.assertEqual(len(r['candidates']),1)
        self.assertEqual(r['excluded'][0]['reason'],'duplicate_or_already_handled')
        self.assertTrue(1 <= r['candidates'][0]['suggested_gap_seconds'] <= 60)
        self.assertFalse(r['auto_send_enabled'])
        self.assertFalse(r['timer_started'])

    def test_counter_correction_not_growth(self):
        p=post()
        p['observations'].insert(0,{'observed_at': (NOW-timedelta(minutes=3)).isoformat(), 'views':1200})
        r=m.evaluate(p,NOW)
        self.assertEqual(r['growth_status'],'counter_decreased')
        self.assertIsNone(r['observed_growth_per_minute'])

    def test_invalid_first_card_does_not_hide_valid_later_card(self):
        r=m.build_queue([post(views=None),post(views=1500)],NOW)
        self.assertEqual(len(r['candidates']),1)
        self.assertEqual(r['candidates'][0]['views'],1500)


if __name__ == '__main__':
    unittest.main()
