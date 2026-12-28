const { test } = require('node:test');
const assert = require('node:assert/strict');
const { createReplyBatch } = require('../scripts/batch_reply.js');

const start = Date.parse('2026-11-04T02:00:00+08:00');
function row(id = '123') {
  return { url: `https://x.com/author/status/${id}`, expires_at: new Date(start + 1800000).toISOString(),
    eligible: true, views: 2000, draft: 'Which permissions are granted?' };
}
function page({ filled = false, sent = false, account = 'tester', parent = '123', urlAccount = account } = {}) {
  return `Window: X
0 标准窗口
  9 文本栏 (settable) 地址和搜索栏, Value: x.com/author/status/${parent}, Placeholder: search
  42 link Profile, Value: x.com/${account}
  55 文本 @${account}
  60 按钮 Replying to @author
  61 文本输入区 (settable) Post text, Value: ${filled ? row().draft : ''}
  62 按钮 Reply
${sent ? `  70 container Tester @${account} Now ${row().draft}
    71 link Now, Value: x.com/${urlAccount}/status/999
    72 文本 ${row().draft}` : ''}`;
}
function fixture(states, overrides = {}) {
  let clock = start;
  const actions = [];
  const app = {
    async getAXState() { return states.shift() ?? ''; },
    async pressKey(key) { actions.push(['key', key]); },
    async paste(text) { actions.push(['paste', text]); },
    async click(id) { actions.push(['click', id]); },
  };
  const batch = createReplyBatch({ app, queue: [row()], account: 'tester', authorized: true,
    minGapSeconds: 61, maxGapSeconds: 61, now: () => clock, ...overrides });
  return { batch, app, actions, advance(ms) { clock += ms; } };
}
test('draft-only mode performs no UI action', async () => {
  const f = fixture([], { authorized: false });
  assert.equal((await f.batch.step()).status, 'draft_only');
  assert.equal(f.actions.length, 0);
});
test('one step verifies text, sends once and records a permanent link', async () => {
  const f = fixture([page(), page({ filled: true }), page({ sent: true })]);
  assert.equal((await f.batch.step()).reply_url, 'https://x.com/tester/status/999');
  assert.equal((await f.batch.step()).status, 'complete');
  assert.equal(f.actions.filter(a => a[0] === 'click' && a[1] === 62).length, 1);
  assert.deepEqual(f.batch.snapshot().handled, ['123']);
});
test('native navigation uses the observed address bar and verifies the target before drafting', async () => {
  const f = fixture([page({ parent: '456' }), page(), page(), page({ filled: true }), page({ sent: true })]);
  f.app.setValue = async (id, value) => f.actions.push(['setValue', id, value]);
  assert.equal((await f.batch.step()).status, 'sent');
  assert.ok(f.actions.some(a => a[0] === 'setValue' && a[1] === 9 && a[2] === row().url));
  assert.equal(f.actions.some(a => a[0] === 'key' && a[1] === 'super+l'), false);
  assert.equal(f.actions.some(a => a[0] === 'key' && a[1] === 'ctrl+l'), false);
});
test('windows chrome uses ctrl+l when setValue is unavailable', async () => {
  const f = fixture([page(), page({ filled: true }), page({ sent: true })]);
  assert.equal((await f.batch.step()).status, 'sent');
  assert.ok(f.actions.some(a => a[0] === 'key' && a[1] === 'ctrl+l'));
});
test('windows uia labels can navigate, fill and submit', async () => {
  const uia = `Window: X
0 window
  9 edit Address and search bar, Value: x.com/author/status/123, Placeholder: search
  42 link Profile, Value: x.com/tester
  55 文本 @tester
  60 按钮 Replying to @author
  61 edit Post text, Value: 
  62 button Reply`;
  const filled = uia.replace('61 edit Post text, Value: ', `61 edit Post text, Value: ${row().draft}`);
  const sent = `${filled}
  70 container Tester @tester Now ${row().draft}
    71 link Now, Value: x.com/tester/status/999
    72 文本 ${row().draft}`;
  const f = fixture([uia, filled, sent]);
  assert.equal((await f.batch.step()).reply_url, 'https://x.com/tester/status/999');
});
test('native navigation that leaves the old URL cannot paste a reply', async () => {
  const f = fixture([page({ parent: '456' }), page({ parent: '456' })]);
  f.app.setValue = async (id, value) => f.actions.push(['setValue', id, value]);
  assert.equal((await f.batch.step()).status, 'blocked');
  assert.equal(f.actions.some(a => a[0] === 'paste'), false);
});
test('known or restored sent posts cannot be resent', async () => {
  for (const overrides of [{ handled: ['123'] }, { queue: [{ ...row(), status: 'sent' }] }]) {
    const f = fixture([], overrides);
    assert.equal((await f.batch.step()).status, 'complete');
    assert.equal(f.actions.length, 0);
  }
});
test('expired posts are skipped without touching browser', async () => {
  const f = fixture([]); f.advance(1800000);
  assert.equal((await f.batch.step()).status, 'expired');
  assert.equal(f.actions.length, 0);
});
test('wrong account or parent prevents pasting a draft', async () => {
  for (const state of [page({ account: 'other' }), page({ parent: '456' }), page({ parent: '1234' })]) {
    const f = fixture([state]);
    assert.equal((await f.batch.step()).status, 'blocked');
    assert.equal(f.actions.some(a => a[0] === 'paste' && a[1] === row().draft), false);
  }
});
test('mismatching filled text never clicks submit', async () => {
  const f = fixture([page(), page({ filled: true }).replace(row().draft, 'Changed draft')]);
  assert.equal((await f.batch.step()).status, 'blocked');
  assert.equal(f.actions.some(a => a[0] === 'click' && a[1] === 62), false);
});
test('ambiguous submission is verified later without a second submit', async () => {
  const f = fixture([page(), page({ filled: true }), page(), page({ sent: true })]);
  assert.equal((await f.batch.step()).status, 'needs_verification');
  assert.equal((await f.batch.step()).status, 'sent');
  assert.equal(f.actions.filter(a => a[0] === 'click' && a[1] === 62).length, 1);
});
test('reply link belonging to another account is not accepted', async () => {
  const f = fixture([page(), page({ filled: true }), page({ sent: true, urlAccount: 'other' })]);
  assert.equal((await f.batch.step()).status, 'needs_verification');
  assert.deepEqual(f.batch.snapshot().handled, []);
});
test('second post waits without UI reads or actions', async () => {
  const states = [page(), page({ filled: true }), page({ sent: true })];
  const f = fixture(states, { queue: [row(), row('456')] });
  await f.batch.step();
  const actions = f.actions.length;
  assert.deepEqual(await f.batch.step(), { status: 'waiting', wait_seconds: 61 });
  assert.equal(f.actions.length, actions);
  f.advance(60000);
  assert.equal((await f.batch.step()).wait_seconds, 1);
});
test('restored ambiguous state only verifies, never navigates or submits', async () => {
  const f = fixture([page({ sent: true })], { queue: [{ ...row(), status: 'submitting' }] });
  assert.equal((await f.batch.step()).status, 'sent');
  assert.equal(f.actions.length, 0);
});
test('restored blocked rows remain stopped', async () => {
  const f = fixture([], { queue: [{ ...row(), status: 'blocked' }] });
  assert.equal((await f.batch.step()).status, 'blocked');
  assert.equal(f.actions.length, 0);
});
test('submit exceptions preserve ambiguity and cannot cause a second click', async () => {
  const f = fixture([page(), page({ filled: true }), page({ sent: true })]);
  f.app.click = async id => { f.actions.push(['click', id]); if (id === 62) throw new Error('Connection lost'); };
  assert.equal((await f.batch.step()).status, 'needs_verification');
  assert.equal((await f.batch.step()).status, 'sent');
  assert.equal(f.actions.filter(a => a[0] === 'click' && a[1] === 62).length, 1);
});
test('invalid timing, duplicate parents and missing eligibility are rejected', () => {
  assert.throws(() => fixture([], { minGapSeconds: 0 }));
  assert.throws(() => fixture([], { queue: [row(), row()] }));
  assert.throws(() => fixture([], { queue: [{ ...row(), eligible: false }] }));
});
test('queues longer than five are accepted without a business cap', () => {
  const f = fixture([], { queue: Array.from({ length: 20 }, (_, i) => row(String(i))) });
  assert.equal(f.batch.snapshot().items.length, 20);
});
test('reply-count qualification works without a view count', async () => {
  const f = fixture([page(),page({filled:true}),page({sent:true})],
    {queue:[{...row(),views:null,replies:5}]});
  assert.equal((await f.batch.step()).status,'sent');
  assert.throws(()=>fixture([],{queue:[{...row(),views:499,replies:4}]}));
});
test('english AI with replies over 30 is rejected', () => {
  assert.throws(()=>fixture([],{queue:[{...row(),views:2000,replies:31,topic:'ai',language:'en'}]}));
});
test('carry over due time across batches and stop at the collection boundary', async () => {
  const f = fixture([], { notBefore: new Date(start + 120000).toISOString(),
    windowEndsAt: new Date(start + 1800000).toISOString() });
  assert.equal((await f.batch.step()).wait_seconds, 120);
  assert.equal(f.actions.length, 0);
  f.advance(1800000);
  assert.equal((await f.batch.step()).status, 'window_complete');
  assert.equal(f.actions.length, 0);
});

test('delta exports only changed rows and supports explicit replay cursors', async () => {
  const f = fixture([page(), page({ filled: true }), page({ sent: true })]);
  assert.deepEqual(f.batch.delta().items, []);
  await f.batch.step();
  const change = f.batch.delta(0);
  assert.equal(change.cursor, 2);
  assert.equal(change.items[0].status, 'sent');
  assert.equal('draft' in change.items[0], false);
  assert.deepEqual(f.batch.delta(0), change);
  assert.deepEqual(f.batch.delta(change.cursor).events, []);
  assert.throws(() => f.batch.delta(3));
});

test('a still-loading reply field preserves pending without pasting or submitting', async () => {
  const loading = page().split('\n').filter(line => !line.includes('Post text')).join('\n');
  const f = fixture([loading, loading]);
  assert.equal((await f.batch.step()).status, 'loading');
  assert.equal(f.batch.snapshot().items[0].status, 'pending');
  assert.equal(f.batch.snapshot().events.length, 0);
  assert.equal(f.actions.some(a => a[0] === 'paste' && a[1] === row().draft), false);
  assert.equal(f.actions.some(a => a[0] === 'click' && a[1] === 62), false);
});
