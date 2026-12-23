import assert from 'node:assert/strict';
import test from 'node:test';
import { clearCatalog, readCatalog } from '../src/services/publicCatalog.ts';

const url = '/api/v1/signs?limit=100&offset=0';
test('only reuse compatible unfiltered first pages across screens', async t => {
  const small = '/api/v1/signs?limit=20&offset=0';
  const signal = new AbortController().signal;
  let rows = Array.from({ length: 24 }, (_, i) => i);
  const network = t.mock.method(globalThis, 'fetch', async path =>
    Response.json(path === small ? rows.slice(0, 20) : rows));
  clearCatalog();
  await readCatalog(small, signal);
  assert.deepEqual(await readCatalog(url, signal), rows);
  assert.equal(network.mock.callCount(), 2);
  clearCatalog();
  await readCatalog(url, signal);
  assert.deepEqual(await readCatalog(small, signal), rows.slice(0, 20));
  assert.equal(network.mock.callCount(), 3);
  clearCatalog();
  rows = [1, 2];
  await readCatalog(small, signal);
  assert.deepEqual(await readCatalog(url, signal), rows);
  assert.equal(network.mock.callCount(), 4);
  await readCatalog(url + '&topic=test', signal);
  assert.equal(network.mock.callCount(), 5);
  clearCatalog();
});
test('published data is shared briefly and invalidated after edits', async t => {
  clearCatalog();
  let now = 0;
  t.mock.method(Date, 'now', () => now);
  const network = t.mock.method(globalThis, 'fetch', async () => Response.json([now]));
  const first = new AbortController();
  const second = new AbortController();
  const pending = readCatalog(url, first.signal);
  first.abort();
  const current = readCatalog(url, second.signal);
  await Promise.all([pending, current]);
  assert.equal(network.mock.calls[0].arguments[1].signal.aborted, false);
  assert.equal(network.mock.calls[0].arguments[1].credentials, 'omit');
  now = 100;
  assert.deepEqual(await readCatalog(url, second.signal), [0]);
  assert.equal(network.mock.callCount(), 1);
  clearCatalog();
  assert.deepEqual(await readCatalog(url, second.signal), [100]);
  now += 30_001;
  assert.deepEqual(await readCatalog(url, second.signal), [now]);
  assert.throws(() => readCatalog('/api/v1/auth/me', second.signal));
});

test('failed requests and responses from before invalidation cannot populate the cache', async t => {
  clearCatalog();
  const signal = new AbortController().signal;
  let count = 0;
  t.mock.method(globalThis, 'fetch', async () =>
    ++count === 1 ? new Response('', { status: 503 }) : Response.json(count));
  await assert.rejects(readCatalog(url, signal));
  const old = readCatalog(url, signal);
  clearCatalog();
  await old;
  assert.equal(await readCatalog(url, signal), 3);
});
