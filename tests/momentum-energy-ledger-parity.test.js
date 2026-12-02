/** Browser parity for js/momentum-energy-ledger.js against the shared analytic fixture. */
const fs = require('fs');
const path = require('path');
const ledger = require('../js/momentum-energy-ledger.js');

const fixture = JSON.parse(fs.readFileSync(
  path.join(__dirname, 'fixtures/momentum_energy_ledger_analytic.json'), 'utf8'));

function expectRecord(actual, expected, tolerance, label) {
  expect(Object.keys(actual).sort()).toEqual(Object.keys(expected).sort());
  for (const [key, value] of Object.entries(expected)) {
    const bound = tolerance.abs + tolerance.rel * Math.abs(value);
    const gap = Math.abs(actual[key] - value);
    if (!(gap <= bound)) throw new Error(`${label}.${key}: |${gap}| > ${bound}`);
  }
}

function closureBalance(initial, final) {
  return {
    linear_impulse_x: final.linear_momentum_x - initial.linear_momentum_x,
    linear_impulse_y: final.linear_momentum_y - initial.linear_momentum_y,
    angular_impulse_about_origin:
      final.angular_momentum_about_origin - initial.angular_momentum_about_origin,
    work_at_com: final.mechanical_energy - initial.mechanical_energy,
  };
}

describe('momentum and energy ledger parity fixture', () => {
  test('declares the analytic schema and versioned tolerance policy', () => {
    expect(fixture.schema).toBe('affinedrift/momentum-energy-ledger-analytic/v2');
    expect(fixture.tolerance.policy).toBe('adr-0002-closed-form/v1');
    expect(fixture.tolerance.abs).toBeLessThanOrEqual(1e-12);
    expect(fixture.tolerance.rel).toBeLessThanOrEqual(1e-12);
  });

  test('replays every analytic ledger', () => {
    for (const item of fixture.ledgers) {
      expectRecord(
        ledger.segmentLedger(item.state, fixture.gravity),
        item.expected,
        fixture.tolerance,
        item.id,
      );
    }
  });

  test('replays every analytic interval', () => {
    for (const item of fixture.intervals) {
      const advanced = ledger.advanceConstantWrench(
        item.state, item.wrench, fixture.gravity, item.duration);
      expectRecord(advanced.final_state, item.expected_state, fixture.tolerance, item.id);
      expectRecord(
        ledger.segmentLedger(advanced.final_state, fixture.gravity),
        item.expected_ledger,
        fixture.tolerance,
        `${item.id}.ledger`,
      );
      expectRecord(advanced.balance, item.expected_balance, fixture.tolerance, `${item.id}.balance`);
      const closure = closureBalance(
        ledger.segmentLedger(item.state, fixture.gravity),
        ledger.segmentLedger(advanced.final_state, fixture.gravity));
      expectRecord(advanced.balance, closure, fixture.tolerance, `${item.id}.closure`);
    }
  });

  test('replays every analytic system', () => {
    for (const item of fixture.systems) {
      const initial = ledger.systemLedger(item.segments, fixture.gravity);
      expectRecord(initial, item.expected_ledger, fixture.tolerance, `${item.id}.initial`);
      const advanced = ledger.advanceConstantWrenches(
        item.segments, item.wrenches, fixture.gravity, item.duration);
      expect(advanced.final_states).toHaveLength(item.expected_final_states.length);
      advanced.final_states.forEach((state, index) => expectRecord(
        state, item.expected_final_states[index], fixture.tolerance, `${item.id}.final[${index}]`));
      const final = ledger.systemLedger(advanced.final_states, fixture.gravity);
      expectRecord(final, item.expected_final_ledger, fixture.tolerance, `${item.id}.final_ledger`);
      expectRecord(advanced.balance, item.expected_balance, fixture.tolerance, `${item.id}.balance`);
      expectRecord(advanced.balance, closureBalance(initial, final),
        fixture.tolerance, `${item.id}.closure`);
    }
  });

  test('rejects a non-positive mass and a couple on a point mass', () => {
    const spinning = fixture.ledgers[0].state;
    const point = fixture.ledgers[1].state;
    const wrench = {force_x: 0, force_y: 0, torque_about_com: 1};
    expect(() => ledger.segmentLedger({...spinning, mass: 0}, fixture.gravity))
      .toThrow('mass must be positive');
    expect(() => ledger.advanceConstantWrench(point, wrench, fixture.gravity, 0.2))
      .toThrow('torque_about_com requires positive inertia');
  });

  test('rejects malformed system segment and wrench lists', () => {
    const spinning = fixture.ledgers[0].state;
    const zero = {force_x: 0, force_y: 0, torque_about_com: 0};
    expect(() => ledger.systemLedger([], fixture.gravity))
      .toThrow('segments must contain at least one entry');
    expect(() => ledger.systemLedger('segments', fixture.gravity))
      .toThrow('segments must be a list');
    expect(() => ledger.systemLedger([spinning, 'segment'], fixture.gravity))
      .toThrow('state must be an object');
    expect(() => ledger.advanceConstantWrenches([spinning], [], fixture.gravity, 0.2))
      .toThrow('wrenches must contain at least one entry');
    expect(() => ledger.advanceConstantWrenches([spinning, spinning], [zero], fixture.gravity, 0.2))
      .toThrow('wrenches must match segments');
    expect(() => ledger.advanceConstantWrenches([spinning], zero, fixture.gravity, 0.2))
      .toThrow('wrenches must be a list');
  });
});
