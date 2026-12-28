#!/usr/bin/env python3
"""Rank observed posts and prepare a draft-only queue. No network or posting."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
from urllib.parse import urlsplit


def stamp(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('timezone required')
    return result.astimezone(timezone.utc)


def post_id(url):
    parsed = urlsplit(url)
    parts = parsed.path.strip('/').split('/')
    if parsed.scheme != 'https' or parsed.hostname not in {'x.com', 'twitter.com', 'www.x.com', 'www.twitter.com'}:
        raise ValueError('Expected an https X post URL')
    if len(parts) < 3 or parts[1] != 'status' or not parts[2].isdigit():
        raise ValueError('Expected /author/status/id')
    return parts[2]


def evaluate(post, now, topic='ai'):
    result = {'url': post.get('url'), 'eligible': False}
    try:
        result['post_id'] = post_id(post['url'])
        published = stamp(post['published_at'])
        age = (now - published).total_seconds()
        result['age_seconds'] = round(age, 2)
        window_hours = 1 if topic == 'social' else 3
        if not 0 <= age < window_hours * 3600:
            raise ValueError('outside_one_hour_window' if topic == 'social' else 'outside_under_three_hour_window')
        relevance = 'social_relevant' if topic == 'social' else 'ai_relevant'
        if post.get(relevance) is not True:
            raise ValueError('not_classified_' + relevance)
        samples = {}
        for sample in post['observations']:
            time = stamp(sample['observed_at'])
            views = sample.get('views')
            replies = sample.get('replies')
            for name, value in (('views', views), ('replies', replies)):
                if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
                    raise ValueError(name + '_must_be_nonnegative_integer; unknown_is_not_zero')
            if not published <= time <= now:
                raise ValueError('observation_outside_post_lifetime')
            if time in samples and samples[time] != (views, replies):
                raise ValueError('conflicting_counts_at_same_timestamp')
            samples[time] = (views, replies)
        observations = sorted(samples.items())
        if not observations:
            raise ValueError('no_observations')
        last_time, (last_views, last_replies) = observations[-1]
        if (now - last_time).total_seconds() > 300:
            raise ValueError('latest_observation_older_than_five_minutes')
        # Unified floor: views>=500 or replies>=5. English AI ceiling: replies>30 skip.
        if not ((last_views is not None and last_views >= 500) or
                (last_replies is not None and last_replies >= 5)):
            raise ValueError('neither_views_500_nor_replies_5')
        language = post.get('language')
        if topic == 'ai' and language == 'en' and last_replies is not None and last_replies > 30:
            raise ValueError('en_ai_replies_over_30')
        result.update(eligible=True, views=last_views, replies=last_replies, observations=len(observations),
                      observed_at=last_time.isoformat(), expires_at=(published + timedelta(hours=window_hours)).isoformat(),
                      observed_growth_per_minute=None,
                      growth_status='views_unknown' if last_views is None else 'single_snapshot',
                      lifetime_average_per_minute=(round(last_views / max((last_time-published).total_seconds()/60, 1), 2)
                                                  if last_views is not None else None),
                      draft=post.get('draft'), text=post.get('text', ''),
                      topic=topic, language=language,
                      content_type=post.get('content_type'),
                      major_event=post.get('major_event') is True)
        prior = next(((t, v[0]) for t, v in reversed(observations[:-1])
                      if v[0] is not None and (last_time-t).total_seconds() >= 120), None)
        if prior and last_views is not None:
            time, views = prior
            delta = last_views - views
            result['growth_status'] = 'counter_decreased' if delta < 0 else 'observed_growth'
            if delta >= 0:
                result['growth_interval_seconds'] = (last_time-time).total_seconds()
                result['view_gain'] = delta
                result['observed_growth_per_minute'] = round(delta / ((last_time-time).total_seconds()/60), 2)
        elif len(observations) > 1 and last_views is not None:
            result['growth_status'] = 'sample_interval_too_short'
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        result['reason'] = str(exc)
    return result


def build_queue(posts, now, handled=(), topic='ai', preferred_language=None):
    if topic not in ('ai', 'social'):
        raise ValueError('topic must be ai or social')
    accepted, rejected, seen = [], [], set(handled)
    for post in posts:
        result = evaluate(post, now, topic)
        identity = result.get('post_id')
        if identity in seen:
            result.update(eligible=False, reason='duplicate_or_already_handled')
        if identity and result['eligible']:
            seen.add(identity)
        (accepted if result['eligible'] else rejected).append(result)
    accepted.sort(key=lambda r: (topic == 'ai' and r['major_event'],
                                bool(preferred_language and r['language'] == preferred_language),
                                r['observed_growth_per_minute'] is not None,
                                r['observed_growth_per_minute'] or 0,
                                r['lifetime_average_per_minute'] or 0,
                                r['replies'] or 0), reverse=True)
    for row in accepted:
        row['suggested_gap_seconds'] = random.SystemRandom().randint(1, 60)
        row['draft_status'] = 'needs_human_review' if row['draft'] else 'needs_draft'
    return {'created_at': now.isoformat(), 'topic': topic, 'preferred_language': preferred_language,
            'mode': 'draft_only', 'auto_send_enabled': False,
            'timer_started': False, 'candidates': accepted, 'excluded': rejected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--handled', type=Path)
    parser.add_argument('--topic', choices=('ai', 'social'), default='ai')
    parser.add_argument('--preferred-language', choices=('zh', 'en'))
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding='utf-8'))
    history = json.loads(args.handled.read_text(encoding='utf-8'))['post_ids'] if args.handled else []
    result = build_queue(data['posts'], datetime.now(timezone.utc), history,
                         args.topic, args.preferred_language)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'mode': result['mode'], 'eligible': len(result['candidates']),
                      'excluded': len(result['excluded']), 'output': str(args.output)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
