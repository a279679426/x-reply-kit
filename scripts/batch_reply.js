/* Paste into an initialized cua_repl session. Uses only the documented App API.
 * No background timer, network client, credentials, or extra posting permission.
 */
function createReplyBatch(options) {
  const { app, account, queue, authorized = false, handled = [],
    minGapSeconds = 1, maxGapSeconds = 60, notBefore = null, windowEndsAt = null,
    now = () => Date.now(), random = Math.random,
    addressBarKey = (typeof process !== 'undefined' && process.platform === 'darwin')
      ? 'super+l' : 'ctrl+l' } = options;
  if (!/^\w{1,15}$/.test(account)) throw new Error('Invalid account');
  if (!Number.isInteger(minGapSeconds) || minGapSeconds < 1 ||
      !Number.isInteger(maxGapSeconds) || maxGapSeconds < minGapSeconds) {
    throw new Error('Gap must be at least 1 second');
  }
  if (!Array.isArray(queue)) throw new Error('Expected an array of drafts');
  const known = new Set(handled.map(String));
  const seen = new Set();
  const items = queue.map(row => {
    const match = /^https:\/\/x\.com\/(\w{1,15})\/status\/(\d+)$/.exec(row.url);
    const expiry = Date.parse(row.expires_at);
    if (!match || !Number.isFinite(expiry) || !row.draft?.trim() ||
        /[\r\n]/.test(row.draft) || row.draft.length > 500 ||
        row.eligible !== true ||
        !((Number.isInteger(row.views) && row.views >= 500) ||
          (Number.isInteger(row.replies) && row.replies >= 5)) ||
        (row.topic === 'ai' && row.language === 'en' &&
          Number.isInteger(row.replies) && row.replies > 30)) {
      throw new Error('Expected eligible ranked candidate: views >= 500 OR replies >= 5; English AI replies must be <= 30');
    }
    if (seen.has(match[2])) throw new Error('Duplicate parent');
    seen.add(match[2]);
    // An expiry must be the original post's three-hour deadline, not queue creation + 3h.
    if (expiry > now() + 10800000) throw new Error('Expiry exceeds three-hour window');
    if (row.status === 'sent') known.add(match[2]);
    return { ...row, author: match[1], post_id: match[2], expiry,
      status: known.has(match[2]) ? 'skipped' :
        ['submitting', 'blocked', 'expired', 'skipped'].includes(row.status) ? row.status : 'pending' };
  });
  let dueAt = notBefore === null ? 0 : Date.parse(notBefore);
  const windowEnd = windowEndsAt === null ? Infinity : Date.parse(windowEndsAt);
  if (!Number.isFinite(dueAt) || Number.isNaN(windowEnd)) throw new Error('Invalid scheduling timestamp');
  let busy = false;
  const events = [];
  const normalized = value => value.replace(/\s+/g, ' ').trim();
  const event = (item, status, extra = {}) => {
    item.status = status;
    const entry = { post_id: item.post_id, status, at: new Date(now()).toISOString(), ...extra };
    events.push(entry);
    return entry;
  };
  const fullState = () => app.getAXState({ emit: false, disableDiffing: true });
  function onParent(state, item) {
    // Require the address-bar value, rather than a link to the post somewhere in a feed.
    const address = state?.split('\n').find(line =>
      /文本栏|text field|edit|编辑/i.test(line) &&
      /地址和搜索栏|Address and search bar/i.test(line));
    return !!address && new RegExp(`Value: (?:https://)?x\\.com/${item.author}/status/${item.post_id}(?:[,\\s]|$)`).test(address);
  }
  function accountMatches(state) {
    return new RegExp(`link Profile[^\\n]*x\\.com/${account}(?:[,\\s]|$)`, 'i').test(state);
  }
  function element(state, pattern) {
    for (const line of (state || '').split('\n')) {
      if (pattern.test(line)) {
        const match = /^\s*(\d+)\s/.exec(line);
        if (match) return { id: Number(match[1]), line };
      }
    }
    return null;
  }
  function replyEvidence(state, item) {
    if (!onParent(state, item)) return null;
    const lines = state.split('\n');
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (!line.includes(`@${account}`) || !/container/.test(line) ||
          !normalized(line).includes(normalized(item.draft))) continue;
      const indent = line.search(/\S/);
      for (let j = i + 1; j < lines.length; j++) {
        if (lines[j].trim() && lines[j].search(/\S/) <= indent) break;
        const match = new RegExp(`Value: (?:https://)?(x\\.com/${account}/status/\\d+)(?=\\s|,|$)`).exec(lines[j]);
        if (match) return `https://${match[1]}`;
      }
    }
    return null;
  }
  async function verify(item, state) {
    const url = replyEvidence(state, item);
    if (!url) return { status: 'needs_verification', post_id: item.post_id,
      reason: 'No exact reply text and permanent link yet; do not click submit again.' };
    known.add(item.post_id);
    dueAt = Math.max(dueAt, now() + minGapSeconds * 1000);
    event(item, 'sent', { reply_url: url });
    item.reply_url = url;
    return { status: 'sent', post_id: item.post_id, reply_url: url };
  }
  async function step() {
    if (busy) return { status: 'busy' };
    busy = true;
    let item;
    try {
      item = items.find(row => row.status === 'submitting');
      if (item) return await verify(item, await fullState());
      if (now() >= windowEnd) return { status: 'window_complete' };
      if (items.some(row => row.status === 'blocked')) return { status: 'blocked', reason: 'Inspect the existing failure first' };
      item = items.find(row => row.status === 'pending');
      if (!item) return { status: 'complete', sent: items.filter(row => row.status === 'sent').length };
      if (!authorized) return { status: 'draft_only', post_id: item.post_id };
      if (now() < dueAt) return { status: 'waiting', wait_seconds: Math.ceil((dueAt - now()) / 1000) };
      if (now() >= item.expiry) return event(item, 'expired');
      let state;
      if (typeof app.setValue === 'function') {
        state = await fullState();
        if (!onParent(state, item)) {
          const address = element(state, /(?:文本栏|text field|edit|编辑).*?(?:地址和搜索栏|Address and search bar)/i);
          if (!address) return event(item, 'blocked', { reason: 'Address bar unavailable' });
          await app.click(address.id);
          await app.setValue(address.id, item.url);
          await app.pressKey('Return');
          state = await fullState();
        }
      } else {
        await app.pressKey(addressBarKey);
        await app.paste(item.url);
        await app.pressKey('Return');
        state = await fullState();
      }
      // One follow-up read for a loading navigation, never a retry of submission.
      if (!element(state, /文本输入区 .*Post text|text area .*Post text|edit .*Post text|document .*Post text/i)) state = await fullState();
      if (!onParent(state, item) || !accountMatches(state)) {
        return event(item, 'blocked', { reason: 'Target or signed-in account could not be verified' });
      }
      const input = element(state, /文本输入区 .*Post text|text area .*Post text|edit .*Post text|document .*Post text/i);
      if (!input) return { status: 'loading', post_id: item.post_id, reason: 'Reply field has not loaded; no draft or submit attempted' };
      if (!/Value:\s*$/.test(input.line)) {
        return event(item, 'blocked', { reason: 'Reply field already contains text' });
      }
      await app.click(input.id);
      if (typeof app.setValue === 'function') await fullState();
      await app.paste(item.draft);
      state = await fullState();
      const filled = element(state, /文本输入区 .*Post text|text area .*Post text|edit .*Post text|document .*Post text/i);
      const submit = element(state, /(?:按钮|button) Reply\s*$/);
      const target = new RegExp(`Replying to @${item.author}(?:\\s|$)`, 'i');
      if (!onParent(state, item) || !accountMatches(state) || !filled || !submit ||
          !target.test(state) || normalized(filled.line.split('Value:')[1] || '') !== normalized(item.draft) ||
          now() >= item.expiry || now() >= windowEnd) {
        return event(item, 'blocked', { reason: 'Final target, text, account or freshness check failed' });
      }
      event(item, 'submitting'); // Any exception from here is ambiguous; never auto-resend.
      dueAt = now() + (minGapSeconds + Math.floor(random() * (maxGapSeconds - minGapSeconds + 1))) * 1000;
      await app.click(submit.id);
      return await verify(item, await fullState());
    } catch (error) {
      if (item && item.status !== 'submitting') event(item, 'blocked', { reason: String(error) });
      return { status: item?.status === 'submitting' ? 'needs_verification' : 'blocked', reason: String(error) };
    } finally { busy = false; }
  }
  // Export each change once; no repeated drafts, evidence trees, or entire queue.
  // Persist the initial full snapshot first, then merge deltas by post_id. The cursor
  // is explicit so a failed write can request the same delta again without data loss.
  function delta(cursor = 0) {
    if (!Number.isInteger(cursor) || cursor < 0 || cursor > events.length) throw new Error('Invalid event cursor');
    const changes = events.slice(cursor);
    const changed = new Set(changes.map(entry => entry.post_id));
    return JSON.parse(JSON.stringify({ account, cursor: events.length,
      due_at: dueAt ? new Date(dueAt).toISOString() : null, events: changes,
      items: items.filter(item => changed.has(item.post_id)).map(item => ({
        post_id: item.post_id, status: item.status, reply_url: item.reply_url || null })),
      handled: [...known].filter(id => changed.has(id)) }));
  }
  return { step, delta, snapshot: () => JSON.parse(JSON.stringify({ account, due_at: dueAt ? new Date(dueAt).toISOString() : null,
    items, events, handled: [...known], timer_started: false })) };
}

if (typeof module !== 'undefined') module.exports = { createReplyBatch };
