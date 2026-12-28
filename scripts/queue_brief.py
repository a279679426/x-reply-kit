#!/usr/bin/env python3
"""Small model-facing queue, or merge one batch of drafts. Never sends replies."""
import argparse
import json
import os
from pathlib import Path


def brief(queue):
    # Preserve original text and every candidate; remove redundant ranking diagnostics.
    keys = ('post_id', 'url', 'text', 'language', 'topic', 'major_event',
            'expires_at', 'replies', 'views')
    return {'topic': queue.get('topic'), 'preferred_language': queue.get('preferred_language'),
            'candidates': [{k: row.get(k) for k in keys}
                           for row in queue['candidates'] if row.get('eligible') is True]}


def merge_drafts(queue, drafts):
    rows = {str(row['post_id']): row for row in queue['candidates']}
    if not isinstance(drafts, dict) or not set(drafts).issubset(rows):
        raise ValueError('Drafts must map known post_id strings to text')
    for post_id, text in drafts.items():
        if not isinstance(text, str) or not text.strip() or '\n' in text or '\r' in text:
            raise ValueError('Expected nonempty single-line drafts')
        if len(text.encode('utf-16-le')) // 2 > 500:
            raise ValueError('Draft exceeds 500 JavaScript characters')
        if rows[post_id].get('eligible') is not True:
            raise ValueError('Cannot draft an ineligible candidate')
    result = json.loads(json.dumps(queue))
    for row in result['candidates']:
        if str(row['post_id']) in drafts:
            row['draft'] = drafts[str(row['post_id'])]
            row['draft_status'] = 'ready'
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('queue', type=Path)
    parser.add_argument('--drafts', type=Path, help='JSON object mapping post_id to exact reply text')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    queue = json.loads(args.queue.read_text())
    result = merge_drafts(queue, json.loads(args.drafts.read_text())) if args.drafts else brief(queue)
    encoded = json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n'
    if args.output:
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=args.output.parent,
                                         delete=False) as stream:
            temp = Path(stream.name)
            try:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException:
                temp.unlink(missing_ok=True)
                raise
        try:
            temp.replace(args.output)
        finally:
            temp.unlink(missing_ok=True)
        print(json.dumps({'output': str(args.output), 'candidates': len(result['candidates'])}))
    else:
        print(encoded, end='')


if __name__ == '__main__':
    main()
