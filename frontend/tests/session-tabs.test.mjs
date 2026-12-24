import test from 'node:test';
import assert from 'node:assert/strict';
import { setTimeout as delay } from 'node:timers/promises';
import { createSessionPresence, matchesOpenSession, openSessions } from '../src/services/sessionPresence.ts';

test('only a matching live tab can provide session continuity', { skip: !globalThis.navigator?.locks }, async () => {
  const first = createSessionPresence();
  const second = createSessionPresence();
  const token = 'sample-csrf-token';
  async function waitForCount(count) {
    for (let i = 0; i < 100; i++) {
      const names = await openSessions();
      if (names.length === count) return names;
      await delay(10);
    }
    assert.fail('Unexpected number of open session locks');
  }
  try {
    const empty = await waitForCount(0);
    first(token);
    const snapshot = await waitForCount(1);
    assert.ok(!snapshot[0].includes(token));
    assert.equal(await matchesOpenSession(empty, token), false);
    assert.equal(await matchesOpenSession(snapshot, token), true);
    assert.equal(await matchesOpenSession(snapshot, 'different-account'), false);
    second(token);
    await waitForCount(2);
    first(null);
    await waitForCount(1);
    assert.equal(await matchesOpenSession(snapshot, token), true);
    second(null);
    await waitForCount(0);
    assert.equal(await matchesOpenSession(snapshot, token), false);
  } finally {
    first(null);
    second(null);
  }
});
