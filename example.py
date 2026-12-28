import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
now = datetime.now(timezone.utc)
posts = [{'url': 'https://x.com/example/status/' + str(i),
          'published_at': (now - timedelta(minutes=10)).isoformat(),
          'ai_relevant': True,
          'observations': [{'observed_at': now.isoformat(), 'views': views, 'replies': 2}]}
         for i, views in [(1, 1400), (2, 50)]]
Path('sample.json').write_text(json.dumps({'posts': posts}, indent=2), encoding='utf-8')
