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
  ])('%p %p -> %p', (value, unit, expected) => {
    expect(EX.formatValue(value, unit)).toBe(expected);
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
});
