import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('meter',Path(__file__).resolve().parents[1]/'scripts/measure_tokens.py')
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class MeterTests(unittest.TestCase):
    def test_usage_subsets_not_double_counted(self):
        a={'event_at':'2026-11-04T00:00:00Z','usage':{'input_tokens':100,'cached_input_tokens':70,'output_tokens':10,'reasoning_output_tokens':4,'total_tokens':110}}
        b={'event_at':'2026-11-04T00:01:00Z','usage':{'input_tokens':300,'cached_input_tokens':250,'output_tokens':30,'reasoning_output_tokens':14,'total_tokens':330}}
        r=m.delta(a,b)['recorded_usage']
        self.assertEqual(r['total_tokens'],220)
        self.assertEqual(r['uncached_input_tokens'],20)
        self.assertEqual(r['reasoning_output_tokens'],10)

    def test_missing_usage_is_not_zero(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'session.jsonl';p.write_text('{"type":"event_msg","payload":{"type":"token_count","info":null}}\n')
            with self.assertRaises(ValueError):m.snapshot(p)

    def test_snapshot_ignores_partial_last_line_and_text(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'session.jsonl'
            p.write_text(json.dumps({'timestamp':'2026-11-04T00:00:00Z','type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':{'input_tokens':4}}}})+'\n{"unfinished"')
            r=m.snapshot(p)
            self.assertEqual(r['usage'],{'input_tokens':4})
            self.assertNotIn('chat',r)


if __name__=='__main__':unittest.main()
