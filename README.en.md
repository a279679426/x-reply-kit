# x-reply-kit

English · [简体中文](README.md)

**Rank supplied X posts and prepare a local reply queue for human review.**

Start with two synthetic posts and inspect the accepted and excluded records before considering any browser integration.

## What you can do

- Inputs contain a timestamp, views, and replies
- Outputs are a reviewable local queue
- Exclusions are visible before a reviewer drafts a reply

## Quick start

Run the example in a disposable checkout. Open \`queue.json\` to find one accepted and one excluded synthetic post. The example only touches local files.

~~~sh
python example.py
python scripts/rank_candidates.py --input sample.json --output queue.json
~~~

## Project entry point

[example.py](example.py)

## Verification

The offline sample produces one candidate and one exclusion. The Python suite has 34 passing tests. The Node suite has 23 passing tests under a Windows-platform simulation.

For the browser integration and license terms, see the [project notes](README.md), [project license](LICENSE), and [upstream license](UPSTREAM-LICENSE.txt).

## Feedback and collaboration

Open an issue with your workflow, a redacted example, or a reproducible problem.
