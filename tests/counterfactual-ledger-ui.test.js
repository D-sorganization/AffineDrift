/** #5911 WP-3: contract tests for the Instantaneous Ledger DOM presenter. */
const fs = require('fs');
const path = require('path');
const VM = require('../js/counterfactual-ledger-rollout.js');
const { mountInstantaneousLedger } = require('../js/counterfactual-ledger-ui.js');

// [time_s, ztcf, zvcf, zvbl, zvcp, a_total, power_residual_W, energy_closure_residual_J]
const ROWS = [
  [0.0, [1.5, -0.5], [2.0, 0.75], [-0.25, 0.1], [1.75, 0.85], [3.5, 0.25], 0.0, 0.0],
  [0.05, [1.0, -0.2], [1.25, 0.45], [-0.25, 0.1], [1.0, 0.55], [2.25, 0.25], 1e-13, -2e-11],
  [0.1, [0.5, 0.1], [0.75, -0.35], [-0.25, 0.1], [0.5, -0.25], [1.25, -0.25], -5e-13, 3e-11],
];

function makeLedgerView(overrides = {}) {
  return {
    schema_version: 'affinedrift.counterfactual-bundle/v2',
    coordinate_frame: 'z_up_rh',
    acceleration_unit: 'rad/s^2',
    source_kind: 'teaching',
    contact_convention: 'frozen_reaction',
    switch_time_s: 0.05,
    initial_preload_J: 1.25,
    additive_stacking_allowed: false,
    claims_muscle_intent: false,
    operator_signatures: { ztcf: 'ztcf/1', zvcf: 'zvcf/2', zvbl: 'zvbl/1', zvcp: 'zvcp/1' },
    time_s: [0.0, 0.05, 0.1],
    ledger_rows: ROWS.map(([time_s, ztcf, zvcf, zvbl, zvcp, a_total, power, energy], idx) => ({
      frame_idx: idx, time_s, ztcf, zvcf, zvbl, zvcp, a_total,
      power_residual_W: power, energy_closure_residual_J: energy,
    })),
    ...overrides,
  };
}

function forgedView(rowIdx, field, value) {
  const view = makeLedgerView();
  view.ledger_rows[rowIdx][field] = value;
  return view;
}

const expectedFrame = (idx, raw = makeLedgerView()) =>
  VM.computeLedgerFrame(VM.validateLedgerViewV2(raw), idx);

let container;
const slider = () => container.querySelector('input[type="range"]');
const readout = () => container.querySelector('[aria-live="polite"]').textContent;
const cells = (row) => [...row.querySelectorAll('td')].map((cell) => cell.textContent);
const tableRows = (idx) => Object.fromEntries(
  [...container.querySelectorAll('table')[idx].querySelectorAll('tbody tr')]
    .map((row) => [row.querySelector('th').textContent, cells(row)]));
const context = () => Object.fromEntries(
  [...container.querySelectorAll('dt')].map((dt) => [dt.textContent, dt.nextSibling.textContent]));

function scrubTo(idx) {
  slider().value = String(idx);
  slider().dispatchEvent(new Event('input', { bubbles: true }));
}

/** The alert is the only node left: no table, readout, control or stray text beside it. */
function expectFailClosed(controller, message) {
  expect(container.childNodes).toHaveLength(1);
  const alert = container.firstChild;
  expect(alert.getAttribute('role')).toBe('alert');
  expect(alert.children).toHaveLength(0);
  expect(alert.textContent).toBe(`Instantaneous Ledger Unavailable: ${message}`);
  expect(controller.getState()).toEqual({ state: 'error', frameIdx: null, message });
}

function messageOf(action) {
  try {
    action();
  } catch (error) {
    return error.message;
  }
  throw new Error('expected the view-model to refuse this input');
}

beforeEach(() => {
  document.body.innerHTML = '<div id="ledger"></div>';
  container = document.getElementById('ledger');
});

function expectFrameShown(idx, raw) {
  const frame = expectedFrame(idx, raw);
  expect(tableRows(0)).toEqual({
    ZTCF: frame.ztcf.map(String), ZVCF: frame.zvcf.map(String),
    ZVBL: frame.zvbl.map(String), ZVCP: frame.zvcp.map(String),
    'Total Acceleration': frame.aTotal.map(String),
  });
  expect(tableRows(1)).toEqual({
    'Acceleration Closure': [String(frame.accelResidual), 'rad/s²'],
    'ZVCP Closure': [String(frame.zvcpResidual), 'rad/s²'],
    'Power Closure': [String(frame.powerResidualW), 'W'],
    'Energy Closure': [String(frame.energyClosureResidualJ), 'J'],
  });
  expect(readout()).toBe(
    `Frame ${idx} · t = ${frame.time_s} s · ${frame.is_post_switch ? 'Post-Switch' : 'Pre-Switch'}`);
}

describe('valid ledger view', () => {
  test('shows the model context and the first frame verbatim', () => {
    const controller = mountInstantaneousLedger(container, makeLedgerView());
    expect(context()).toEqual({
      'Contact Convention': 'frozen_reaction', 'Switch Time': '0.05 s',
      'Initial Preload': '1.25 J', 'Source Kind': 'teaching', 'Coordinate Frame': 'z_up_rh',
    });
    expect(container.textContent).toContain(VM.CONDITION_LABEL);
    expectFrameShown(0);
    expect(container.querySelector('[role="alert"]')).toBeNull();
    expect(controller.getState()).toEqual({ state: 'open', frameIdx: 0, message: '' });
    expect(Object.isFrozen(controller.getState())).toBe(true);
  });

  test('scrubbing crosses the switch in place, keeping the control mounted', () => {
    const controller = mountInstantaneousLedger(container, makeLedgerView());
    const control = slider();
    expect(readout()).toContain('Pre-Switch');
    [1, 2, 0].forEach((idx) => {
      scrubTo(idx);
      expectFrameShown(idx);
      expect(controller.getState().frameIdx).toBe(idx);
    });
    controller.setFrameIndex(1);
    expect(readout()).toContain('Post-Switch');
    expect(slider()).toBe(control);
    expect(control.value).toBe('1');
  });

  test.each(['teaching', 'upstreamdrift'])('shows the declared acceleration unit for a %s view', (kind) => {
    mountInstantaneousLedger(container, makeLedgerView({ source_kind: kind }));
    expect(container.querySelector('caption').textContent).toBe('Ledger Terms (rad/s²)');
  });

  test('labels the control and scopes every table header', () => {
    mountInstantaneousLedger(container, makeLedgerView());
    expect(slider().labels[0].textContent).toBe('Frame Index');
    expect(slider()).toMatchObject({ min: '0', max: '2', step: '1', value: '0' });
    expect(container.querySelector('section').getAttribute('aria-label'))
      .toBe('Instantaneous Ledger');
    container.querySelectorAll('table').forEach((table) => {
      expect(table.caption.textContent).not.toBe('');
      table.querySelectorAll('thead th').forEach((th) => expect(th.scope).toBe('col'));
      table.querySelectorAll('tbody th').forEach((th) => expect(th.scope).toBe('row'));
    });
  });

  test('draws no rollout and replaces the previous view on remount', () => {
    mountInstantaneousLedger(container, makeLedgerView());
    mountInstantaneousLedger(container, makeLedgerView());
    expect(container.querySelectorAll('section')).toHaveLength(1);
    expect(container.querySelector('svg, canvas, path')).toBeNull();
    expect(container.textContent).not.toMatch(/rollout/i);
  });
});

describe('fails closed', () => {
  test.each([
    ['null document', null], ['empty document', {}],
    ['missing preload', makeLedgerView({ initial_preload_J: undefined })],
    ['missing convention', makeLedgerView({ contact_convention: undefined })],
    ['missing acceleration unit', makeLedgerView({ acceleration_unit: undefined })],
    ['unknown acceleration unit', makeLedgerView({ acceleration_unit: 'm/s^2' })],
    ['a full bundle', makeLedgerView({ rollouts: {} })],
    ['non-finite term', forgedView(1, 'zvcf', [Number.NaN, 0.45])],
  ])('on an invalid document: %s', (_name, raw) => {
    const message = messageOf(() => VM.validateLedgerViewV2(raw));
    const controller = mountInstantaneousLedger(container, raw);
    expectFailClosed(controller, message);
    controller.setFrameIndex(0);
    expectFailClosed(controller, message);
  });

  test.each([
    [0, 'a_total', [9.9, 0.25]], [1, 'zvcp', [5.0, 0.55]],
    [2, 'power_residual_W', 1e-6], [2, 'energy_closure_residual_J', 1e-3],
  ])('at mount when row %i forges %s', (rowIdx, field, value) => {
    const raw = forgedView(rowIdx, field, value);
    const controller = mountInstantaneousLedger(container, raw);
    expectFailClosed(controller, messageOf(() => expectedFrame(rowIdx, raw)));
  });

  test.each([-1, 3, 1.5, '1', undefined])('on frame index %p, until a valid one', (frameIdx) => {
    const controller = mountInstantaneousLedger(container, makeLedgerView());
    controller.setFrameIndex(frameIdx);
    expectFailClosed(controller, messageOf(() => expectedFrame(frameIdx)));
    controller.setFrameIndex(2);
    expectFrameShown(2);
    expect(slider().value).toBe('2');
  });

  test('on a tampered control whose value leaves the grid', () => {
    const controller = mountInstantaneousLedger(container, makeLedgerView());
    slider().max = '99';
    scrubTo(7);
    expectFailClosed(controller, messageOf(() => expectedFrame(7)));
  });

  test('names the missing unit and shows no ledger value', () => {
    const { acceleration_unit: _omitted, ...raw } = makeLedgerView();
    const controller = mountInstantaneousLedger(container, raw);
    expectFailClosed(controller, 'acceleration_unit must be one of: rad/s^2');
    expect(container.querySelectorAll('table, td, dd, input')).toHaveLength(0);
  });

  test('clears an earlier valid view', () => {
    mountInstantaneousLedger(container, makeLedgerView());
    const controller = mountInstantaneousLedger(container, makeLedgerView({ time_s: [0] }));
    expectFailClosed(controller, 'time_s must have at least 2 samples');
  });

  test.each([null, undefined, '#ledger', {}, document])('throws on container %p', (target) => {
    expect(() => mountInstantaneousLedger(target, makeLedgerView()))
      .toThrow(new TypeError('container must be a DOM Element'));
    expect(container.childNodes).toHaveLength(0);
  });
});

test('works as a plain script loaded after the view-model, without mounting itself', () => {
  const read = (name) => fs.readFileSync(path.join(__dirname, '../js', name), 'utf8');
  const source = read('counterfactual-ledger-ui.js');
  // One shared scope with no CommonJS `module`, as two classic scripts would see.
  new Function('module', `${read('counterfactual-ledger-rollout.js')}\n${source}`)(undefined);
  expect(container.childNodes).toHaveLength(0);
  window.CounterfactualLedgerUi.mountInstantaneousLedger(container, makeLedgerView());
  expectFrameShown(0);
  delete window.CounterfactualLedgerUi;
  expect(source).not.toMatch(/innerHTML|https?:\/\//);
});
