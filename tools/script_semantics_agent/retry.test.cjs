'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { isRetryableConnectionError, latestGoal } = require('./retry-policy.cjs');
const { createReconnect } = require('./reconnect.cjs');

test('transport and temporary service failures retry, authorization and business failures do not', () => {
  for (const text of ['Connection error.', 'fetch failed', 'ECONNRESET', 'request timed out', 'HTTP 503', '429 rate limit']) {
    assert.equal(isRetryableConnectionError(text), true, text);
  }
  for (const text of ['401 Unauthorized', '403 forbidden', 'insufficient quota', 'needs SET_ROLE ruling', 'schema mismatch']) {
    assert.equal(isRetryableConnectionError(text), false, text);
  }
});

test('latest persisted goal honors pause and clear, tolerating an incomplete final record', () => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'pi-retry-'));
  try {
    const file = path.join(directory, 'session.jsonl');
    const entry = goal => JSON.stringify({ type: 'custom', customType: 'goal', data: { goal } }) + '\n';
    fs.writeFileSync(file, entry({ status: 'active' }) + entry({ status: 'paused' }) + '{');
    assert.equal(latestGoal(file).status, 'paused');
    fs.writeFileSync(file, entry(null)); assert.equal(latestGoal(file), null);
  } finally { fs.rmSync(directory, { recursive: true, force: true }); }
});

function fixture() {
  const callbacks = new Map(); let serial = 0; const commands = [], delays = [];
  let goal = { status: 'active' };
  const status = { session: { sessionFile: 'test' } };
  const api = createReconnect({ status, save() {}, record() {},
    send: async command => commands.push(command), readGoal: () => goal,
    timers: { setTimeout(fn, delay) { delays.push(delay); callbacks.set(++serial, fn); return serial; },
      clearTimeout(id) { callbacks.delete(id); } } });
  const fail = () => {
    api.event({ type: 'message_end', message: { role: 'assistant', stopReason: 'error', errorMessage: 'Connection error.' } });
    api.event({ type: 'agent_settled' });
  };
  return { api, status, commands, delays, callbacks, fail,
    setGoal: value => { goal = value; },
    tick: async () => { const [id, fn] = callbacks.entries().next().value; callbacks.delete(id); await fn(); } };
}

test('connection recovery has capped backoff and no retry-count limit', async () => {
  const f = fixture();
  for (let i = 0; i < 40; i++) { f.fail(); assert.equal(f.callbacks.size, 1); await f.tick(); }
  assert.equal(f.commands.length, 40);
  assert.deepEqual(f.delays.slice(0, 6), [10000, 20000, 40000, 80000, 120000, 120000]);
  assert.ok(f.commands.every(x => x.message === '/goal resume'));
  assert.equal(f.status.retryLimit, null);
  f.api.close();
});

test('manual pause cancels pending reconnect and a business block cannot be resumed', async () => {
  const f = fixture(); f.fail();
  f.api.command({ type: 'prompt', message: '/goal pause' });
  assert.equal(f.callbacks.size, 0);
  f.fail(); assert.equal(f.callbacks.size, 0);
  const other = fixture(); other.fail(); other.setGoal({ status: 'blocked' }); await other.tick();
  assert.equal(other.commands.length, 0);
});

test('business errors do not retry and successful model activity resets backoff', async () => {
  const f = fixture();
  f.api.event({ type: 'message_end', message: { role: 'assistant', stopReason: 'error', errorMessage: 'schema mismatch' } });
  f.api.event({ type: 'agent_settled' }); assert.equal(f.callbacks.size, 0);
  f.fail(); await f.tick();
  f.api.event({ type: 'message_end', message: { role: 'assistant', stopReason: 'toolUse' } });
  f.fail(); assert.equal(f.delays.at(-1), 10000); f.api.close();
});
