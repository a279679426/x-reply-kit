import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    'persist_sent',
    Path(__file__).resolve().parents[1] / 'scripts' / 'persist_sent.py',
)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class PersistSentTests(unittest.TestCase):
    def test_first_send_updates_all_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            r = m.persist(
                root,
                kind='social',
                lang='zh',
                post_id='123',
                author='someone',
                text='来串门啦',
                sent_at='2026-11-06T01:10:00+08:00',
            )
            self.assertTrue(r['ok'])
            self.assertFalse(r['already_handled'])
            handled = json.loads((root / 'handled.json').read_text(encoding='utf-8'))
            self.assertEqual(handled['post_ids'], ['123'])
            stats = json.loads((root / 'language-stats.json').read_text(encoding='utf-8'))
            self.assertEqual(stats['social'][r['period']]['zh'], 1)
            lines = (root / 'sent-social-lines.jsonl').read_text(encoding='utf-8').strip().splitlines()
            self.assertEqual(len(lines), 1)
            row = json.loads(lines[0])
            self.assertEqual(row['text'], '来串门啦')
            self.assertEqual(row['author'], 'someone')

    def test_duplicate_does_not_double_count(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            m.persist(root, kind='ai', lang='en', post_id='9', author='a', text='hi',
                      sent_at='2026-11-06T01:10:00+08:00')
            r2 = m.persist(root, kind='ai', lang='en', post_id='9', author='a', text='hi again',
                           sent_at='2026-11-06T01:11:00+08:00')
            self.assertTrue(r2['already_handled'])
            stats = json.loads((root / 'language-stats.json').read_text(encoding='utf-8'))
            self.assertEqual(stats['ai'][r2['period']]['en'], 1)
            lines = (root / 'sent-ai-lines.jsonl').read_text(encoding='utf-8').strip().splitlines()
            self.assertEqual(len(lines), 1)


class CdpExprsTests(unittest.TestCase):
    def test_insert_text_embeds_json(self):
        spec2 = importlib.util.spec_from_file_location(
            'cdp_exprs',
            Path(__file__).resolve().parents[1] / 'scripts' / 'cdp_exprs.py',
        )
        c = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(c)
        expr = c.insert_text_expr('你好"世界"\n第二行')
        self.assertIn('insertText', expr)
        self.assertIn('\\n', expr)
        self.assertIn('世界', expr)
        feed = c.EXPRS['extract-feed']
        self.assertIn('JSON.stringify', feed)
        self.assertNotIn('outerHTML', feed)


if __name__ == '__main__':
    unittest.main()
