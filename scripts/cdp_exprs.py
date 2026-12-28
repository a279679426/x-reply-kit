#!/usr/bin/env python3
"""Print compact CDP Runtime.evaluate expressions for X reply flow.

Use with cursor-ide-browser browser_cdp method Runtime.evaluate.
Agents must NOT invent long DOM walks; copy these strings.
Does not talk to the browser itself.
"""
from __future__ import annotations

import argparse
import json
import sys


# Feed: return small JSON only — never dump outerHTML / accessibility trees.
EXTRACT_FEED = r"""(() => {
  const posts = [];
  const arts = document.querySelectorAll('article[data-testid="tweet"]');
  for (const a of arts) {
    if (posts.length >= 12) break;
    const link = a.querySelector('a[href*="/status/"]');
    if (!link) continue;
    const m = link.href.match(/\/([^\/]+)\/status\/(\d+)/);
    if (!m) continue;
    const t = a.innerText || '';
    const time = a.querySelector('time');
    const dt = time && time.getAttribute('datetime');
    const ageMin = dt ? Math.round((Date.now() - Date.parse(dt)) / 60000) : null;
    const rm = t.match(/(\d[\d,\.]*)\s*(?:replies|回复|則回覆)/i);
    const vm = t.match(/(\d[\d,\.]*)\s*(?:views|次查看|瀏覽)/i);
    const parseN = (s) => {
      if (!s) return null;
      const x = s.replace(/,/g, '');
      if (/k$/i.test(x)) return Math.round(parseFloat(x) * 1000);
      if (/m$/i.test(x)) return Math.round(parseFloat(x) * 1e6);
      const n = parseInt(x, 10);
      return Number.isFinite(n) ? n : null;
    };
    posts.push({
      author: m[1],
      id: m[2],
      age_min: ageMin,
      replies: parseN(rm && rm[1]),
      views: parseN(vm && vm[1]),
      text: t.slice(0, 180).replace(/\s+/g, ' '),
    });
  }
  return JSON.stringify({n: posts.length, posts});
})()"""


ELIGIBILITY = r"""((ageMin, replies, views, kind, lang) => {
  const a = Number(ageMin), r = replies == null ? null : Number(replies), v = views == null ? null : Number(views);
  const okAge = Number.isFinite(a) && a >= 0 && a < 180;
  const okFloor = (r != null && r >= 5) || (v != null && v >= 500);
  const crowdedEnAi = kind === 'ai' && lang === 'en' && r != null && r > 30;
  const okEng = okFloor && !crowdedEnAi;
  return JSON.stringify({eligible: !!(okAge && okEng), okFloor: !!okFloor, crowdedEnAi: !!crowdedEnAi, okAge, okEng, ageMin: a, replies: r, views: v, kind: kind || null, lang: lang || null});
})"""


DETAIL_VERIFY = r"""(() => {
  const art = document.querySelector('article[data-testid="tweet"]');
  if (!art) return JSON.stringify({ok: false, reason: 'no_article'});
  const link = art.querySelector('a[href*="/status/"]');
  const m = link && link.href.match(/\/([^\/]+)\/status\/(\d+)/);
  const time = art.querySelector('time');
  const dt = time && time.getAttribute('datetime');
  const ageMin = dt ? Math.round((Date.now() - Date.parse(dt)) / 60000) : null;
  const t = art.innerText || '';
  const rm = t.match(/(\d[\d,\.]*)\s*(?:replies|回复|則回覆)/i);
  const vm = t.match(/(\d[\d,\.]*)\s*(?:views|次查看|瀏覽)/i);
  const parseN = (s) => {
    if (!s) return null;
    const x = s.replace(/,/g, '');
    if (/k$/i.test(x)) return Math.round(parseFloat(x) * 1000);
    if (/m$/i.test(x)) return Math.round(parseFloat(x) * 1e6);
    const n = parseInt(x, 10);
    return Number.isFinite(n) ? n : null;
  };
  return JSON.stringify({
    ok: true,
    author: m && m[1],
    id: m && m[2],
    age_min: ageMin,
    replies: parseN(rm && rm[1]),
    views: parseN(vm && vm[1]),
    text: t.slice(0, 220).replace(/\s+/g, ' '),
  });
})()"""


COMPOSE_READY = r"""(() => {
  const boxes = [...document.querySelectorAll('[data-testid="tweetTextarea_0"], [role="textbox"]')];
  const box = boxes.find(b => b.offsetParent !== null) || boxes[0];
  const reply = document.querySelector('[data-testid="tweetButton"], [data-testid="tweetButtonInline"]');
  const r = reply && reply.getBoundingClientRect();
  return JSON.stringify({
    hasBox: !!box,
    boxCount: boxes.length,
    replyVisible: !!(reply && r && r.width > 0),
    replyXY: r ? {x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2)} : null,
    url: location.href,
  });
})()"""


VERIFY_OWN_REPLY = r"""((needle) => {
  const arts = [...document.querySelectorAll('article[data-testid="tweet"]')];
  const hit = arts.some(a => (a.innerText || '').includes(needle));
  const me = arts.some(a => !!a.querySelector('a[href*="/dingcompromise"]'));
  return JSON.stringify({foundNeedle: hit, foundAccount: me, n: arts.length});
})"""


def insert_text_expr(text: str) -> str:
    """Build insertText IIFE; text is JSON-escaped into the expression.

    Clears via selectNodeContents+delete (avoids duplicate paste), then
    insertText + input nudge so Reply enables without a fragile '.' keypress.
    """
    payload = json.dumps(text, ensure_ascii=False)
    return (
        '(() => {\n'
        f'  const text = {payload};\n'
        '  const boxes = [...document.querySelectorAll(\'[data-testid="tweetTextarea_0"], [role="textbox"]\')];\n'
        '  const box = boxes.find(b => b.offsetParent !== null) || boxes[0];\n'
        '  if (!box) return JSON.stringify({ok: false, reason: "no_box"});\n'
        '  box.focus();\n'
        '  const sel = window.getSelection();\n'
        '  const range = document.createRange();\n'
        '  range.selectNodeContents(box);\n'
        '  sel.removeAllRanges();\n'
        '  sel.addRange(range);\n'
        '  document.execCommand("delete");\n'
        '  document.execCommand("insertText", false, text);\n'
        '  box.dispatchEvent(new InputEvent("input", {bubbles: true, inputType: "insertText", data: text}));\n'
        '  document.execCommand("insertText", false, " ");\n'
        '  document.execCommand("delete");\n'
        '  const got = (box.innerText || box.textContent || "").trim().slice(0, 80);\n'
        '  const btn = document.querySelector(\'[data-testid="tweetButton"], [data-testid="tweetButtonInline"]\');\n'
        '  const disabled = btn ? btn.getAttribute("aria-disabled") : null;\n'
        '  return JSON.stringify({ok: got.length > 0, preview: got, replyDisabled: disabled});\n'
        '})()'
    )


def eligibility_call(age_min, replies, views, kind=None, lang=None) -> str:
    return (
        f'{ELIGIBILITY}({json.dumps(age_min)}, '
        f'{json.dumps(replies)}, {json.dumps(views)}, '
        f'{json.dumps(kind)}, {json.dumps(lang)})'
    )


def verify_own_reply_call(needle: str) -> str:
    return f'{VERIFY_OWN_REPLY}({json.dumps(needle, ensure_ascii=False)})'


EXPRS = {
    'extract-feed': EXTRACT_FEED,
    'detail-verify': DETAIL_VERIFY,
    'compose-ready': COMPOSE_READY,
}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)

    for name in EXPRS:
        sub.add_parser(name, help=f'print {name} expression')

    pe = sub.add_parser('eligibility', help='print eligibility IIFE call')
    pe.add_argument('--age-min', type=float, required=True)
    pe.add_argument('--replies', type=float, default=None)
    pe.add_argument('--views', type=float, default=None)
    pe.add_argument('--kind', choices=('ai', 'social'), default=None)
    pe.add_argument('--lang', choices=('zh', 'en'), default=None)

    pi = sub.add_parser('insert-text', help='print insertText expression')
    pi.add_argument('--text', required=True)

    pv = sub.add_parser('verify-own', help='print verify-own-reply call')
    pv.add_argument('--needle', required=True)

    sub.add_parser('list', help='list expression names')

    args = p.parse_args(argv)
    if args.cmd == 'list':
        print(json.dumps(['extract-feed', 'detail-verify', 'compose-ready',
                          'eligibility', 'insert-text', 'verify-own']))
        return 0
    if args.cmd in EXPRS:
        sys.stdout.write(EXPRS[args.cmd])
        return 0
    if args.cmd == 'eligibility':
        sys.stdout.write(eligibility_call(
            args.age_min, args.replies, args.views, args.kind, args.lang))
        return 0
    if args.cmd == 'insert-text':
        sys.stdout.write(insert_text_expr(args.text))
        return 0
    if args.cmd == 'verify-own':
        sys.stdout.write(verify_own_reply_call(args.needle))
        return 0
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
