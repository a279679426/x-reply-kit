#!/usr/bin/env python3
"""Report current account policy window; no scheduling, UI or posting."""
import argparse
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def window(at):
    if at.tzinfo is None:
        raise ValueError('timezone required')
    local = at.astimezone(ZoneInfo('Asia/Shanghai'))
    start = local.replace(minute=30 if local.minute >= 30 else 0, second=0, microsecond=0)
    active = local.hour < 2 or local.hour >= 8
    next_collection = start + timedelta(minutes=30)
    if 2 <= next_collection.hour < 8:
        next_collection = next_collection.replace(hour=8, minute=0)
    return {'timezone': 'Asia/Shanghai', 'observed_at': local.isoformat(),
            'active': active,
            'next_collection_at': next_collection.isoformat(),
            'collection_window_start': start.isoformat(),
            'collection_window_end': (start + timedelta(minutes=30)).isoformat(),
            # Alternate AI / social every 30 minutes (08:00 AI, 08:30 social, 09:00 AI, …).
            'topic': (
                'ai' if (local.hour * 2 + (1 if local.minute >= 30 else 0)) % 2 == 0 else 'social'
            ) if active else None,
            'preferred_language': 'zh' if 8 <= local.hour < 22 else 'en',
            'preferred_language_target_share': 0.75,
            'preferred_language_share_range': [0.7, 0.8],
            'min_gap_seconds': 1, 'max_gap_seconds': 60,
            'max_replies': None, 'timer_started': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--at', help='ISO timestamp with timezone; defaults to now')
    args = parser.parse_args()
    at = datetime.fromisoformat(args.at.replace('Z', '+00:00')) if args.at else datetime.now(ZoneInfo('Asia/Shanghai'))
    print(json.dumps(window(at), ensure_ascii=False))
