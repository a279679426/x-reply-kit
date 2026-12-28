import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rank_candidates import build_queue
from reply_window import window


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 4, 1, tzinfo=timezone.utc)

    def post(self, pid, **values):
        return dict(url=f'https://x.com/person/status/{pid}',
                    published_at=(self.now - timedelta(minutes=10)).isoformat(),
                    observations=[dict(observed_at=self.now.isoformat(), views=2000)],
                    **values)

    def test_social_posts_do_not_need_ai_or_blue_check(self):
        rows = [self.post('1', social_relevant=True), self.post('2', ai_relevant=True)]
        result = build_queue(rows, self.now, topic='social')
        self.assertEqual([r['post_id'] for r in result['candidates']], ['1'])

    def test_major_event_before_regular_news_then_language_preference(self):
        rows = [self.post('1', ai_relevant=True, language='zh', content_type='news'),
                self.post('2', ai_relevant=True, language='en', major_event=True),
                self.post('3', ai_relevant=True, language='en', content_type='project')]
        result = build_queue(rows, self.now, preferred_language='zh')
        self.assertEqual([r['post_id'] for r in result['candidates']], ['2', '1', '3'])

    def test_no_count_limit_and_gap_range(self):
        result = build_queue([self.post(str(i), ai_relevant=True) for i in range(30)], self.now)
        self.assertEqual(len(result['candidates']), 30)
        self.assertTrue(all(1 <= r['suggested_gap_seconds'] <= 60 for r in result['candidates']))

    def test_shared_handled_filters_social(self):
        result = build_queue([self.post('1', social_relevant=True)], self.now, ['1'], topic='social')
        self.assertFalse(result['candidates'])

    def test_time_and_views_remain_required(self):
        expired = self.post('1', social_relevant=True)
        expired['published_at'] = (self.now - timedelta(hours=1)).isoformat()
        low = self.post('2', social_relevant=True)
        low['observations'][0]['views'] = 499
        self.assertFalse(build_queue([expired, low], self.now, topic='social')['candidates'])

    def test_day_night_and_half_hour_topic_change(self):
        # Topics flip every 30 minutes: :00–:29 AI, :30–:59 social.
        cases = [
            (7, 5, None, 'en'), (7, 35, None, 'en'),
            (8, 5, 'ai', 'zh'), (8, 35, 'social', 'zh'),
            (9, 5, 'ai', 'zh'), (9, 35, 'social', 'zh'),
            (19, 5, 'ai', 'zh'), (19, 35, 'social', 'zh'),
            (22, 5, 'ai', 'en'), (22, 35, 'social', 'en'),
            (0, 5, 'ai', 'en'), (0, 35, 'social', 'en'),
        ]
        for hour, minute, topic, language in cases:
            policy = window(datetime.fromisoformat(
                f'2026-11-04T{hour:02}:{minute:02}:00+08:00'))
            self.assertEqual((policy['topic'], policy['preferred_language']), (topic, language))
            self.assertIsNone(policy['max_replies'])
            end = policy['collection_window_end']
            self.assertTrue(end.endswith(':00:00+08:00') or end.endswith(':30:00+08:00'))

    def test_daily_start_stop_and_next_morning(self):
        for clock, active, next_time in [('01:59:59', True, '08:00:00'),
                                          ('02:00:00', False, '08:00:00'),
                                          ('07:59:59', False, '08:00:00'),
                                          ('08:00:00', True, '08:30:00'),
                                          ('23:59:59', True, '00:00:00')]:
            policy = window(datetime.fromisoformat(f'2026-11-04T{clock}+08:00'))
            self.assertEqual(policy['active'], active)
            self.assertTrue(policy['next_collection_at'].endswith(next_time + '+08:00'))
            if not active:
                self.assertIsNone(policy['topic'])

    def test_last_window_stops_exactly_at_2am(self):
        policy = window(datetime.fromisoformat('2026-11-04T01:35:00+08:00'))
        self.assertEqual(policy['collection_window_end'], '2026-11-04T02:00:00+08:00')


if __name__ == '__main__':
    unittest.main()
