/** Filters browser noise that is not a first-party AffineDrift regression. */

const TRANSIENT_SUBRESOURCE_CONSOLE_RE =
  /Failed to load resource: the server responded with a status of (502|503|504)\b/;

// A local static server occasionally drops an idle keep-alive socket under
// Chromium's parallel fetch burst (run 46688743757: three MathJax woff
// requests closed mid-stream on one page out of 1,216 cells). The reload
// re-fetches them; a genuinely broken resource still fails every attempt.
// ERR_ABORTED is excluded — that is the page cancelling, not the server.
const TRANSIENT_SUBRESOURCE_NETWORK_ERRORS = [
  'net::ERR_CONNECTION_CLOSED',
  'net::ERR_CONNECTION_RESET',
  'net::ERR_EMPTY_RESPONSE',
];

function isTransientSubresourceLoadConsoleError(message) {
  return TRANSIENT_SUBRESOURCE_CONSOLE_RE.test(message);
}

function isTransientSubresourceConnectionDrop(failure) {
  if (!failure.startsWith('requestfailed: ')) return false;
  const detail = failure.slice('requestfailed: '.length);
  return TRANSIENT_SUBRESOURCE_NETWORK_ERRORS.some((token) => detail.endsWith(`: ${token}`));
}

function failuresAreOnlyRetriableSubresourceNoise(failures) {
  return failures.length > 0 && failures.every((failure) => {
    if (!failure.startsWith('console: ')) return false;
    return isTransientSubresourceLoadConsoleError(failure.slice('console: '.length));
  });
}

function hasTransientSubresourceFailure(failures, listeners = {}) {
  if (Array.isArray(listeners?.transientResponses) && listeners.transientResponses.length > 0) {
    return true;
  }
  if (!Array.isArray(failures)) return false;
  return failures.some((failure) => {
    if (typeof failure !== 'string') return false;
    if (failure.startsWith('console: ')) {
      return isTransientSubresourceLoadConsoleError(failure.slice('console: '.length));
    }
    if (failure.startsWith('response: ')) {
      return /(502|503|504)\b/.test(failure);
    }
    if (failure.startsWith('requestfailed: ')) {
      return isTransientSubresourceConnectionDrop(failure);
    }
    return false;
  });
}

function isActionableConsoleError(message) {
  if (message.includes('Permissions policy violation: compute-pressure')) return false;
  if (message.includes('Failed to load resource: net::ERR_')) return false;
  return true;
}

function isActionablePageError(message) {
  return !message.includes("Failed to read the 'localStorage' property from 'Window'");
}

module.exports = {
  TRANSIENT_SUBRESOURCE_NETWORK_ERRORS,
  failuresAreOnlyRetriableSubresourceNoise,
  hasTransientSubresourceFailure,
  isActionableConsoleError,
  isActionablePageError,
  isTransientSubresourceConnectionDrop,
  isTransientSubresourceLoadConsoleError,
};
