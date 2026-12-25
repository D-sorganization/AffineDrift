/** View-model contracts for the self-hosted CF/CP explorer (#5917, WP-6). */
const EX = require('../js/cf-cp-explorer');

const PAYLOAD = {
  schema: 'affinedrift/cf-cp-explorer/v1',
  bundle_id: 'cf-cp-test',
  protocol_id: 'morad-release-regime',
  source: {repository: 'D-sorganization/UpstreamDrift', commit: 'a'.repeat(40)},
  results: [
    {name: 'cf_release_angle', value: 12.5, absolute_tolerance: 0, unit: 'deg'},
    {name: 'cp_release_angle', value: 11, absolute_tolerance: 0, unit: 'deg'},
  ],
  comparisons: [
    {
      metric: 'release_angle',
      cf: {name: 'cf_release_angle', value: 12.5, absolute_tolerance: 0},
      cp: {name: 'cp_release_angle', value: 11, absolute_tolerance: 0},
      unit: 'deg',
      difference: 1.5,
      relative_difference: 1.5 / 11,
    },
  ],
};

/** Both signs of 1, 2.5, 4.99, 5 and 9.99 times each power of ten from 1e-12 to 1e3. */
function signedSweep() {
  const values = [];
  for (let exponent = -12; exponent <= 3; exponent += 1) {
    for (const digits of [1, 2.5, 4.99, 5, 9.99]) {
      const magnitude = Number(`${digits}e${exponent}`);
      values.push(magnitude, -magnitude);
    }
  }
  return values;
}

/** The display row of a valid payload pairing `cf` with `cp`. */
function rowFor(cf, cp) {
  const side = (regime, value) => (
    {name: `${regime}_release_angle`, value, absolute_tolerance: 0});
  const difference = cf - cp;
  return EX.comparisonRows({
    ...PAYLOAD,
    results: [{...side('cf', cf), unit: 'rad'}, {...side('cp', cp), unit: 'rad'}],
    comparisons: [{
      metric: 'release_angle',
      cf: side('cf', cf),
      cp: side('cp', cp),
      unit: 'rad',
      difference,
      relative_difference: cp === 0 ? null : difference / Math.abs(cp),
    }],
  })[0];
}

describe('assertExplorerPayload', () => {
  test('accepts the declared schema', () => {
    expect(() => EX.assertExplorerPayload(PAYLOAD)).not.toThrow();
  });

  test.each([
    ['wrong schema', {...PAYLOAD, schema: 'affinedrift/other/v1'}],
    ['missing comparisons', {...PAYLOAD, comparisons: undefined}],
    ['non-array results', {...PAYLOAD, results: {}}],
    ['comparison without both regimes', {...PAYLOAD, comparisons: [{metric: 'x', cf: {}}]}],
  ])('rejects %s', (_label, payload) => {
    expect(() => EX.assertExplorerPayload(payload)).toThrow();
  });
});

describe('formatValue', () => {
  test.each([
    [12.5, 'deg', '12.50 deg'],
    [0.123456, 'rad', '0.12 rad'],
    [0, 'rad', '0.00 rad'],
    [-0, 'rad', '0.00 rad'],
    [0.004, 'rad', '0.0040 rad'],
    [-0.001, 'rad', '-0.0010 rad'],
    [0.005, 'rad', '0.01 rad'],
    [-0.005, 'rad', '-0.01 rad'],
    [0.0049, 'rad', '0.0049 rad'],
    [0.00499999, 'rad', '0.0050 rad'],
    [1e-9, 'm/s', '1.0e-9 m/s'],
    [-1e-9, 'm/s', '-1.0e-9 m/s'],
    [123456.789, 'rpm', '123456.79 rpm'],
  ])('%p %p -> %p', (value, unit, expected) => {
    expect(EX.formatValue(value, unit)).toBe(expected);
  });

  test('a label is a zero numeral only for an exact zero, and keeps the sign', () => {
    for (const value of signedSweep()) {
      const label = EX.formatValue(value, 'rad');
      expect([value, Math.sign(parseFloat(label))]).toEqual([value, Math.sign(value)]);
      const fixed = value.toFixed(2);
      if (Number(fixed) !== 0) expect(label).toBe(`${fixed} rad`);
    }
  });

  test.each([
    [NaN, 'rad', 'value must be finite'],
    [Infinity, 'rad', 'value must be finite'],
    ['0.004', 'rad', 'value must be finite'],
    [0.004, '', 'unit must be non-empty'],
  ])('refuses %p %p', (value, unit, message) => {
    expect(() => EX.formatValue(value, unit)).toThrow(message);
  });
});

describe('comparisonRows', () => {
  test('labels both regimes, the difference and the relative change', () => {
    expect(EX.comparisonRows(PAYLOAD)[0]).toEqual({
      metric: 'release_angle',
      cfLabel: 'CF 12.50 deg',
      cpLabel: 'CP 11.00 deg',
      differenceLabel: '+1.50 deg',
      relativeLabel: '+13.6%',
    });
  });

  test('marks an unavailable relative difference', () => {
    const [cf, cp] = PAYLOAD.results;
    const [row] = PAYLOAD.comparisons;
    const payload = {
      ...PAYLOAD,
      results: [cf, {...cp, value: 0}],
      comparisons: [
        {...row, cp: {...row.cp, value: 0}, difference: 12.5, relative_difference: null},
      ],
    };
    expect(EX.comparisonRows(payload)[0].relativeLabel).toBe('n/a');
  });

  test.each([
    [0.004, 0, '+0.0040 rad', 'n/a'],
    [-0.001, 0, '-0.0010 rad', 'n/a'],
    [0, 0, '0.00 rad', 'n/a'],
    [8.0009765625, 8, '+0.00098 rad', '+0.012%'],
    [7.9990234375, 8, '-0.00098 rad', '-0.012%'],
    [8, 8, '0.00 rad', '0.0%'],
  ])('cf %p vs cp %p shows difference %p and relative %p', (cf, cp, difference, relative) => {
    const row = rowFor(cf, cp);
    expect(row.differenceLabel).toBe(difference);
    expect(row.relativeLabel).toBe(relative);
  });

  test('the difference sign agrees with the number at every magnitude', () => {
    for (const value of signedSweep()) {
      const {differenceLabel} = rowFor(value, 0);
      expect([value, differenceLabel[0]]).toEqual([value, value > 0 ? '+' : '-']);
      expect(Math.sign(parseFloat(differenceLabel))).toBe(Math.sign(value));
    }
  });

  test.each([
    [1e307, 1, '+1e+309%'],
    [-1.25e307, 1, '-1.25e+309%'],
    [1e307, -1, '+1e+309%'],
    [1e308, 10, '+1e+309%'],
  ])('never renders Infinity%% when relative_difference * 100 overflows (%p vs %p)', (cf, cp, expected) => {
    const row = rowFor(cf, cp);
    expect(row.relativeLabel).toBe(expected);
    expect(row.relativeLabel).not.toMatch(/Infinity|NaN/i);
  });
});
