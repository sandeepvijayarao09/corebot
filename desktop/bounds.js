/**
 * @fileoverview Where the bubble window goes when it grows or shrinks.
 *
 * Kept apart from main.js so it can be tested without Electron.
 */

'use strict';

/**
 * A rectangle on screen, in pixels.
 * @typedef {{x: number, y: number, width: number, height: number}}
 */
// eslint-disable-next-line no-unused-vars
let Rect;

/**
 * Keeps a value between a low and a high bound.
 * @param {number} value
 * @param {number} low
 * @param {number} high
 * @return {number}
 */
function clamp(value, low, high) {
  return Math.min(Math.max(value, low), high);
}

/**
 * Resizes a window around its horizontal centre and top edge, staying inside
 * the screen's work area.
 * @param {!Rect} bounds The window's current bounds.
 * @param {{width: number, height: number}} size The new size.
 * @param {!Rect} area The work area of the screen the window is on.
 * @return {!Rect} The new bounds, in whole pixels.
 */
function fitBounds(bounds, size, area) {
  const x = Math.round(bounds.x + bounds.width / 2 - size.width / 2);
  return {
    x: clamp(x, area.x, area.x + area.width - size.width),
    y: clamp(bounds.y, area.y, area.y + area.height - size.height),
    width: size.width,
    height: size.height,
  };
}

module.exports = {fitBounds};
