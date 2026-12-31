// Private companion to the ledger presenter. No branch projection or new dynamics.
(function () {
  'use strict';
  const badge = document.querySelector('#quarto-draft-alert');
  if (badge) document.querySelector('header')?.prepend(badge);
  const main = document.querySelector('.study');
  const ledger = main.querySelector('#ledger');
  const rollout = main.querySelector('#rollout');
  const slider = rollout.querySelector('input');

  function fail(message) {
    const alert = document.createElement('p');
    alert.setAttribute('role', 'alert');
    alert.textContent = `Teaching views unavailable. ${message}`;
    main.replaceChildren(alert);
  }

  function same(a, b) {
    return Array.isArray(a) && a.length === b.length && b.every((v, i) => v === a[i]);
  }

  function checkRun(view, run) {
    const pairs = [run.q, run.v, run.u_ref, run.u_rollout];
    if (view.source_kind !== 'teaching' || run.control_hold !== 'zero_order' ||
        run.provenance.generator !== 'src/affine_control/counterfactual_teaching_bundle.py' ||
        'upstreamdrift_revision' in run.provenance || 'command' in run.provenance ||
        typeof run.provenance.generated_at !== 'string' || !run.provenance.generated_at ||
        !/^#\d+$/.test(run.provenance.issue) ||
        'rollouts' in run || !same(run.t, view.time_s) ||
        !pairs.every((series) => Array.isArray(series) && series.length === run.t.length &&
          series.every((row) => Array.isArray(row) && row.length === 2 && row.every(Number.isFinite))) ||
        !view.ledger_rows.every((row) => row.a_total.length === 2) ||
        !same(run.x_ref_0, [...run.q[0], ...run.v[0]]) || !same(run.x_rollout_0, run.x_ref_0) ||
        !run.u_rollout.every((row, i) => same(row, run.u_ref[i]))) {
      throw new Error('Expected one matched teaching run on the ledger grid.');
    }
    return pairs;
  }

  function mount({ ledger: view, trajectory: run }) {
    const model = window.CounterfactualLedgerUi.mountInstantaneousLedger(ledger, view);
    if (model.getState().state !== 'open') return fail(model.getState().message);
    const pairs = checkRun(view, run);
    const cells = rollout.querySelectorAll('td');
    const position = rollout.querySelector('.position');
    const last = run.t.length - 1;
    slider.max = String(last);
    rollout.querySelector('.condition').textContent = CounterfactualLedgerRollout.CONDITION_LABEL;
    rollout.querySelector('.context').textContent =
      `${view.contact_convention} · switch at ${view.switch_time_s} s · ${view.initial_preload_J} J initial preload`;
    rollout.querySelector('.switch').textContent = view.switch_time_s === run.t[last]
      ? 'The switch falls at the final sample, so this run stays wall-free.'
      : 'The switch sets when the tip wall may act. It does not change the input.';
    main.querySelector('.source').textContent =
      `Teaching source · ${run.provenance.generator} · ${run.t.length} samples · ${run.control_hold} hold`;

    function show({ state, frameIdx, message }) {
      if (state !== 'open') return fail(message);
      slider.value = String(frameIdx);
      position.textContent = `Frame ${frameIdx} · t = ${run.t[frameIdx]} s`;
      slider.setAttribute('aria-valuetext', position.textContent);
      pairs.forEach((series, k) => series[frameIdx].forEach((value, j) => {
        cells[2 * k + j].textContent = String(value);
      }));
    }
    ledger.addEventListener('input', () => show(model.getState()));
    slider.addEventListener('input', () => show(model.setFrameIndex(slider.valueAsNumber)));
    show(model.getState());
    main.querySelector('.views').hidden = false;
  }

  try {
    mount(JSON.parse(document.querySelector('#teaching-data').textContent));
  } catch (error) {
    fail(error.message);
  }
})();
