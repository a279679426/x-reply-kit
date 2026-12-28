# X Reply Kit

[简体中文](README.md) · **English** · [Try the filter](https://a279679426.github.io/en/x-reply-kit.html#demo) · [Read the guide](https://a279679426.github.io/en/guide-x-reply-kit.html)

## How do I filter X (Twitter) posts offline and see why a post was skipped?

Turn observations of X posts into a local review queue. Inspect why a post was excluded before deciding which conversations deserve a reply.

34 tests passed. One of two mock posts qualified. Raising replies from 2 to 5 on the 50-view post admitted both. Auto-send stayed off.

## Try it offline

Run these commands together in a fresh checkout with Python 3.11+. They write `sample.json` and `queue.json` locally and require no X account.

```sh
python example.py
python scripts/rank_candidates.py --input sample.json --output queue.json
```

## Two posts, two outcomes

| Post | Views | Replies | Queue |
| --- | --- | --- | --- |
| 1 | 1,400 | 2 | `candidates` |
| 2 | 50 | 2 | `excluded` |

The age window is under three hours for AI and under one hour for social. The minimum engagement check requires 500 views or five replies.

In `queue.json` the second post carries the reason `neither_views_500_nor_replies_5`. Generate fresh timestamps before repeating the run.

## Check the ranking rules

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

## Usage notes

Pass `--handled` a JSON file with a `post_ids` array to skip posts already reviewed. The offline path only ranks candidates. Review drafts manually. Browser integration has not been tested on a live account.

## Feedback and collaboration

Open an issue with your use case, redacted input and expected result. For a ranking discrepancy, include the observation time and the expected decision.

## Files and resources

[example.py](example.py) · [scripts/rank_candidates.py](scripts/rank_candidates.py) · [SKILL.md](SKILL.md) · [License](LICENSE) · [Third-party license](UPSTREAM-LICENSE.txt)
