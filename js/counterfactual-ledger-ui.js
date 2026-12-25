/**
 * #5911 WP-3: DOM presenter for the Instantaneous Ledger view.
 *
 * Load js/counterfactual-ledger-rollout.js first: it owns validation, tolerances, closure
 * checks and the pre/post-switch decision. This file only prints what it returns, unrounded.
 * Any refusal replaces the whole view with an alert. Nothing mounts itself, and matched
 * rollouts are not drawn here.
 */
(function () {
  'use strict';

  const VIEW_MODEL = typeof module !== 'undefined'
    ? require('./counterfactual-ledger-rollout') : CounterfactualLedgerRollout;

  const TITLE = 'Instantaneous Ledger';
  // The view contract declares no acceleration unit, so none is asserted for any source.
  const UNDECLARED_UNIT = 'Unit Not Declared';
  const TERMS = Object.freeze([
    ['ZTCF', 'ztcf'], ['ZVCF', 'zvcf'], ['ZVBL', 'zvbl'], ['ZVCP', 'zvcp'],
    ['Total Acceleration', 'aTotal'],
  ]);

  /** Create an element from properties; strings become text nodes, never markup. */
  function el(tag, props = {}, ...children) {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  }

  function tableOf(caption, headers, rows) {
    const head = headers.map((text) => el('th', { scope: 'col' }, text));
    const body = rows.map(([label, ...values]) => el('tr', {},
      el('th', { scope: 'row' }, label), ...values.map((value) => el('td', {}, String(value)))));
    return el('table', { className: 'table' }, el('caption', {}, caption),
      el('thead', {}, el('tr', {}, ...head)), el('tbody', {}, ...body));
  }

  function contextList(view) {
    const entries = [
      ['Contact Convention', view.contact_convention],
      ['Switch Time', `${view.switch_time_s} s`],
      ['Initial Preload', `${view.initial_preload_J} J`],
      ['Source Kind', view.source_kind],
      ['Coordinate Frame', view.coordinate_frame],
    ];
    return el('dl', {}, ...entries.flatMap(
      ([term, value]) => [el('dt', {}, term), el('dd', {}, value)]));
  }

  function frameTables(frame, unit) {
    const coordinates = frame.aTotal.map((_, idx) => `Coordinate ${idx + 1}`);
    return [
      tableOf(`Ledger Terms (${unit})`, ['Term', ...coordinates],
        TERMS.map(([label, field]) => [label, ...frame[field]])),
      tableOf('Closure Residuals', ['Check', 'Residual', 'Unit'], [
        ['Acceleration Closure', frame.accelResidual, unit],
        ['ZVCP Closure', frame.zvcpResidual, unit],
        ['Power Closure', frame.powerResidualW, 'W'],
        ['Energy Closure', frame.energyClosureResidualJ, 'J'],
      ]),
    ];
  }

  function readoutText(frame) {
    const phase = frame.is_post_switch ? 'Post-Switch' : 'Pre-Switch';
    return `Frame ${frame.frameIdx} · t = ${frame.time_s} s · ${phase}`;
  }

  /** Validate the document and close every frame, so no view is shown over a broken row. */
  function openLedger(rawView) {
    const view = VIEW_MODEL.validateLedgerViewV2(rawView);
    view.time_s.forEach((_, idx) => VIEW_MODEL.computeLedgerFrame(view, idx));
    return view;
  }

  /** Build the view once; `show` updates it in place so the frame control keeps focus. */
  function buildLedger(view, onFrame) {
    const control = el('input', { type: 'range', min: '0', step: '1' });
    control.max = String(view.time_s.length - 1);
    control.addEventListener('input', () => onFrame(Number(control.value)));
    const readout = el('p');
    readout.setAttribute('aria-live', 'polite');
    const tables = el('div');
    const root = el('section', {}, el('h3', {}, TITLE), el('p', {}, VIEW_MODEL.CONDITION_LABEL),
      contextList(view), el('label', {}, 'Frame Index', control), readout, tables);
    root.setAttribute('aria-label', TITLE);
    return {
      root,
      show(frame) {
        control.value = String(frame.frameIdx);
        readout.textContent = readoutText(frame);
        tables.replaceChildren(...frameTables(frame, UNDECLARED_UNIT));
      },
    };
  }

  /**
   * Render a raw ledger-only view document into `container`, replacing its contents.
   *
   * Returns a frozen controller: `getState()` gives `{state: 'open'|'error', frameIdx, message}`
   * and `setFrameIndex(idx)` shows another frame. A refused document stays refused; a refused
   * frame index clears the view until a valid index is set.
   * @throws {TypeError} if `container` is not a DOM Element.
   */
  function mountInstantaneousLedger(container, rawView) {
    if (!(container instanceof Element)) throw new TypeError('container must be a DOM Element');
    let state;
    let view;
    let ledger;

    function fail({ message }) {
      const alert = el('p', {}, `${TITLE} Unavailable: ${message}`);
      alert.setAttribute('role', 'alert');
      container.replaceChildren(alert);
      state = Object.freeze({ state: 'error', frameIdx: null, message });
      return state;
    }

    function setFrameIndex(frameIdx) {
      if (!ledger) return state;
      let frame;
      try {
        frame = VIEW_MODEL.computeLedgerFrame(view, frameIdx);
      } catch (error) {
        return fail(error);
      }
      ledger.show(frame);
      if (ledger.root.parentNode !== container) container.replaceChildren(ledger.root);
      state = Object.freeze({ state: 'open', frameIdx: frame.frameIdx, message: '' });
      return state;
    }

    try {
      view = openLedger(rawView);
      ledger = buildLedger(view, setFrameIndex);
      setFrameIndex(0);
    } catch (error) {
      fail(error);
    }
    return Object.freeze({ getState: () => state, setFrameIndex });
  }

  const CounterfactualLedgerUi = { mountInstantaneousLedger };
  if (typeof module !== 'undefined') module.exports = CounterfactualLedgerUi;
  if (typeof window !== 'undefined') window.CounterfactualLedgerUi = CounterfactualLedgerUi;
})();
