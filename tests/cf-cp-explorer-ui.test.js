/** DOM binding of the CF/CP explorer payload (#5917, WP-6): fails closed without a bundle. */
const UI = require('../js/cf-cp-explorer-ui');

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

function markup(payload) {
  const json = payload === undefined ? '' : JSON.stringify(payload);
  return `
    <div id="cfcp-app">
      <div id="cfcp-status" role="status" aria-live="polite"></div>
      <p id="cfcp-provenance"></p>
      <table><tbody id="cfcp-rows"></tbody></table>
      <script type="application/json" id="cfcp-payload">${json}</script>
    </div>`;
}

function status() {
  return document.getElementById('cfcp-status');
}

function rows() {
  return [...document.querySelectorAll('#cfcp-rows tr')];
}

beforeEach(() => {
  delete window.AffineDriftWidgets;
  document.body.innerHTML = markup();
});

test('stays closed when no approved bundle payload is embedded', () => {
  UI.mountExplorer(document);

  expect(status().dataset.state).toBe('closed');
  expect(status().textContent).toMatch(/no approved CF\/CP bundle/i);
  expect(rows()).toHaveLength(0);
  expect(document.getElementById('cfcp-provenance').textContent).toBe('');
});

test('stays closed for an empty payload element', () => {
  document.getElementById('cfcp-payload').textContent = '  ';

  UI.mountExplorer(document);

  expect(status().dataset.state).toBe('closed');
  expect(rows()).toHaveLength(0);
});

test('renders one row per paired comparison with the shared view-model labels', () => {
  document.getElementById('cfcp-payload').textContent = JSON.stringify(PAYLOAD);

  UI.mountExplorer(document);

  expect(status().dataset.state).toBe('open');
  expect(rows()).toHaveLength(1);
  const cells = [...rows()[0].querySelectorAll('td')].map(cell => cell.textContent);
  expect(cells).toEqual([
    'release_angle',
    'CF 12.50 deg',
    'CP 11.00 deg',
    '+1.50 deg',
    '+13.6%',
  ]);
  const provenance = document.getElementById('cfcp-provenance').textContent;
  expect(provenance).toContain('cf-cp-test');
  expect(provenance).toContain('morad-release-regime');
  expect(provenance).toContain('D-sorganization/UpstreamDrift');
  expect(provenance).toContain('a'.repeat(40));
});

test('reports an unpaired bundle honestly instead of inventing rows', () => {
  const unpaired = {...PAYLOAD, results: [PAYLOAD.results[0]], comparisons: []};
  document.getElementById('cfcp-payload').textContent = JSON.stringify(unpaired);

  UI.mountExplorer(document);

  expect(status().dataset.state).toBe('open');
  expect(rows()).toHaveLength(0);
  expect(status().textContent).toMatch(/no paired CF\/CP results/i);
});

test('fails closed on a payload that is not the explorer schema', () => {
  const wrong = {...PAYLOAD, schema: 'affinedrift/other/v1'};
  document.getElementById('cfcp-payload').textContent = JSON.stringify(wrong);

  expect(() => UI.mountExplorer(document)).not.toThrow();

  expect(status().dataset.state).toBe('error');
  expect(status().textContent).toContain('affinedrift/cf-cp-explorer/v1');
  expect(rows()).toHaveLength(0);
});

test('fails closed on a row that contradicts its declared results', () => {
  const contradictory = {
    ...PAYLOAD,
    comparisons: [{...PAYLOAD.comparisons[0], difference: 9}],
  };
  document.getElementById('cfcp-payload').textContent = JSON.stringify(contradictory);

  UI.mountExplorer(document);

  expect(status().dataset.state).toBe('error');
  expect(status().textContent).toMatch(/difference for release_angle contradicts/);
  expect(rows()).toHaveLength(0);
  expect(document.getElementById('cfcp-provenance').textContent).toBe('');
});

test('fails closed on malformed JSON', () => {
  document.getElementById('cfcp-payload').textContent = '{not json';

  UI.mountExplorer(document);

  expect(status().dataset.state).toBe('error');
  expect(rows()).toHaveLength(0);
});

test.each([
  [
    'duplicate top-level key',
    `${JSON.stringify(PAYLOAD).slice(0, -1)},"bundle_id":"forged"}`,
  ],
  [
    'duplicate nested value key',
    JSON.stringify(PAYLOAD).replace('"value":12.5', '"value":999,"value":12.5'),
  ],
  [
    'unicode-escaped duplicate key',
    JSON.stringify(PAYLOAD).replace('"value":12.5', '"value":999,"\\u0076alue":12.5'),
  ],
  [
    'float64-overflowing number in extra field',
    `${JSON.stringify(PAYLOAD).slice(0, -1)},"overflow":1e400}`,
  ],
])('fails closed on embedded JSON with %s', (_label, rawJson) => {
  document.getElementById('cfcp-payload').textContent = rawJson;

  UI.mountExplorer(document);

  expect(status().dataset.state).toBe('error');
  expect(rows()).toHaveLength(0);
  expect(document.getElementById('cfcp-provenance').textContent).toBe('');
});

test('fails closed as error when embedded payload is literal JSON null', () => {
  document.getElementById('cfcp-payload').textContent = 'null';

  const controller = UI.mountExplorer(document);

  expect(status().dataset.state).toBe('error');
  expect(controller.getState().state).toBe('error');
  expect(rows()).toHaveLength(0);
  expect(document.getElementById('cfcp-provenance').textContent).toBe('');

  controller.setPayload(null);
  expect(status().dataset.state).toBe('closed');
  expect(controller.getState().state).toBe('closed');
});

test('renders metric names as text, never as markup', () => {
  const hostile = JSON.stringify(PAYLOAD)
    .replaceAll('release_angle', '<img src=x onerror=\\"boom()\\">');
  document.getElementById('cfcp-payload').textContent = hostile;

  UI.mountExplorer(document);

  expect(document.querySelector('#cfcp-rows img')).toBeNull();
  expect(rows()[0].querySelector('td').textContent).toBe('<img src=x onerror="boom()">');
});

test('is idempotent: a second mount replaces rows instead of duplicating them', () => {
  document.getElementById('cfcp-payload').textContent = JSON.stringify(PAYLOAD);

  UI.mountExplorer(document);
  UI.mountExplorer(document);

  expect(rows()).toHaveLength(1);
});

test('registers a controller whose frozen state mirrors the rendered payload', () => {
  document.getElementById('cfcp-payload').textContent = JSON.stringify(PAYLOAD);
  UI.mountExplorer(document);

  const widget = window.AffineDriftWidgets['cf-cp-explorer'];
  const state = widget.getState();
  expect(Object.isFrozen(state)).toBe(true);
  expect(state).toEqual({state: 'open', bundleId: 'cf-cp-test', rowCount: 1});

  widget.setPayload({...PAYLOAD, bundle_id: 'other'});
  expect(widget.getState().bundleId).toBe('other');
  expect(rows()).toHaveLength(1);
});

test('does nothing when the explorer markup is absent', () => {
  document.body.innerHTML = '<p>no explorer here</p>';

  expect(() => UI.mountExplorer(document)).not.toThrow();
  expect(window.AffineDriftWidgets).toBeUndefined();
});
