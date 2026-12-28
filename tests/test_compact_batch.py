import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from queue_brief import brief, merge_drafts
from save_batch import merge

class CompactBatchTests(unittest.TestCase):
    def test_brief_preserves_all_original_text_and_unknown_counts(self):
        queue = {'candidates': [dict(post_id=str(i), eligible=True, text='完整原文👋', views=None, replies=10, diagnostics='x'*100) for i in range(50)]}
        result = brief(queue)
        self.assertEqual(len(result['candidates']), 50)
        self.assertEqual(result['candidates'][0]['text'], '完整原文👋')
        self.assertIsNone(result['candidates'][0]['views'])
        self.assertNotIn('diagnostics', result['candidates'][0])
    def test_draft_merge_preserves_evidence_and_rejects_unknown_ids(self):
        queue = {'candidates': [{'post_id':'1', 'eligible':True, 'views':None, 'replies':10}]}
        self.assertEqual(merge_drafts(queue, {'1':'欢迎交流'})['candidates'][0]['replies'], 10)
        self.assertNotIn('draft', queue['candidates'][0])
        with self.assertRaises(ValueError): merge_drafts(queue, {'2':'hello'})
        with self.assertRaises(ValueError): merge_drafts(queue, {'1':'👋'*251})
    def test_delta_replay_and_gap(self):
        state = {'account':'tester', 'items':[{'post_id':'1','status':'pending','draft':'hello'}], 'events':[], 'handled':[]}
        delta = {'account':'tester', 'cursor':1, 'events':[{'post_id':'1','status':'sent'}], 'items':[{'post_id':'1','status':'sent','reply_url':'https://x.com/tester/status/2'}], 'due_at':'2026-11-04T04:00:00Z'}
        result = merge(state, delta)
        self.assertEqual(result['handled'], ['1'])
        self.assertEqual(result['items'][0]['draft'], 'hello')
        self.assertEqual(merge(result, delta), result)
        with self.assertRaises(ValueError): merge(state, {**delta, 'cursor':2})
    def test_ambiguous_submit_never_marked_handled(self):
        state = {'account':'tester', 'items':[{'post_id':'1','status':'pending'}], 'events':[], 'handled':[]}
        delta = {'account':'tester', 'cursor':1, 'events':[{'post_id':'1','status':'submitting'}], 'items':[{'post_id':'1','status':'submitting','reply_url':None}], 'due_at':None}
        self.assertEqual(merge(state, delta)['handled'], [])
