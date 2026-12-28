#!/usr/bin/env python3
"""Persist one successful reply into the account workdir.

Replaces ad-hoc _persist_once.py rewrites every send. Atomic UTF-8 writes.
Does not post, browse, or unlock anything.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(text, encoding='utf-8')
    tmp.replace(path)


def _load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding='utf-8'))


def _now_shanghai() -> datetime:
    return datetime.now(ZoneInfo('Asia/Shanghai'))


def _period(now: datetime) -> str:
    # account-rules: 08:00–22:00 = day language bucket; else night
    return 'day' if 8 <= now.hour < 22 else 'night'


def claim(workdir: Path, *, post_id: str) -> dict:
    """Reserve post_id in handled.json BEFORE clicking Reply.

    Prevents double-send when compose UI stays put after a successful post,
    or when a resumed session retries the same in_reply_to.
    Does not touch language-stats or sent-*-lines.jsonl.
    """
    post_id = str(post_id).strip()
    if not post_id:
        raise ValueError('post_id required')

    handled_path = workdir / 'handled.json'
    handled = _load_json(handled_path, {'post_ids': [], 'updated_at': None})
    ids = list(handled.get('post_ids') or [])
    already = post_id in ids
    claimed_at = _now_shanghai().isoformat(timespec='seconds')
    if not already:
        ids.append(post_id)
        handled = {'post_ids': ids, 'updated_at': claimed_at, 'count': len(ids)}
        _atomic_write(handled_path, json.dumps(handled, ensure_ascii=False, indent=2) + '\n')

    return {
        'ok': True,
        'claimed': not already,
        'already_handled': already,
        'post_id': post_id,
        'claimed_at': claimed_at,
        'handled_count': len(ids),
        'paths': {'handled': str(handled_path)},
    }


def persist(
    workdir: Path,
    *,
    kind: str,
    lang: str,
    post_id: str,
    author: str,
    text: str,
    url: str | None = None,
    sent_at: str | None = None,
) -> dict:
    if kind not in ('ai', 'social'):
        raise ValueError('kind must be ai or social')
    if lang not in ('zh', 'en'):
        raise ValueError('lang must be zh or en')
    post_id = str(post_id).strip()
    if not post_id:
        raise ValueError('post_id required')
    text = text.strip()
    if not text:
        raise ValueError('text required')

    now = _now_shanghai()
    sent_at = sent_at or now.isoformat(timespec='seconds')
    period = _period(now)
    url = url or f'https://x.com/{author.lstrip("@")}/status/{post_id}'

    handled_path = workdir / 'handled.json'
    stats_path = workdir / 'language-stats.json'
    lines_path = workdir / (f'sent-{kind}-lines.jsonl')

    handled = _load_json(handled_path, {'post_ids': [], 'updated_at': None})
    ids = list(handled.get('post_ids') or [])
    already = post_id in ids
    if not already:
        ids.append(post_id)
    handled = {'post_ids': ids, 'updated_at': sent_at, 'count': len(ids)}
    _atomic_write(handled_path, json.dumps(handled, ensure_ascii=False, indent=2) + '\n')

    stats = _load_json(stats_path, {})
    bucket = (
        stats.setdefault(kind, {})
        .setdefault(period, {'zh': 0, 'en': 0})
    )
    # If claim() already reserved the id, still record this first confirmed send.
    lines_existing = False
    if lines_path.exists():
        needle = f'"post_id": "{post_id}"'
        lines_existing = needle in lines_path.read_text(encoding='utf-8')

    if not lines_existing:
        bucket[lang] = int(bucket.get(lang) or 0) + 1
        stats['updated_at'] = sent_at
        _atomic_write(stats_path, json.dumps(stats, ensure_ascii=False, indent=2) + '\n')
        with lines_path.open('a', encoding='utf-8') as f:
            f.write(json.dumps({
                'post_id': post_id,
                'author': author.lstrip('@'),
                'lang': lang,
                'kind': kind,
                'period': period,
                'text': text,
                'url': url,
                'sent_at': sent_at,
            }, ensure_ascii=False) + '\n')
    else:
        stats['updated_at'] = sent_at
        _atomic_write(stats_path, json.dumps(stats, ensure_ascii=False, indent=2) + '\n')

    return {
        'ok': True,
        'already_handled': already,
        'already_logged': lines_existing,
        'post_id': post_id,
        'kind': kind,
        'lang': lang,
        'period': period,
        'stats': bucket,
        'handled_count': len(ids),
        'paths': {
            'handled': str(handled_path),
            'stats': str(stats_path),
            'lines': str(lines_path),
        },
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workdir', required=True, type=Path)
    p.add_argument('--claim', action='store_true',
                   help='Reserve post_id in handled.json before Reply click')
    p.add_argument('--kind', choices=('ai', 'social'))
    p.add_argument('--lang', choices=('zh', 'en'))
    p.add_argument('--post-id', required=True)
    p.add_argument('--author')
    p.add_argument('--text')
    p.add_argument('--url')
    p.add_argument('--sent-at')
    args = p.parse_args(argv)
    try:
        if args.claim:
            result = claim(args.workdir, post_id=args.post_id)
        else:
            if not args.kind or not args.lang or not args.author or not args.text:
                raise ValueError('--kind --lang --author --text required unless --claim')
            result = persist(
                args.workdir,
                kind=args.kind,
                lang=args.lang,
                post_id=args.post_id,
                author=args.author,
                text=args.text,
                url=args.url,
                sent_at=args.sent_at,
            )
    except Exception as e:
        print(json.dumps({'ok': False, 'error': str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
