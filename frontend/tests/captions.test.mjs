import test from 'node:test';
import assert from 'node:assert/strict';
import { createCaption, readCaption } from '../src/features/rooms/captions.ts';

test('serialize Vietnamese captions without losing diacritics', () => {
  for (const source of ['speech', 'sign']) {
    const caption = createCaption(source, '  Xin   chào\n bạn! ');
    assert.deepEqual(caption, { source, text: 'Xin chào bạn!' });
    assert.deepEqual(readCaption(JSON.stringify(caption)), caption);
  }
});

test('ignore empty, incomplete and unknown caption messages', () => {
  for (const raw of [null, 1, '{}', '{', 'null', '{"source":"chat","text":"a"}',
    '{"source":"sign","text":5}', '{"source":"speech","text":"  "}']) {
    assert.equal(readCaption(raw), null);
  }
});

test('bound displayed and incoming caption sizes independently', () => {
  assert.equal(createCaption('sign', 'à'.repeat(241)).text, 'à'.repeat(240));
  assert.equal(readCaption(JSON.stringify({ source: 'sign', text: 'a'.repeat(1600) })), null);
});
