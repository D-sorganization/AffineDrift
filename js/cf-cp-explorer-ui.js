/** DOM binding for the self-hosted CF/CP explorer (#5917, WP-6).
 *
 * Markup contract (all ids optional except the app root):
 *   #cfcp-app                       root; mounting is a no-op elsewhere
 *   #cfcp-status[role=status]        fail-closed state, `data-state` closed|open|error
 *   #cfcp-provenance                bundle identity, only after a valid payload
 *   #cfcp-rows (tbody)              one row per paired comparison
 *   #cfcp-payload                   script[type="application/json"] explorer payload
 *
 * Every displayed number comes from the payload built by
 * src/tools/build_cf_cp_explorer_payload.py; labels come from the shared
 * view model in cf-cp-explorer.js (load that module first). With no approved
 * bundle nothing is shown.
 */
'use strict';

const EX = typeof module !== 'undefined' ? require('./cf-cp-explorer') : globalThis.CfCpExplorer;

const NOT_INGESTED = 'No approved CF/CP bundle has been ingested, so the explorer stays closed.';
const NO_PAIRS = 'The approved bundle has no paired CF/CP results to compare.';
const NO_PAYLOAD = Symbol('no-payload');

function byId(doc, id) {
  return doc.getElementById(id);
}

/** Parse the embedded payload strictly; absent or blank means nothing was ingested. */
function readPayload(doc) {
  const element = byId(doc, 'cfcp-payload');
  if (!element) return NO_PAYLOAD;
  const text = element.textContent.trim();
  return text ? EX.parseStrictJson(text) : NO_PAYLOAD;
}

/** Describe the verified bundle; the payload contract requires every field used here. */
function provenanceText(payload) {
  const {repository, commit} = payload.source;
  return `Bundle ${payload.bundle_id} (${payload.protocol_id}) from ${repository}@${commit}.`;
}

function setStatus(doc, state, message) {
  const element = byId(doc, 'cfcp-status');
  if (!element) return;
  element.dataset.state = state;
  element.textContent = message;
}

function setProvenance(doc, text) {
  const element = byId(doc, 'cfcp-provenance');
  if (element) element.textContent = text;
}

/** Build one display row; textContent keeps payload strings inert. */
function rowElement(doc, model) {
  const row = doc.createElement('tr');
  const labels = [model.metric, model.cfLabel, model.cpLabel,
    model.differenceLabel, model.relativeLabel];
  for (const text of labels) {
    const cell = doc.createElement('td');
    cell.textContent = text;
    row.appendChild(cell);
  }
  return row;
}

/** Replace the body with one row per paired comparison and return the count. */
function renderRows(doc, models) {
  const body = byId(doc, 'cfcp-rows');
  if (!body) return 0;
  body.replaceChildren(...models.map(model => rowElement(doc, model)));
  return models.length;
}

function emptyState(doc, state, message) {
  renderRows(doc, []);
  setProvenance(doc, '');
  setStatus(doc, state, message);
  return Object.freeze({state, bundleId: null, rowCount: 0});
}

/** Render one payload; returns the frozen state reported by the controller. */
function renderPayload(doc, payload, {allowNullClose = true} = {}) {
  if (allowNullClose && payload === null) return emptyState(doc, 'closed', NOT_INGESTED);
  let models;
  try {
    models = EX.comparisonRows(payload);
  } catch (error) {
    return emptyState(doc, 'error', `Explorer payload rejected: ${error.message}`);
  }
  const rowCount = renderRows(doc, models);
  setProvenance(doc, provenanceText(payload));
  setStatus(doc, 'open', rowCount ? `${rowCount} paired CF/CP metric(s) shown.` : NO_PAIRS);
  return Object.freeze({state: 'open', bundleId: payload.bundle_id, rowCount});
}

/** Register the controller used by the article and by OJS-style reactive cells. */
function registerController(win, doc, initial) {
  let state = initial;
  const controller = Object.freeze({
    getState: () => state,
    setPayload: payload => (state = renderPayload(doc, payload)),
  });
  const registry = win.AffineDriftWidgets || (win.AffineDriftWidgets = {});
  registry['cf-cp-explorer'] = controller;
  return controller;
}

/** Bind the embedded payload to the explorer markup; no-op without #cfcp-app. */
function mountExplorer(doc) {
  if (!byId(doc, 'cfcp-app')) return null;
  const win = doc.defaultView || globalThis;
  let payload;
  try {
    payload = readPayload(doc);
  } catch (error) {
    const state = emptyState(doc, 'error', `Explorer payload is not JSON: ${error.message}`);
    return registerController(win, doc, state);
  }
  const initial = payload === NO_PAYLOAD
    ? emptyState(doc, 'closed', NOT_INGESTED)
    : renderPayload(doc, payload, {allowNullClose: false});
  return registerController(win, doc, initial);
}

const CfCpExplorerUi = {mountExplorer};
if (typeof window !== 'undefined') window.CfCpExplorerUi = CfCpExplorerUi;
if (typeof module !== 'undefined') module.exports = CfCpExplorerUi;
