/** Pure view-model helpers for the self-hosted CF/CP explorer (#5917, WP-6). */
const EXPLORER_SCHEMA = 'affinedrift/cf-cp-explorer/v1';

/** Reject anything but the payload from src/tools/build_cf_cp_explorer_payload.py. */
function assertExplorerPayload(payload) {
  if (!payload || payload.schema !== EXPLORER_SCHEMA) {
    throw new Error(`expected schema ${EXPLORER_SCHEMA}`);
  }
  if (!Array.isArray(payload.results) || !Array.isArray(payload.comparisons)) {
    throw new Error('results and comparisons must be arrays');
  }
  for (const row of payload.comparisons) {
    if (!row || typeof row.metric !== 'string' || !row.cf || !row.cp) {
      throw new Error('each comparison needs metric, cf and cp');
    }
  }
}

/** Format a declared value with its declared unit; the unit is never guessed. */
function formatValue(value, unit) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new Error('value must be finite');
  }
  if (typeof unit !== 'string' || unit.length === 0) {
    throw new Error('unit must be non-empty');
  }
  return `${value.toFixed(2)} ${unit}`;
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
      differenceLabel: `${row.difference > 0 ? '+' : ''}${formatValue(row.difference, row.unit)}`,
      relativeLabel:
        typeof relative === 'number'
          ? `${relative > 0 ? '+' : ''}${(relative * 100).toFixed(1)}%`
          : 'n/a',
    };
  });
}

const CfCpExplorer = {EXPLORER_SCHEMA, assertExplorerPayload, formatValue, comparisonRows};
if (typeof window !== 'undefined') window.CfCpExplorer = CfCpExplorer;
if (typeof module !== 'undefined') module.exports = CfCpExplorer;
