/**
 * The drift-control sandbox controller on the real theory Part 1 markup (#6245).
 * jsdom has no 2D canvas and no User Timing, so the drawing and boot marks are
 * stubbed; the readouts the test asserts on are plain DOM text.
 */
const fs = require('fs');
const path = require('path');

function text(id) {
  return document.getElementById(id).textContent;
}

function setSlider(id, value) {
  const slider = document.getElementById(id);
  slider.value = String(value);
  slider.dispatchEvent(new Event('input'));
}

beforeEach(() => {
  jest.resetModules();
  const source = fs.readFileSync(
    path.join(__dirname, '../articles/theory-part1.qmd'), 'utf8');
  const start = source.indexOf('<div id="dcsb-app"');
  const end = source.indexOf('<script src="../js/drift-control-sandbox.js">', start);
  document.body.innerHTML = source.slice(start, end);
  const noop = () => {};
  HTMLCanvasElement.prototype.getContext = () => new Proxy({}, {get: () => noop});
  performance.mark = performance.mark || noop;
  require('../js/drift-control-sandbox.js');
  require('../js/drift-control-sandbox-ui.js');
  document.dispatchEvent(new Event('DOMContentLoaded'));
});

test('club length changes the dynamics instead of only the drawing', () => {
  const club = text('dcsb-now-drift-2');
  setSlider('dcsb-l2', 0.8);
  expect(text('dcsb-now-drift-2')).not.toBe(club);
  expect(document.getElementById('dcsb-status').dataset.valid).toBe('true');
});

test('the derived club COM and inertia follow the length and mass sliders', () => {
  setSlider('dcsb-l2', 0.8);
  expect(Number(text('dcsb-lc2-value'))).toBeCloseTo(0.84 * 0.8 / 1.1, 3);
  expect(Number(text('dcsb-ic2-value'))).toBeCloseTo(0.043 * (0.8 / 1.1) ** 2, 4);
  setSlider('dcsb-m2', 1.5);
  expect(Number(text('dcsb-ic2-value'))).toBeCloseTo(0.043 * (1.5 / 0.32) * (0.8 / 1.1) ** 2, 4);
});
