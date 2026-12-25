/** #5911 WP-3: contract tests for js/counterfactual-ledger-rollout.js. */
const fs = require('fs');
const path = require('path');
const {
  CONDITION_LABEL, validateBundleV2, validateLedgerViewV2, computeLedgerFrame,
  computeRolloutCursor, getResponsiveLayoutSpec, createLedgerRolloutController,
  ACCELERATION_UNIT_LABELS,
} = require('../js/counterfactual-ledger-rollout.js');

const LABEL = 'Model-conditioned · Matched-input u(t)';

// [time_s, ztcf, zvcf, zvbl, zvcp, a_total, power_residual_W, energy_closure_residual_J]
const ROWS = [
  [0.0, [1.5, -0.5], [2.0, 0.75], [-0.25, 0.1], [1.75, 0.85], [3.5, 0.25], 0.0, 0.0],
  [0.05, [1.0, -0.2], [1.25, 0.45], [-0.25, 0.1], [1.0, 0.55], [2.25, 0.25], 1e-13, -2e-11],
  [0.1, [0.5, 0.1], [0.75, -0.35], [-0.25, 0.1], [0.5, -0.25], [1.25, -0.25], -5e-13, 3e-11],
];

function makeValidBundle(overrides = {}) {
  return {
    schema_version: 'affinedrift.counterfactual-bundle/v2',
    coordinate_frame: 'z_up_rh',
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
    rollouts: {
      full: [0.0, 0.12, 0.28], ztcf: [0.0, 0.04, 0.09],
      zvcf: [0.0, 0.07, 0.16], zvbl: [0.0, -0.01, -0.02],
    },
    ...overrides,
  };
}

describe('AC-5911-VM-01 strict v2 ingestion', () => {
  test('accepts teaching and upstreamdrift bundles and freezes the result', () => {
    const teaching = validateBundleV2(makeValidBundle());
    expect(teaching.source_kind).toBe('teaching');
    expect(Object.isFrozen(teaching)).toBe(true);
    expect(Object.isFrozen(teaching.ledger_rows[0].ztcf)).toBe(true);

    const ud = validateBundleV2(makeValidBundle({
      source_kind: 'upstreamdrift', contact_convention: 'resolved_contact',
    }));
    expect(ud.source_kind).toBe('upstreamdrift');
    expect(ud.contact_convention).toBe('resolved_contact');
  });

  test('does not mutate or alias the caller input', () => {
    const raw = makeValidBundle();
    const snapshot = JSON.stringify(raw);
    const bundle = validateBundleV2(raw);
    expect(JSON.stringify(raw)).toBe(snapshot);
    expect(bundle.time_s).not.toBe(raw.time_s);
    expect(Object.isFrozen(raw)).toBe(false);
  });

  test.each([
    [{ operator_signatures: { ztcf: 'ztcf/1', zvcf: 'zvcf/1', zvbl: 'zvbl/1', zvcp: 'zvcp/1' } },
      /zvcf\/2/],
    [{ schema_version: 'affinedrift.counterfactual-bundle/v1' }, /schema_version/],
    [{ coordinate_frame: 'y_up' }, /coordinate_frame/], [{ source_kind: 'mocap' }, /source_kind/],
    ...[undefined, 'hybrid'].map((v) => [{ contact_convention: v }, /contact_convention/]),
    ...[undefined, 0.25, Infinity].map((v) => [{ switch_time_s: v }, /switch_time_s/]),
    ...[undefined, -0.01, NaN, true].map((v) => [{ initial_preload_J: v }, /initial_preload_J/]),
    [{ time_s: [0.0] }, /time_s/], [{ time_s: [0.0, 0.05, 0.05] }, /time_s/],
    [{ rollouts: { full: [0, 0.1, 0.2], ztcf: [0, 0, 0], zvcf: [0, 0, 0] } }, /rollouts\.zvbl/],
    [{ rollouts: { full: [0, 0.1], ztcf: [0, 0, 0], zvcf: [0, 0, 0], zvbl: [0, 0, 0] } },
      /rollouts\.full/],
  ])('fails closed on %j', (override, pattern) => {
    expect(() => validateBundleV2(makeValidBundle(override))).toThrow(pattern);
  });

  test('fails closed on non-finite ledger vectors and row/time mismatches', () => {
    const nanRow = makeValidBundle();
    nanRow.ledger_rows[1].zvcf = [Number.NaN, 0.45];
    expect(() => validateBundleV2(nanRow)).toThrow(/ledger_rows\[1\]\.zvcf/);

    const shifted = makeValidBundle();
    shifted.ledger_rows[2].time_s = 0.2;
    expect(() => validateBundleV2(shifted)).toThrow(/ledger_rows\[2\]\.time_s/);

    expect(() => validateBundleV2(null)).toThrow(/bundle/);
  });
});

describe('AC-5911-VM-02 epistemic guardrails and anti-stacking', () => {
  test('exposes the exact label and rejects stacking and muscle-intent claims', () => {
    expect(CONDITION_LABEL).toBe(LABEL);
    expect(() => validateBundleV2(makeValidBundle({ additive_stacking_allowed: true })))
      .toThrow(/additive_stacking_allowed/);
    expect(() => validateBundleV2(makeValidBundle({ claims_muscle_intent: true })))
      .toThrow(/claims_muscle_intent/);
    const bundle = validateBundleV2(makeValidBundle());
    expect(() => computeRolloutCursor(bundle, 1, { stackRollouts: true }))
      .toThrow('Rollout delta stacking is prohibited by ZVCF v2 contract');
  });
});

describe('AC-5911-VM-03 instantaneous ledger frame', () => {
  const bundle = validateBundleV2(makeValidBundle());

  test('reports closure residuals inside tolerance', () => {
    const f0 = computeLedgerFrame(bundle, 0);
    expect(f0.is_post_switch).toBe(false);
    expect(f0.accelResidual).toBeLessThanOrEqual(1e-12);
    expect(f0.zvcpResidual).toBeLessThanOrEqual(1e-12);
    expect(Math.abs(f0.energyClosureResidualJ)).toBeLessThanOrEqual(1e-9);
    expect(Math.abs(f0.powerResidualW)).toBeLessThanOrEqual(1e-11);
    expect(f0.conditionLabel).toBe(LABEL);
    expect(Object.isFrozen(f0)).toBe(true);
  });

  test('marks post-switch frames and returns isolated operator vectors', () => {
    expect(computeLedgerFrame(bundle, 1)).toMatchObject({
      time_s: 0.05, is_post_switch: true, ztcf: [1.0, -0.2], zvcf: [1.25, 0.45],
      zvbl: [-0.25, 0.1], zvcp: [1.0, 0.55], aTotal: [2.25, 0.25],
    });
  });

  test.each([
    ['a_total', [9.9, 0.25]],
    ['zvcp', [5.0, 0.85]],
    ['power_residual_W', 1e-6],
    ['energy_closure_residual_J', 1e-3],
  ])('throws on closure violation in %s', (field, value) => {
    const raw = makeValidBundle();
    raw.ledger_rows[0][field] = value;
    expect(() => computeLedgerFrame(validateBundleV2(raw), 0)).toThrow(/closure/);
  });

  test.each([-1, 3, 1.5, '1'])('rejects frameIdx %p', (frameIdx) => {
    expect(() => computeLedgerFrame(bundle, frameIdx)).toThrow(/frameIdx/);
  });
});

describe('#6361 acceleration closure bound: 1e-12 * max(1, largest operand of the row)', () => {
  // The leading entry [total, left, zvcf] sets the row scale; the second entry is the gap.
  // Every value and bound is exact in float64. ulp is the spacing of doubles at the bound.
  const KINDS = {
    'total-1024': [1024, 512, 512, 1024], 'left-1024': [512, 1024, -512, 1024],
    'zvcf-1024': [512, -512, 1024, 1024], floor: [0.5, 0.25, 0.25, 1],
  };
  const closureRow = (field, kind, gap) => {
    const [total, left, zvcf] = KINDS[kind];
    const row = { zvcf: [zvcf, 0], ztcf: [0, 0], zvbl: [0, 0], a_total: [zvcf, 0], zvcp: [zvcf, 0] };
    row[field === 'a_total' ? 'ztcf' : 'zvbl'] = [left, 0];
    return { ...row, [field]: [total, gap] };
  };
  const bundleWith = (rowsByIndex) => {
    const raw = makeValidBundle();
    Object.entries(rowsByIndex).forEach(([idx, row]) => Object.assign(raw.ledger_rows[idx], row));
    return validateBundleV2(raw);
  };
  const nextUp = (value) => value + 2 ** (Math.floor(Math.log2(value)) - 52);
  const CHECKS = [['a_total', /\(acceleration\)/], ['zvcp', /\(zvcp\)/]];

  test.each(CHECKS.flatMap(([field, error]) => Object.keys(KINDS).map((k) => [field, k, error])))(
    '%s, %s row: the bound passes and the next float is refused', (field, kind, error) => {
      const bound = 1e-12 * KINDS[kind][3];
      expect(nextUp(bound)).toBeGreaterThan(bound);
      const residual = field === 'a_total' ? 'accelResidual' : 'zvcpResidual';
      const at = bundleWith({ 0: closureRow(field, kind, bound) });
      expect(computeLedgerFrame(at, 0)[residual]).toBe(bound);
      const above = bundleWith({ 0: closureRow(field, kind, nextUp(bound)) });
      expect(() => computeLedgerFrame(above, 0)).toThrow(error);
    });

  test.each(CHECKS)('a large %s row does not loosen a small one', (field, error) => {
    const bundle = bundleWith({
      0: closureRow(field, 'total-1024', 1e-11), 2: closureRow(field, 'floor', 1e-11),
    });
    expect(computeLedgerFrame(bundle, 0).frameIdx).toBe(0);
    expect(() => computeLedgerFrame(bundle, 2)).toThrow(error);
  });

  // Documented limit: ztcf and zvcf nearly cancel in entry 1 (tau = 200 N m, row 138), so a
  // 1e-9 relative change there stays under the row's bound; on the largest entry it does not.
  test('a 1e-9 relative change is refused on the largest entry, not on a cancelling one', () => {
    const zvcf = [1033.4814985117014, -1070.692405294368];
    const seeded = (a_total) => bundleWith({ 0: {
      a_total, zvcf, ztcf: [-339.6783379885339, 1070.006461175031], zvbl: [0, 0], zvcp: zvcf,
    } });
    const [large, small] = [693.8031605231673, -0.6859441193365936];
    const frame = computeLedgerFrame(seeded([large, small * (1 + 1e-9)]), 0);
    expect(frame.accelResidual).toBeGreaterThan(6e-10);
    expect(() => computeLedgerFrame(seeded([large * (1 + 1e-9), small]), 0))
      .toThrow(/\(acceleration\)/);
  });
});

describe('AC-5911-VM-04 matched rollout cursor and controller', () => {
  test('cursor carries isolated branches and bundle context', () => {
    const cursor = computeRolloutCursor(validateBundleV2(makeValidBundle()), 2);
    expect(Object.keys(cursor.branches).sort()).toEqual(['full', 'ztcf', 'zvbl', 'zvcf']);
    expect(cursor).toMatchObject({
      contact_convention: 'frozen_reaction', switch_time_s: 0.05,
      initial_preload_J: 1.25, source_kind: 'teaching',
    });
    expect(Object.isFrozen(cursor.branches)).toBe(true);
  });

  test('controller scrubs frames without stacking', () => {
    const controller = createLedgerRolloutController(makeValidBundle());
    const initial = controller.getState();
    expect(initial.frameIdx).toBe(0);
    expect(initial.rollout).toMatchObject({
      is_post_switch: false, conditionLabel: LABEL, branches: { full: 0.0 },
    });
    expect(initial.ledger.frameIdx).toBe(0);

    const next = controller.setFrameIndex(2);
    expect(next.frameIdx).toBe(2);
    expect(next.rollout).toMatchObject({ time_s: 0.1, is_post_switch: true });
    expect(next.rollout.branches).toEqual({ full: 0.28, ztcf: 0.09, zvcf: 0.16, zvbl: -0.02 });
    expect(controller.getState()).toBe(next);

    expect(() => controller.setFrameIndex(3)).toThrow(/frameIdx/);
    expect(() => controller.setFrameIndex(1.5)).toThrow(/frameIdx/);
    expect(controller.getState()).toMatchObject({ frameIdx: 2, layout: { breakpoint: 'desktop' } });
    const phone = controller.setViewport(390, 'dark');
    expect(phone).toMatchObject({ frameIdx: 2, layout: { breakpoint: 'phone', theme: 'dark' } });
  });
});

describe('ledger-only view (rollouts absent)', () => {
  const makeLedgerView = (overrides = {}) => {
    const { rollouts: _omitted, ...view } = makeValidBundle(overrides);
    return { acceleration_unit: 'rad/s^2', ...view };
  };

  test('yields the same ledger frames as the full bundle and no rollout cursor', () => {
    const view = validateLedgerViewV2(makeLedgerView());
    expect(Object.isFrozen(view)).toBe(true);
    expect(view).not.toHaveProperty('rollouts');
    const bundle = validateBundleV2(makeValidBundle());
    ROWS.forEach((_, idx) => {
      expect(computeLedgerFrame(view, idx)).toEqual(computeLedgerFrame(bundle, idx));
    });
    expect(() => computeRolloutCursor(view, 0)).toThrow(/ledger-only/);
  });

  test.each([undefined, null, {}, makeValidBundle().rollouts])('refuses rollouts %j', (value) => {
    expect(() => validateLedgerViewV2({ ...makeLedgerView(), rollouts: value }))
      .toThrow(/rollouts/);
  });

  test('carries the declared acceleration unit, which has a frozen display label', () => {
    expect(validateLedgerViewV2(makeLedgerView()).acceleration_unit).toBe('rad/s^2');
    expect(ACCELERATION_UNIT_LABELS).toEqual({ 'rad/s^2': 'rad/s²' });
    expect(Object.isFrozen(ACCELERATION_UNIT_LABELS)).toBe(true);
  });

  test.each([
    undefined, null, 1, '', 'm/s^2', 'rad/s²', 'toString', ['rad/s^2'],
  ])('refuses acceleration_unit %j', (value) => {
    expect(() => validateLedgerViewV2(makeLedgerView({ acceleration_unit: value })))
      .toThrow(new RangeError('acceleration_unit must be one of: rad/s^2'));
  });

  test('refuses a view without the acceleration_unit key', () => {
    const { acceleration_unit: _omitted, ...view } = makeLedgerView();
    expect(() => validateLedgerViewV2(view)).toThrow(/acceleration_unit/);
  });

  test.each([{}, { acceleration_unit: 'rad/s^2' }, { acceleration_unit: 'm/s^2' }])(
    'a full bundle neither requires nor exposes the unit: %j', (extra) => {
      expect(validateBundleV2(makeValidBundle(extra))).toEqual(validateBundleV2(makeValidBundle()));
      expect(validateBundleV2(makeValidBundle(extra))).not.toHaveProperty('acceleration_unit');
    });

  test('keeps the shared checks and never passes for a full bundle', () => {
    expect(() => validateLedgerViewV2(null)).toThrow(/bundle/);
    const edits = { time_s: [0.0], claims_muscle_intent: true, ledger_rows: [] };
    Object.entries(edits).forEach(([field, value]) => {
      expect(() => validateLedgerViewV2(makeLedgerView({ [field]: value }))).toThrow(field);
    });
    expect(() => createLedgerRolloutController(makeLedgerView())).toThrow(/rollouts/);
  });
});

describe('AC-5911-VM-05 responsive light/dark layout metadata', () => {
  test('desktop light at 1280px', () => {
    expect(getResponsiveLayoutSpec(1280, 'light')).toMatchObject({
      breakpoint: 'desktop', theme: 'light', columns: 2, compactLabels: false,
      tokens: {
        bg: 'var(--bs-body-bg)', fg: 'var(--bs-body-color)', border: 'var(--bs-border-color)',
      },
    });
  });

  test('phone dark at 390px', () => {
    const spec = getResponsiveLayoutSpec(390, 'dark');
    expect(spec).toMatchObject({ breakpoint: 'phone', columns: 1, compactLabels: true });
    expect(spec.maxChartWidthPx).toBeLessThanOrEqual(390);
    expect(Object.isFrozen(spec)).toBe(true);
    expect(Object.isFrozen(spec.tokens)).toBe(true);
  });

  test.each([[0, 'light', /viewportWidth/], [Number.NaN, 'dark', /viewportWidth/],
    [1280, 'sepia', /theme/]])('rejects (%p, %p)', (width, theme, pattern) => {
    expect(() => getResponsiveLayoutSpec(width, theme)).toThrow(pattern);
  });
});

describe('AC-5911-VM-06 offline and hygiene isolation', () => {
  const source = fs.readFileSync(
    path.join(__dirname, '../js/counterfactual-ledger-rollout.js'), 'utf8');

  test('contains no network URLs, DOM globals or legacy zvcf/1 emission', () => {
    expect(source).not.toMatch(/https?:\/\//);
    expect(source).not.toMatch(/\b(document|window)\./);
    expect(source).not.toMatch(/zvcf\/1/);
  });
});
