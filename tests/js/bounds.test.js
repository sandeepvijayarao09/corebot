/**
 * @fileoverview Tests for where the bubble window goes when it resizes.
 */

import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {describe, it} from 'node:test';

const require = createRequire(import.meta.url);
const {fitBounds} = require('../../desktop/bounds.js');

const AREA = {
  x: 0,
  y: 25,
  width: 1440,
  height: 875
};
const SMALL = {
  width: 96,
  height: 96
};
const BIG = {
  width: 360,
  height: 560
};

describe('fitBounds', () => {
  it('grows around the centre, keeping the top', () => {
    const bounds = {x: 600, y: 100, ...SMALL};
    assert.deepEqual(fitBounds(bounds, BIG, AREA), {x: 468, y: 100, ...BIG});
  });

  it('shrinks back to where it started', () => {
    const bounds = {x: 468, y: 100, ...BIG};
    assert.deepEqual(
        fitBounds(bounds, SMALL, AREA), {x: 600, y: 100, ...SMALL});
  });

  it('stays inside the right edge', () => {
    const bounds = {x: 1320, y: 105, ...SMALL};
    assert.equal(fitBounds(bounds, BIG, AREA).x, 1440 - 360);
  });

  it('stays inside the left edge', () => {
    const bounds = {x: 0, y: 105, ...SMALL};
    assert.equal(fitBounds(bounds, BIG, AREA).x, 0);
  });

  it('stays above the bottom edge', () => {
    const bounds = {x: 600, y: 800, ...SMALL};
    assert.equal(fitBounds(bounds, BIG, AREA).y, 25 + 875 - 560);
  });

  it('stays below the menu bar', () => {
    const bounds = {x: 600, y: 0, ...SMALL};
    assert.equal(fitBounds(bounds, BIG, AREA).y, 25);
  });

  it('works on a second screen to the left', () => {
    const left = {x: -1920, y: 0, width: 1920, height: 1080};
    const bounds = {x: -1900, y: 50, ...SMALL};
    assert.deepEqual(fitBounds(bounds, BIG, left), {x: -1920, y: 50, ...BIG});
  });

  it('rounds to whole pixels', () => {
    const bounds = {x: 100.4, y: 100, width: 97, height: 97};
    assert.ok(Number.isInteger(fitBounds(bounds, BIG, AREA).x));
  });
});
