/** Pure view-model helpers for the self-hosted CF/CP explorer (#5917, WP-6). */
const EXPLORER_SCHEMA = 'affinedrift/cf-cp-explorer/v1';

/** Same relative tolerance as FLOAT_REL_TOL in the Python contract. */
const FLOAT_REL_TOL = 1e-12;

function requireThat(condition, message) {
  if (!condition) throw new Error(message);
}

function requireObject(value, label) {
  const isObject = typeof value === 'object' && value !== null && !Array.isArray(value);
  requireThat(isObject, `${label} must be an object`);
  return value;
}

function requireArray(value, label) {
  requireThat(Array.isArray(value), `${label} must be an array`);
  return value;
}

function requireText(value, label) {
  requireThat(typeof value === 'string' && value.length > 0, `${label} must be non-empty text`);
  return value;
}

function requireNumber(value, label) {
  requireThat(Number.isFinite(value), `${label} must be a finite number`);
  return value;
}

/** Validate the declared results and index them by their unique name. */
function indexResults(results) {
  const declared = new Map();
  for (const entry of requireArray(results, 'results')) {
    const result = requireObject(entry, 'declared result');
    const name = requireText(result.name, 'declared result name');
    requireThat(!declared.has(name), `duplicate declared result ${name}`);
    requireNumber(result.value, `value for ${name}`);
    requireNumber(result.absolute_tolerance, `tolerance for ${name}`);
    requireThat(result.absolute_tolerance >= 0, `tolerance for ${name} must be non-negative`);
    requireText(result.unit, `unit for ${name}`);
    declared.set(name, result);
  }
  return declared;
}

/** Return the declared result one side of a row cites, refusing any divergence. */
function citedResult(row, regime, declared) {
  const name = `${regime}_${row.metric}`;
  const summary = requireObject(row[regime], `${regime} summary for ${row.metric}`);
  requireThat(summary.name === name, `${regime} summary for ${row.metric} must cite ${name}`);
  const result = declared.get(name);
  requireThat(result, `comparison ${row.metric} cites undeclared result ${name}`);
  for (const field of ['value', 'absolute_tolerance']) {
    requireThat(summary[field] === result[field], `${name} ${field} diverges from its result`);
  }
  requireThat(row.unit === result.unit, `unit for ${row.metric} diverges from ${name}`);
  return result;
}

/** Refuse a relative difference the row's own numbers do not support. */
function assertRelative(row, cpValue) {
  const relative = row.relative_difference;
  if (cpValue === 0) {
    const absent = relative === null || relative === undefined;
    requireThat(absent, `relative difference for ${row.metric} must be null when cp is zero`);
    return;
  }
  requireNumber(relative, `relative difference for ${row.metric}`);
  const expected = row.difference / Math.abs(cpValue);
  requireThat(
    Number.isFinite(expected),
    `expected relative difference for ${row.metric} must be finite`,
  );
  const limit = FLOAT_REL_TOL * Math.max(Math.abs(relative), Math.abs(expected));
  const gap = Math.abs(relative - expected);
  requireThat(
    Number.isFinite(gap) && gap <= limit,
    `relative difference for ${row.metric} contradicts its values`,
  );
}

/** Validate one comparison row against the declared results; return its metric. */
function assertComparison(entry, declared) {
  const row = requireObject(entry, 'comparison');
  const metric = requireText(row.metric, 'comparison metric');
  const cf = citedResult(row, 'cf', declared);
  const cp = citedResult(row, 'cp', declared);
  requireNumber(row.difference, `difference for ${metric}`);
  const expected = cf.value - cp.value;
  requireThat(Number.isFinite(expected), `expected difference for ${metric} must be finite`);
  const combinedTol = cf.absolute_tolerance + cp.absolute_tolerance;
  requireThat(Number.isFinite(combinedTol), `combined tolerance for ${metric} must be finite`);
  const gap = Math.abs(row.difference - expected);
  requireThat(
    Number.isFinite(gap) && gap <= combinedTol,
    `difference for ${metric} contradicts its values`,
  );
  assertRelative(row, cp.value);
  return metric;
}

/** Reject any document assert_explorer_payload refuses in
 * src/tools/build_cf_cp_explorer_payload.py. The shared cases in
 * tests/fixtures/cf-cp-explorer.contract.json hold the two contracts together.
 */
function assertExplorerPayload(payload) {
  requireThat(payload && payload.schema === EXPLORER_SCHEMA, `expected schema ${EXPLORER_SCHEMA}`);
  requireText(payload.bundle_id, 'bundle_id');
  requireText(payload.protocol_id, 'protocol_id');
  const source = requireObject(payload.source, 'source');
  requireText(source.repository, 'source repository');
  requireText(source.commit, 'source commit');
  const declared = indexResults(payload.results);
  const metrics = new Set();
  for (const entry of requireArray(payload.comparisons, 'comparisons')) {
    const metric = assertComparison(entry, declared);
    requireThat(!metrics.has(metric), `duplicate comparison metric ${metric}`);
    metrics.add(metric);
  }
  for (const name of declared.keys()) {
    const metric = name.startsWith('cf_') ? name.slice(3) : '';
    const hidden = metric && declared.has(`cp_${metric}`) && !metrics.has(metric);
    requireThat(!hidden, `comparisons are missing paired metric ${metric}`);
  }
}

/** Significant digits shown when fixed decimals would round a nonzero value to zero. */
const TINY_SIGNIFICANT_DIGITS = 2;

/** Render a finite number so that only an exact zero reads as zero.
 * Fixed decimals are kept unless they round a nonzero value to zero; that value is
 * shown with TINY_SIGNIFICANT_DIGITS significant digits instead (0.0040, 1.0e-9).
 * The sign always agrees with the value, and zero (including -0) is unsigned.
 */
function nonzeroText(value, decimals) {
  const fixed = value.toFixed(decimals);
  const hidesValue = value !== 0 && Number(fixed) === 0;
  return hidesValue ? value.toPrecision(TINY_SIGNIFICANT_DIGITS) : fixed;
}

/** Prefix '+' to the text of a positive number; negative text carries its own '-'. */
function withSign(value, text) {
  return value > 0 ? `+${text}` : text;
}

/** Format a finite relative difference as a percentage without overflowing to Infinity%. */
function percentText(relative) {
  const percent = relative * 100;
  if (Number.isFinite(percent)) return nonzeroText(percent, 1);
  const [mantissa, exponent] = String(relative).split('e');
  return `${mantissa}e+${Number(exponent) + 2}`;
}

/** Format a declared value with its declared unit; the unit is never guessed.
 * Two decimals, or two significant digits where those would show a nonzero value
 * as zero (see nonzeroText).
 */
function formatValue(value, unit) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new Error('value must be finite');
  }
  if (typeof unit !== 'string' || unit.length === 0) {
    throw new Error('unit must be non-empty');
  }
  return `${nonzeroText(value, 2)} ${unit}`;
}

/** Turn payload comparisons into display rows for the article table and explorer. */
function comparisonRows(payload) {
  assertExplorerPayload(payload);
  return payload.comparisons.map((row) => {
    const relative = row.relative_difference;
    return {
      metric: row.metric,
      cfLabel: `CF ${formatValue(row.cf.value, row.unit)}`,
      cpLabel: `CP ${formatValue(row.cp.value, row.unit)}`,
      differenceLabel: withSign(row.difference, formatValue(row.difference, row.unit)),
      relativeLabel:
        typeof relative === 'number'
          ? `${withSign(relative, percentText(relative))}%`
          : 'n/a',
    };
  });
}

const CfCpExplorer = {EXPLORER_SCHEMA, assertExplorerPayload, formatValue, comparisonRows};
if (typeof window !== 'undefined') window.CfCpExplorer = CfCpExplorer;
if (typeof module !== 'undefined') module.exports = CfCpExplorer;
