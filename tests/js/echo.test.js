/**
 * @fileoverview Tests for telling the user's voice from Corebot's echo.
 */

import assert from 'node:assert/strict';
import {describe, it} from 'node:test';

import {isEcho, withoutEcho, words} from '../../corebot/static/echo.js';

const SPOKEN = 'The Moon is about 239,000 miles away from Earth.';

describe('words', () => {
  it('lowercases and drops punctuation', () => {
    assert.deepEqual(
        words('Hi, Corebot! It\'s 9.'), ['hi', 'corebot', 'it\'s', '9']);
  });

  it('returns an empty list for no words', () => {
    assert.deepEqual(words(' ...! '), []);
  });
});

describe('withoutEcho', () => {
  it('strips Corebot\'s words from the start', () => {
    assert.equal(
        withoutEcho('the moon is what is Mars', SPOKEN), 'what is Mars');
  });

  it('keeps a transcript that starts fresh', () => {
    assert.equal(
        withoutEcho('tell me about Mars', SPOKEN), 'tell me about Mars');
  });

  it('returns nothing for pure echo', () => {
    assert.equal(withoutEcho('The moon is about', SPOKEN), '');
  });
});

describe('isEcho', () => {
  it('treats Corebot\'s own words as echo', () => {
    assert.equal(isEcho('the moon is about 239,000 miles', SPOKEN), true);
  });

  it('treats letters run together as echo', () => {
    assert.equal(isEcho('a way from Earth', SPOKEN), true);
  });

  it('treats one misheard word as echo', () => {
    assert.equal(isEcho('the moon is a bout', SPOKEN), true);
  });

  it('hears the user talking over it', () => {
    assert.equal(isEcho('what about Mars instead', SPOKEN), false);
  });

  it('hears new words after the echo', () => {
    assert.equal(isEcho('the moon is okay tell me about Mars', SPOKEN), false);
  });

  it('always hears a stop word', () => {
    for (const word of ['stop', 'wait', 'Corebot', 'no']) {
      assert.equal(isEcho(`the moon ${word}`, SPOKEN), false, word);
    }
  });

  it('ignores a stop word Corebot itself said', () => {
    assert.equal(isEcho('no wait', 'No, wait a second.'), true);
  });

  it('treats silence as echo', () => {
    assert.equal(isEcho('', SPOKEN), true);
  });
});
