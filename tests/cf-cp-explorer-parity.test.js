/** Cross-language parity for the canonical CF/CP explorer payload (#5917, WP-6).
 *
 * tests/fixtures/cf-cp-explorer.parity.json is one payload document pinned to
 * both languages: tests/test_cf_cp_explorer_parity.py regenerates it through
 * src/tools/build_cf_cp_explorer_payload.py, and this suite renders the same
 * document through the browser view model. Neither side may drift silently.
 */
const EX = require('../js/cf-cp-explorer');
const FIXTURE = require('./fixtures/cf-cp-explorer.parity.json');
const CONTRACT = require('./fixtures/cf-cp-explorer.contract.json');

/** Set each dotted path of one contract case in a copy of the canonical payload. */
function editedPayload(edits) {
  const payload = JSON.parse(JSON.stringify(FIXTURE.payload));
  for (const [path, value] of Object.entries(edits)) {
    const parts = path.split('.');
    const key = parts.pop();
    parts.reduce((node, part) => node[part], payload)[key] = value;
  }
  return payload;
}

describe('CF/CP explorer payload parity fixture', () => {
  test('pins the projector document for the cf-cp explorer', () => {
    expect(FIXTURE.schema).toBe('affinedrift/cf-cp-explorer-parity/v1');
    expect(FIXTURE.widget).toBe('cf-cp-explorer');
    expect(FIXTURE.payload.schema).toBe(EX.EXPLORER_SCHEMA);
  });

  test('the python-built payload satisfies the explorer preconditions', () => {
    expect(() => EX.assertExplorerPayload(FIXTURE.payload)).not.toThrow();
    const names = FIXTURE.payload.results.map((row) => row.name);
    expect(names).toEqual([...names].sort());
  });

  test('comparisonRows renders the pinned display labels', () => {
    expect(EX.comparisonRows(FIXTURE.payload)).toEqual(FIXTURE.rows);
  });
});

describe('CF/CP explorer contract cases shared with Python', () => {
  test.each(Object.entries(CONTRACT.accepted))('accepts %s', (_id, edits) => {
    const payload = editedPayload(edits);
    expect(() => EX.assertExplorerPayload(payload)).not.toThrow();
  });

  test.each(Object.entries(CONTRACT.rejected))('rejects %s', (_id, edits) => {
    const payload = editedPayload(edits);
    expect(() => EX.assertExplorerPayload(payload)).toThrow();
  });
});
