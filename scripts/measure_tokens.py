#!/usr/bin/env python3
"""Explicit local text counts or recorded session-usage deltas; no model calls."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path


def snapshot(path):
    latest = None
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            payload = row.get('payload', {})
            if row.get('type') == 'event_msg' and payload.get('type') == 'token_count':
                info = payload.get('info') or {}
                if isinstance(info.get('total_token_usage'), dict):
                    latest = {'event_at': row.get('timestamp'), 'usage': info['total_token_usage']}
    if latest is None:
        raise ValueError('No recorded token_count with cumulative usage; cannot measure')
    return dict(latest, captured_at=datetime.now(timezone.utc).isoformat())


def delta(before, after):
    keys = ('input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_output_tokens', 'total_tokens')
    if after['event_at'] <= before['event_at']:
        raise ValueError('No newer usage event; interval not measured')
    result = {}
    for key in keys:
        a, b = before['usage'].get(key), after['usage'].get(key)
        if not isinstance(a, int) or not isinstance(b, int) or b < a:
            raise ValueError('Missing or reset counter: ' + key)
        result[key] = b-a
    result['uncached_input_tokens'] = result['input_tokens'] - result['cached_input_tokens']
    if result['uncached_input_tokens'] < 0:
        raise ValueError('Cached input cannot exceed input')
    return {'from_event': before['event_at'], 'through_event': after['event_at'], 'recorded_usage': result,
            'note': 'Includes conversation history and tool context; not skill-only, not a final bill.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    text = sub.add_parser('text')
    text.add_argument('--files', nargs='+', type=Path, required=True)
    snap = sub.add_parser('snapshot')
    snap.add_argument('--log', type=Path, required=True)
    diff = sub.add_parser('diff')
    diff.add_argument('--before', type=Path, required=True)
    diff.add_argument('--after', type=Path, required=True)
    for child in (text, snap, diff):
        child.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.mode == 'snapshot':
        result = snapshot(args.log)
    elif args.mode == 'diff':
        result = delta(json.loads(args.before.read_text()), json.loads(args.after.read_text()))
    else:
        try:
            import tiktoken
        except ImportError:
            parser.error('text mode requires optional package tiktoken')
        encoder = tiktoken.get_encoding('o200k_base')
        entries = []
        for path in args.files:
            value = path.read_text(encoding='utf-8')
            entries.append({'file': path.name, 'characters': len(value), 'tokens': len(encoder.encode(value))})
        result = {'encoding': 'o200k_base', 'scope': 'text_only_not_model_billing', 'files': entries,
                  'total_tokens': sum(row['tokens'] for row in entries)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
