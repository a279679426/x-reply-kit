#!/usr/bin/env python3
"""Persist a native helper snapshot/delta; no UI, timer or posting permission."""
import argparse
import json
import os
import tempfile
from pathlib import Path


def atomic_json(path, value):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(value, stream, ensure_ascii=False, separators=(',', ':'))
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def merge(state, delta):
    if state['account'] != delta['account']:
        raise ValueError('Account mismatch')
    cursor = state.get('cursor', len(state.get('events', [])))
    end = delta['cursor']
    begin = end - len(delta['events'])
    if end == cursor and state.get('events', [])[begin:end] == delta['events']:
        return state  # Safe to repeat after a write acknowledgment was lost.
    if begin != cursor or end < cursor:
        raise ValueError('Missing or out-of-order delta; retain input and inspect')
    result = json.loads(json.dumps(state))
    index = {str(row['post_id']): row for row in result['items']}
    for row in delta['items']:
        if str(row['post_id']) not in index:
            raise ValueError('Unknown parent in delta')
        index[str(row['post_id'])].update(row)
    result['events'] = result.get('events', []) + delta['events']
    result['cursor'] = end
    result['due_at'] = delta['due_at']
    # Only helper-verified sent entries can enter handled.
    sent = {str(row['post_id']) for row in delta['items'] if row['status'] == 'sent' and row.get('reply_url')}
    result['handled'] = sorted(set(map(str, result.get('handled', []))) | sent)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True, help='Unique per-batch state file')
    parser.add_argument('--input', type=Path, required=True, help='Full snapshot initially; delta thereafter')
    parser.add_argument('--handled', type=Path, required=True)
    args = parser.parse_args()
    incoming = json.loads(args.input.read_text())
    if args.state.exists():
        result = merge(json.loads(args.state.read_text()), incoming)
    else:
        if 'cursor' in incoming:
            raise ValueError('Save the initial full snapshot before applying deltas')
        result = incoming
        result['cursor'] = len(result.get('events', []))
    atomic_json(args.state, result)
    handled = json.loads(args.handled.read_text()) if args.handled.exists() else {'post_ids': []}
    handled['post_ids'] = sorted(set(map(str, handled.get('post_ids', []))) | set(map(str, result.get('handled', []))))
    atomic_json(args.handled, handled)
    print(json.dumps({'saved': str(args.state), 'cursor': result['cursor'], 'due_at': result.get('due_at')}))


if __name__ == '__main__':
    main()
