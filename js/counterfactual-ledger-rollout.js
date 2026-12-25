/**
 * #5911 WP-3: DOM-free view-model for the Instantaneous Ledger and Matched Rollout views.
 * Fails closed on v2 bundle contract deviations. ZVCF v2 rollouts are not additive, so
 * branches are reported in isolation and never summed.
 */
'use strict';

const CONDITION_LABEL = 'Model-conditioned · Matched-input u(t)';
const STACKING_PROHIBITED = 'Rollout delta stacking is prohibited by ZVCF v2 contract';

const SCHEMA_VERSION = 'affinedrift.counterfactual-bundle/v2';
const COORDINATE_FRAME = 'z_up_rh';
const SOURCE_KINDS = Object.freeze(['teaching', 'upstreamdrift']);
const CONTACT_CONVENTIONS = Object.freeze(['frozen_reaction', 'resolved_contact']);
const OPERATOR_SIGNATURES = Object.freeze({
  ztcf: 'ztcf/1', zvcf: 'zvcf/2', zvbl: 'zvbl/1', zvcp: 'zvcp/1',
});
// Machine token -> display label; the keys are the only units a ledger-only view may declare.
const ACCELERATION_UNIT_LABELS = Object.freeze({ 'rad/s^2': 'rad/s²' });
const ACCELERATION_UNITS = Object.freeze(Object.keys(ACCELERATION_UNIT_LABELS));
const ROW_VECTOR_FIELDS = Object.freeze(['ztcf', 'zvcf', 'zvbl', 'zvcp', 'a_total']);
const ROW_SCALAR_FIELDS = Object.freeze(['power_residual_W', 'energy_closure_residual_J']);
const ROLLOUT_BRANCHES = Object.freeze(['full', 'ztcf', 'zvcf', 'zvbl']);
const CURSOR_CONTEXT_FIELDS = Object.freeze([
  'contact_convention', 'switch_time_s', 'initial_preload_J', 'source_kind',
]);

// Closure tolerances from the WP-1/WP-2 ledger parity contract (#6089, #6129).
const ACCEL_CLOSURE_TOL = 1e-12;
const MIN_ACCEL_SCALE = 1; // rad/s^2; below it ACCEL_CLOSURE_TOL is an absolute limit
const POWER_CLOSURE_TOL_W = 1e-11;
const ENERGY_CLOSURE_TOL_J = 1e-9;
// Absorbs float64 round-off when a sample time is meant to equal the switch time.
const TIME_MATCH_TOL_S = 1e-12;

const THEMES = Object.freeze(['light', 'dark']);
const LAYOUT_PX = Object.freeze({
  phoneMaxWidth: 480, gutter: 16, maxChartWidth: 720, chartHeight: { phone: 220, desktop: 320 },
});
const THEME_TOKENS = Object.freeze({
  bg: 'var(--bs-body-bg)', fg: 'var(--bs-body-color)', border: 'var(--bs-border-color)',
});

const validatedBundles = new WeakSet();

function requirePlainObject(value, name) {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) {
    throw new TypeError(`${name} must be a plain object`);
  }
  return value;
}

function requireFiniteNumber(value, name) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new TypeError(`${name} must be a finite number`);
  }
  return value;
}

function requireFiniteVector(values, name, expectedLength) {
  if (!Array.isArray(values)) throw new TypeError(`${name} must be an array`);
  if (expectedLength !== undefined && values.length !== expectedLength) {
    throw new RangeError(`${name} must have length ${expectedLength}`);
  }
  return Object.freeze(values.map((value, idx) => requireFiniteNumber(value, `${name}[${idx}]`)));
}

function requireOneOf(value, allowed, name) {
  if (!allowed.includes(value)) throw new RangeError(`${name} must be one of: ${allowed}`);
  return value;
}

function maxAbsDiff(left, right) {
  return left.reduce((worst, value, idx) => Math.max(worst, Math.abs(value - right[idx])), 0);
}

function vectorSum(left, right) {
  return left.map((value, idx) => value + right[idx]);
}

function requireOperatorSignatures(signatures) {
  requirePlainObject(signatures, 'operator_signatures');
  for (const [operator, expected] of Object.entries(OPERATOR_SIGNATURES)) {
    if (signatures[operator] !== expected) {
      throw new RangeError(`operator_signatures.${operator} must be "${expected}"`);
    }
  }
  return OPERATOR_SIGNATURES;
}

function requireGuardrailsOff(bundle) {
  for (const flag of ['additive_stacking_allowed', 'claims_muscle_intent']) {
    if (bundle[flag] !== false) throw new RangeError(`${flag} must be false (model-conditioned)`);
  }
}

function requireTimeGrid(values) {
  const times = requireFiniteVector(values, 'time_s');
  if (times.length < 2) throw new RangeError('time_s must have at least 2 samples');
  times.slice(1).forEach((value, idx) => {
    if (value <= times[idx]) throw new RangeError('time_s must be strictly increasing');
  });
  return times;
}

function requireInRange(value, name, low, high = Number.POSITIVE_INFINITY) {
  if (requireFiniteNumber(value, name) < low || value > high) {
    throw new RangeError(`${name} must lie in [${low}, ${high}]`);
  }
  return value;
}

function validateLedgerRow(rawRow, idx, expectedTime) {
  const name = `ledger_rows[${idx}]`;
  requirePlainObject(rawRow, name);
  if (rawRow.frame_idx !== idx) throw new RangeError(`${name}.frame_idx must equal ${idx}`);
  const rowTime = requireFiniteNumber(rawRow.time_s, `${name}.time_s`);
  if (Math.abs(rowTime - expectedTime) > TIME_MATCH_TOL_S) {
    throw new RangeError(`${name}.time_s must match time_s[${idx}]`);
  }
  const dim = Array.isArray(rawRow.ztcf) ? rawRow.ztcf.length : undefined;
  const row = { frame_idx: idx, time_s: rowTime };
  for (const field of ROW_VECTOR_FIELDS) {
    row[field] = requireFiniteVector(rawRow[field], `${name}.${field}`, dim);
  }
  if (row.ztcf.length === 0) throw new RangeError(`${name}.ztcf must be non-empty`);
  for (const field of ROW_SCALAR_FIELDS) {
    row[field] = requireFiniteNumber(rawRow[field], `${name}.${field}`);
  }
  return Object.freeze(row);
}

function validateLedgerRows(rawRows, times) {
  if (!Array.isArray(rawRows) || rawRows.length !== times.length) {
    throw new RangeError(`ledger_rows must be an array of length ${times.length}`);
  }
  return Object.freeze(rawRows.map((row, idx) => validateLedgerRow(row, idx, times[idx])));
}

function validateRollouts(rawRollouts, sampleCount) {
  requirePlainObject(rawRollouts, 'rollouts');
  return Object.freeze(Object.fromEntries(ROLLOUT_BRANCHES.map((branch) => [
    branch, requireFiniteVector(rawRollouts[branch], `rollouts.${branch}`, sampleCount)])));
}

/** Checks shared by the full bundle and the ledger-only view: header, time grid, ledger rows. */
function validateLedgerFields(raw) {
  requireGuardrailsOff(raw);
  const times = requireTimeGrid(raw.time_s);
  return {
    schema_version: requireOneOf(raw.schema_version, [SCHEMA_VERSION], 'schema_version'),
    coordinate_frame: requireOneOf(raw.coordinate_frame, [COORDINATE_FRAME], 'coordinate_frame'),
    source_kind: requireOneOf(raw.source_kind, SOURCE_KINDS, 'source_kind'),
    contact_convention: requireOneOf(
      raw.contact_convention, CONTACT_CONVENTIONS, 'contact_convention'),
    operator_signatures: requireOperatorSignatures(raw.operator_signatures),
    switch_time_s: requireInRange(raw.switch_time_s, 'switch_time_s', times[0], times.at(-1)),
    initial_preload_J: requireInRange(raw.initial_preload_J, 'initial_preload_J', 0),
    additive_stacking_allowed: false,
    claims_muscle_intent: false,
    time_s: times,
    ledger_rows: validateLedgerRows(raw.ledger_rows, times),
  };
}

function registerValidated(fields) {
  const bundle = Object.freeze(fields);
  validatedBundles.add(bundle);
  return bundle;
}

/** Validate a raw v2 bundle (REQ-VM-01..03); returns a deeply frozen copy, input untouched. */
function validateBundleV2(rawBundle) {
  const raw = requirePlainObject(rawBundle, 'bundle');
  const view = validateLedgerFields(raw);
  return registerValidated(
    { ...view, rollouts: validateRollouts(raw.rollouts, view.time_s.length) });
}

/**
 * Validate a ledger-only view, usable with computeLedgerFrame only. It must declare its
 * `acceleration_unit` (the full bundle schema has no such field) and must not hold `rollouts`.
 */
function validateLedgerViewV2(rawView) {
  const raw = requirePlainObject(rawView, 'bundle');
  if ('rollouts' in raw) throw new RangeError('a ledger-only view must not contain rollouts');
  return registerValidated({
    ...validateLedgerFields(raw),
    acceleration_unit: requireOneOf(
      raw.acceleration_unit, ACCELERATION_UNITS, 'acceleration_unit'),
  });
}

function requireValidatedBundle(bundle) {
  if (!validatedBundles.has(bundle)) throw new TypeError('bundle must come from a v2 validator');
  return bundle;
}

function requireFrameIdx(bundle, frameIdx) {
  const count = bundle.time_s.length;
  if (!Number.isInteger(frameIdx) || frameIdx < 0 || frameIdx >= count) {
    throw new RangeError(`frameIdx must be an integer in [0, ${count - 1}]`);
  }
  return frameIdx;
}

function isPostSwitch(bundle, frameIdx) {
  return bundle.time_s[frameIdx] >= bundle.switch_time_s - TIME_MATCH_TOL_S;
}

/**
 * Limit [rad/s^2] on |total - (left + zvcf)| for one row: the tolerance times the row's largest
 * operand, because round-off scales with it. Same rule as `acceleration_closure` in
 * src/affine_control/rollout_ledger_conservation.py (#6361).
 */
function accelClosureBound(total, left, zvcf) {
  const magnitudes = [...total, ...left, ...zvcf].map(Math.abs);
  return ACCEL_CLOSURE_TOL * Math.max(MIN_ACCEL_SCALE, ...magnitudes);
}

function requireClosure(row, residuals) {
  const checks = [
    ['acceleration', residuals.accelResidual,
      accelClosureBound(row.a_total, row.ztcf, row.zvcf)],
    ['zvcp', residuals.zvcpResidual, accelClosureBound(row.zvcp, row.zvbl, row.zvcf)],
    ['power', Math.abs(residuals.powerResidualW), POWER_CLOSURE_TOL_W],
    ['energy', Math.abs(residuals.energyClosureResidualJ), ENERGY_CLOSURE_TOL_J],
  ];
  for (const [label, value, tolerance] of checks) {
    if (value > tolerance) throw new RangeError(`Ledger closure invariant violated (${label})`);
  }
}

/** Frozen Instantaneous Ledger summary for frame `frameIdx`; throws on closure violation. */
function computeLedgerFrame(validatedBundle, frameIdx) {
  const bundle = requireValidatedBundle(validatedBundle);
  const idx = requireFrameIdx(bundle, frameIdx);
  const row = bundle.ledger_rows[idx];
  const residuals = {
    accelResidual: maxAbsDiff(row.a_total, vectorSum(row.ztcf, row.zvcf)),
    zvcpResidual: maxAbsDiff(row.zvcp, vectorSum(row.zvbl, row.zvcf)),
    powerResidualW: row.power_residual_W,
    energyClosureResidualJ: row.energy_closure_residual_J,
  };
  requireClosure(row, residuals);
  return Object.freeze({
    frameIdx: idx,
    time_s: row.time_s,
    is_post_switch: isPostSwitch(bundle, idx),
    ...Object.fromEntries(['ztcf', 'zvcf', 'zvbl', 'zvcp'].map((field) => [field, row[field]])),
    aTotal: row.a_total,
    ...residuals,
    conditionLabel: CONDITION_LABEL,
  });
}

/** Frozen Matched Rollout cursor: isolated branch values at `time_s[frameIdx]`, never summed. */
function computeRolloutCursor(validatedBundle, frameIdx, options = {}) {
  if (options !== null && typeof options === 'object' && options.stackRollouts === true) {
    throw new Error(STACKING_PROHIBITED);
  }
  const bundle = requireValidatedBundle(validatedBundle);
  if (!('rollouts' in bundle)) throw new TypeError('ledger-only view has no matched rollouts');
  const idx = requireFrameIdx(bundle, frameIdx);
  return Object.freeze({
    frameIdx: idx,
    time_s: bundle.time_s[idx],
    is_post_switch: isPostSwitch(bundle, idx),
    ...Object.fromEntries(CURSOR_CONTEXT_FIELDS.map((field) => [field, bundle[field]])),
    conditionLabel: CONDITION_LABEL,
    branches: Object.freeze(
      Object.fromEntries(ROLLOUT_BRANCHES.map((name) => [name, bundle.rollouts[name][idx]]))),
  });
}

/** Frozen layout metadata; phones (<= 480 px) stack into one column with compact labels. */
function getResponsiveLayoutSpec(viewportWidth, theme = 'light') {
  requireInRange(viewportWidth, 'viewportWidth', Number.MIN_VALUE);
  requireOneOf(theme, THEMES, 'theme');
  const isPhone = viewportWidth <= LAYOUT_PX.phoneMaxWidth;
  const columns = isPhone ? 1 : 2;
  const usableWidth = Math.max(viewportWidth - 2 * LAYOUT_PX.gutter, 0);
  const perColumn = Math.floor((usableWidth - (columns - 1) * LAYOUT_PX.gutter) / columns);
  return Object.freeze({
    breakpoint: isPhone ? 'phone' : 'desktop', theme, columns, compactLabels: isPhone,
    maxChartWidthPx: Math.min(Math.max(perColumn, 0), LAYOUT_PX.maxChartWidth),
    chartHeightPx: LAYOUT_PX.chartHeight[isPhone ? 'phone' : 'desktop'],
    tokens: THEME_TOKENS,
  });
}

/** Validate once; presenters talk only to this controller. State snapshots are frozen. */
function createLedgerRolloutController(rawBundle, { viewportWidth = 1280, theme = 'light' } = {}) {
  const bundle = validateBundleV2(rawBundle);
  const buildState = (frameIdx, layout) => Object.freeze({
    frameIdx,
    ledger: computeLedgerFrame(bundle, frameIdx),
    rollout: computeRolloutCursor(bundle, frameIdx),
    layout,
  });
  let state = buildState(0, getResponsiveLayoutSpec(viewportWidth, theme));
  return Object.freeze({
    getState: () => state,
    setFrameIndex(frameIdx) {
      state = buildState(requireFrameIdx(bundle, frameIdx), state.layout);
      return state;
    },
    setViewport(width, nextTheme) {
      state = buildState(state.frameIdx, getResponsiveLayoutSpec(width, nextTheme));
      return state;
    },
  });
}

const CounterfactualLedgerRollout = {
  CONDITION_LABEL, validateBundleV2, validateLedgerViewV2, computeLedgerFrame,
  computeRolloutCursor, getResponsiveLayoutSpec, createLedgerRolloutController,
  ACCELERATION_UNIT_LABELS,
};
if (typeof module !== 'undefined') module.exports = CounterfactualLedgerRollout;
