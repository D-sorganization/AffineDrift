#!/usr/bin/env node
/*
 * Opens built pages in Chromium and reports what a reader gets (#6428).
 *
 * Reads a request from stdin and writes `{results: [...]}` to stdout. For each
 * page and view it reports load problems, the addresses the page uses, and every
 * place where a label's text appears with whether it can be seen. It makes no
 * decision: check_showcase_publish_gate.py does.
 *
 * Visibility is measured from pixels, not from a list of hiding styles. The page
 * is captured with and without the ink of the label text. Each word must leave
 * enough ink, with enough contrast, in the space its layout gives it. Hidden,
 * transparent, covered, clipped, shrunken and same-colour text all leave none.
 */

const fs = require('fs');
const os = require('os');
const path = require('path');
const { chromium } = require('@playwright/test');

/* Time that page scripts get after the load event before anything is read. */
const SETTLE_MS = 2000;
/* A page is opened again if a file it needs did not load, then reported. */
const LOAD_ATTEMPTS = 3;
/* Pages mostly wait, so a small machine can still open a few at a time. */
const WORKERS = Math.min(12, Math.max(4, os.availableParallelism()));
const LAYOUT_ATTEMPTS = 5;
/* Limits for a visible word. WCAG asks for a contrast of 3 for large text. */
const INK = { contrast: 3, lineHeight: 8, heightShare: 0.3, widthShare: 0.5 };
const NEEDED_TYPES = new Set(['document', 'stylesheet', 'script']);

function assertRequest(request) {
  const isText = (value) => typeof value === 'string' && value !== '';
  if (!isText(request?.site) || !fs.statSync(request.site).isDirectory()) {
    throw new TypeError('site must be the built site folder');
  }
  if (!isText(request.origin)) throw new TypeError('origin must be the public site address');
  for (const name of ['pages', 'views']) {
    if (!Array.isArray(request[name]) || request[name].length === 0) {
      throw new TypeError(`${name} must be a non-empty array`);
    }
  }
  if (!Object.values(request.labels ?? [null]).every(isText)) {
    throw new TypeError('labels must map ids to text');
  }
  if (!Number.isInteger(request.load_timeout_ms) || request.load_timeout_ms <= 0) {
    throw new TypeError('load_timeout_ms must be a positive integer');
  }
  return request;
}

/** Settle with `work`, or fail after `ms`: a hung page never answers. */
async function within(ms, work) {
  let timer;
  const late = new Promise((resolve, reject) => {
    timer = setTimeout(() => reject(new Error(`no answer within ${ms} ms`)), ms);
  });
  try {
    return await Promise.race([work, late]);
  } finally {
    clearTimeout(timer);
  }
}

/** Return the built file that GitHub Pages would serve for a path, or null. */
function builtFile(site, pathname) {
  let relative;
  try {
    relative = decodeURIComponent(pathname);
  } catch {
    return null;
  }
  if (relative.includes('\0')) return null;
  const base = path.join(site, relative);
  if (base !== site && !base.startsWith(site + path.sep)) return null;
  const candidates = [base, `${base}.html`, path.join(base, 'index.html')];
  return candidates.find((file) => fs.statSync(file, { throwIfNoEntry: false })?.isFile()) ?? null;
}

function pageUrl(origin, page) {
  return `${origin}/${page.split('/').map(encodeURIComponent).join('/')}`;
}

/**
 * Serve the site's own address from the build. Other sites' embedded frames are
 * left blank; their scripts, stylesheets and images load from the network.
 */
async function serve(route, request) {
  const wanted = route.request();
  const url = new URL(wanted.url());
  if (url.host === new URL(request.origin).host) {
    const file = builtFile(request.site, url.pathname);
    await route.fulfill(file ? { path: file } : { status: 404, body: 'not built' });
  } else if (wanted.resourceType() === 'document' && wanted.frame().parentFrame()) {
    await route.fulfill({ contentType: 'text/html', body: '' });
  } else {
    await route.continue();
  }
}

/* ---- Functions below, up to `visit`, run inside the page. ---- */

/** Record scripts and stylesheets that fail for any reason, including CSP and SRI. */
function watchLoadErrors() {
  const failed = [];
  Object.defineProperty(window, '__showcaseLoadErrors', { value: failed });
  window.addEventListener('error', (event) => {
    const element = event.target;
    if (element instanceof HTMLScriptElement) failed.push(`script ${element.src}`);
    if (element instanceof HTMLLinkElement && element.relList.contains('stylesheet')) {
      failed.push(`stylesheet ${element.href}`);
    }
  }, true);
}

/** Scroll through the page, so that content added on scroll is there too. */
async function readThrough() {
  const frame = () => new Promise((resolve) => { requestAnimationFrame(() => resolve()); });
  for (let step = 0; step < 200; step += 1) {
    const before = window.scrollY;
    window.scrollBy({ top: window.innerHeight, behavior: 'instant' });
    await frame();
    if (window.scrollY === before) break;
  }
  window.scrollTo({ top: 0, behavior: 'instant' });
  await frame();
}

/** Return every address in the document, including open shadow trees. */
function collectReferences() {
  const LINKS = new Set(['href', 'src', 'srcset', 'poster', 'data', 'xlink:href']);
  const found = new Map();
  const add = (value, base, kind) => {
    let url;
    try {
      url = new URL(value, base).href;
    } catch {
      if (kind === 'mention') return;
      url = value;
    }
    found.set(`${kind} ${url.slice(0, 2048)}`, { url: url.slice(0, 2048), kind });
  };
  const isMedia = (element, { name, value }) => {
    const tag = element.localName;
    // An embedded file that a script made has no address to look up.
    if (['iframe', 'embed', 'object'].includes(tag)) return /^\s*blob:/i.test(value);
    if (tag === 'video') return name === 'src' || name === 'poster';
    if (tag === 'track') return name === 'src';
    return tag === 'source' && name === 'src' && element.parentElement?.localName !== 'audio';
  };
  const roots = [document];
  for (const root of roots) {
    for (const element of root.querySelectorAll('*')) {
      if (element.shadowRoot) roots.push(element.shadowRoot);
      if (element.localName === 'video' && element.currentSrc) {
        add(element.currentSrc, element.baseURI, 'media');
      }
      for (const attribute of element.attributes) {
        const { name, value } = attribute;
        if (isMedia(element, attribute)) {
          add(value, element.baseURI, 'media');
          continue;
        }
        const kind = LINKS.has(name) ? 'link' : 'mention';
        if (kind === 'link' && name !== 'srcset') add(value, element.baseURI, kind);
        if (kind === 'link' && name !== 'srcset') continue;
        for (const word of value.split(/[\s,;"'()<>[\]{}]+/)) {
          if (/(?:\.|%2e)\w/i.test(word)) add(word, element.baseURI, kind);
        }
      }
    }
  }
  return [...found.values()];
}

function missingStylesheets() {
  return [...document.querySelectorAll('link[rel~="stylesheet"]')]
    .filter((link) => link.href && !link.disabled && !link.sheet)
    .map((link) => `stylesheet ${link.href}`);
}

/** Find a label in the text of each block; return its words as text ranges. */
function findLabel(label) {
  const blocks = new Map();
  const blockOf = (node) => {
    let element = node.parentElement;
    while (element.parentElement && /^(inline$|contents$|ruby)/.test(
      getComputedStyle(element).display,
    )) element = element.parentElement;
    return element;
  };
  const push = (block, node, offset, char) => {
    if (!blocks.has(block)) blocks.set(block, []);
    const chars = blocks.get(block);
    const isSpace = /\s/.test(char);
    if (isSpace && (chars.length === 0 || chars.at(-1).char === ' ')) return;
    chars.push({ node, offset, char: isSpace ? ' ' : char });
  };
  const walker = document.createTreeWalker(
    document.documentElement,
    NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT,
  );
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (node.localName === 'br') push(blockOf(node), node, 0, ' ');
    if (node.nodeType !== Node.TEXT_NODE) continue;
    const block = blockOf(node);
    for (let i = 0; i < node.data.length; i += 1) push(block, node, i, node.data[i]);
  }
  const isWordChar = (char) => char !== undefined && /[\p{L}\p{N}]/u.test(char);
  const matches = [];
  for (const chars of blocks.values()) {
    const text = chars.map(({ char }) => char).join('');
    for (let at = text.indexOf(label); at !== -1; at = text.indexOf(label, at + 1)) {
      if (isWordChar(text[at - 1]) || isWordChar(text[at + label.length])) continue;
      const words = [];
      for (const word of label.matchAll(/\S+/g)) {
        const pieces = [];
        for (const { node, offset } of chars.slice(at + word.index, at + word.index + word[0].length)) {
          const last = pieces.at(-1);
          if (last?.startContainer === node) last.setEnd(node, offset + 1);
          else {
            const range = document.createRange();
            range.setStart(node, offset);
            range.setEnd(node, offset + 1);
            pieces.push(range);
          }
        }
        // Punctuation on its own leaves too little ink to measure.
        words.push({ ranges: pieces, measured: isWordChar(word[0].match(/[\p{L}\p{N}]/u)?.[0]) });
      }
      matches.push({ before: text.slice(Math.max(0, at - 80), at), words });
    }
  }
  return matches;
}

/** Return the boxes of each measured word of one match, in the window. */
function wordBoxes(matches, index) {
  return matches[index].words.filter((word) => word.measured).map((word) => (
    word.ranges.flatMap((range) => [...range.getClientRects()])
      .map(({ x, y, width, height }) => ({ x, y, width, height }))
  ));
}

/** Return true if the page's own styles leave every word displayed. */
function isDisplayed(matches, index) {
  const options = { opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true };
  return matches[index].words.every((word) => word.ranges.every(
    (range) => range.startContainer.parentElement.checkVisibility(options),
  ));
}

/**
 * Scroll the window, as a reader can, to put the match in the middle. Inner
 * scroll areas stay where they are: clipped text must not be scrolled into view.
 */
async function scrollToMatch(matches, index) {
  const root = getComputedStyle(document.documentElement).overflowY;
  const body = document.body ? getComputedStyle(document.body).overflowY : 'visible';
  const boxes = matches[index].words.flatMap(
    (word) => word.ranges.flatMap((range) => [...range.getClientRects()]),
  );
  if (boxes.length && !['hidden', 'clip'].includes(root === 'visible' ? body : root)) {
    const top = Math.min(...boxes.map((box) => box.top));
    const bottom = Math.max(...boxes.map((box) => box.bottom));
    window.scrollBy({ top: (top + bottom - window.innerHeight) / 2, behavior: 'instant' });
  }
  for (let i = 0; i < 2; i += 1) {
    await new Promise((resolve) => { requestAnimationFrame(() => resolve()); });
  }
}

/** Paint the match without ink. A highlight changes no layout and no markup. */
function hideInk(matches, index) {
  const sheet = new CSSStyleSheet();
  sheet.replaceSync(`::highlight(showcase-probe) {
    color: transparent; -webkit-text-fill-color: transparent; -webkit-text-stroke-color: transparent;
    text-shadow: none; text-decoration: none; background-color: transparent;
  }`);
  document.adoptedStyleSheets.push(sheet);
  const ranges = matches[index].words.flatMap((word) => word.ranges);
  const highlight = new Highlight(...ranges);
  highlight.priority = 1000000;
  CSS.highlights.set('showcase-probe', highlight);
}

function showInk() {
  CSS.highlights.delete('showcase-probe');
  document.adoptedStyleSheets.pop();
}

/** Compare captures in a clean page. Return the first word that lacks ink, or -1. */
async function firstUnreadableWord({ shots, words, limits }) {
  const load = async (data) => {
    const bytes = Uint8Array.from(atob(data), (char) => char.charCodeAt(0));
    const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }));
    const context = new OffscreenCanvas(image.width, image.height).getContext('2d');
    context.drawImage(image, 0, 0);
    return context.getImageData(0, 0, image.width, image.height);
  };
  const [first, blank, second] = await Promise.all(shots.map(load));
  const channel = (value) => {
    const share = value / 255;
    return share <= 0.04045 ? share / 12.92 : ((share + 0.055) / 1.055) ** 2.4;
  };
  const luminance = ({ data }, at) => (
    0.2126 * channel(data[at]) + 0.7152 * channel(data[at + 1]) + 0.0722 * channel(data[at + 2])
  );
  const contrast = (one, other, at) => {
    const [low, high] = [luminance(one, at), luminance(other, at)].sort((a, b) => a - b);
    return (high + 0.05) / (low + 0.05);
  };
  const isReadable = (box) => {
    if (box.height < limits.lineHeight) return false;
    const xs = [];
    const ys = [];
    for (let y = Math.max(0, Math.floor(box.y)); y < Math.min(first.height, box.y + box.height); y += 1) {
      for (let x = Math.max(0, Math.floor(box.x)); x < Math.min(first.width, box.x + box.width); x += 1) {
        const at = (y * first.width + x) * 4;
        // Two captures with ink must agree, so that a moving picture is not ink.
        if (contrast(first, blank, at) >= limits.contrast
          && contrast(second, blank, at) >= limits.contrast) {
          xs.push(x);
          ys.push(y);
        }
      }
    }
    if (!xs.length) return false;
    const span = (values) => values.reduce((a, b) => Math.max(a, b)) - values.reduce((a, b) => Math.min(a, b)) + 1;
    return span(xs) >= box.width * limits.widthShare && span(ys) >= box.height * limits.heightShare;
  };
  return words.findIndex((boxes) => boxes.length === 0 || !boxes.every(isReadable));
}

/* ---- Functions below run in Node. ---- */

/** Return why a reader cannot see one match, or an empty string if they can. */
async function whyHidden(page, analyst, matches, index) {
  const capture = async () => (
    (await page.screenshot({ animations: 'disabled', scale: 'css' })).toString('base64')
  );
  for (let attempt = 0; attempt < LAYOUT_ATTEMPTS; attempt += 1) {
    await matches.evaluate(scrollToMatch, index);
    if (!await matches.evaluate(isDisplayed, index)) return 'its styles hide it';
    const words = await matches.evaluate(wordBoxes, index);
    const shots = [await capture()];
    await matches.evaluate(hideInk, index);
    shots.push(await capture());
    await matches.evaluate(showInk);
    shots.push(await capture());
    const after = await matches.evaluate(wordBoxes, index);
    if (JSON.stringify(after) !== JSON.stringify(words)) continue;
    const word = await analyst.evaluate(firstUnreadableWord, { shots, words, limits: INK });
    return word === -1 ? '' : `word ${word + 1} of its text cannot be read on the screen`;
  }
  return 'the page did not hold still';
}

async function sightingsOf(page, analyst, labels) {
  const sightings = {};
  for (const [id, label] of Object.entries(labels)) {
    const matches = await page.evaluateHandle(findLabel, label);
    const befores = await matches.evaluate((found) => found.map(({ before }) => before));
    sightings[id] = [];
    for (const [index, before] of befores.entries()) {
      const reason = await whyHidden(page, analyst, matches, index);
      sightings[id].push({ before, visible: reason === '', reason });
    }
    await matches.dispose();
  }
  return sightings;
}

/**
 * Watch one page's traffic. When it redirects, files the first page lacked no
 * longer matter; a page that did not load always does.
 */
function watchTraffic(page) {
  const traffic = { problems: new Set(), pageProblems: new Set(), references: [], navigating: false };
  const note = (wanted, why) => {
    const type = wanted.resourceType();
    if (!NEEDED_TYPES.has(type)) return;
    const problems = type === 'document' ? traffic.pageProblems : traffic.problems;
    problems.add(`${type} ${wanted.url()} did not load: ${why}`);
  };
  page.on('request', (wanted) => {
    if (wanted.isNavigationRequest() && !wanted.frame().parentFrame()) traffic.navigating = true;
    const isMedia = ['media', 'texttrack'].includes(wanted.resourceType());
    const isAudio = /\.(mp3|m4a|ogg|wav)([?#]|$)/i.test(wanted.url());
    traffic.references.push({
      url: wanted.url().slice(0, 2048), kind: isMedia && !isAudio ? 'media' : 'link',
    });
  });
  page.on('requestfailed', (wanted) => note(wanted, wanted.failure()?.errorText));
  page.on('response', (response) => {
    if (response.status() >= 400) note(response.request(), `HTTP ${response.status()}`);
  });
  // A new address set by history.pushState makes no request, so it clears nothing.
  page.on('framenavigated', (frame) => {
    if (frame !== page.mainFrame() || !traffic.navigating) return;
    traffic.navigating = false;
    traffic.problems.clear();
  });
  page.on('crash', () => traffic.pageProblems.add('the page crashed'));
  return traffic;
}

/** Load a page, let its scripts settle, and add what it uses to `traffic`. */
async function load(page, request, name, traffic) {
  const timeout = request.load_timeout_ms;
  await page.goto(pageUrl(request.origin, name), { waitUntil: 'load', timeout });
  await page.evaluate(readThrough);
  await page.waitForTimeout(SETTLE_MS);
  await page.waitForLoadState('load', { timeout });
  const final = new URL(page.url());
  if (final.origin !== request.origin || !builtFile(request.site, final.pathname)?.endsWith('.html')) {
    traffic.problems.add(`the page left the site for ${page.url()}`);
    return;
  }
  for (const frame of page.frames()) {
    if (frame !== page.mainFrame() && new URL(frame.url(), final).host !== final.host) continue;
    traffic.references.push(...await frame.evaluate(collectReferences));
    const failed = await frame.evaluate(() => window.__showcaseLoadErrors ?? []);
    for (const file of [...failed, ...await frame.evaluate(missingStylesheets)]) {
      traffic.problems.add(`${file} did not load`);
    }
  }
}

/** Open one page once and describe it. Any failure to do so is a problem. */
async function visit(browser, analyst, request, { page: name, view }) {
  const context = await browser.newContext({
    viewport: { width: view.width, height: view.height },
    colorScheme: view.color_scheme,
    serviceWorkers: 'block',
  });
  await context.addInitScript(watchLoadErrors);
  await context.route('**/*', (route) => serve(route, request));
  const page = await context.newPage();
  const traffic = watchTraffic(page);
  let sightings = {};
  try {
    const limit = 2 * request.load_timeout_ms + SETTLE_MS;
    await within(limit, load(page, request, name, traffic));
    sightings = await within(limit, sightingsOf(page, analyst, request.labels));
  } catch (error) {
    traffic.problems.add(`the page could not be rendered: ${error.message.split('\n')[0]}`);
  }
  await within(request.load_timeout_ms, context.close()).catch(() => undefined);
  const unique = new Map(traffic.references.map((item) => [`${item.kind} ${item.url}`, item]));
  return {
    page: name,
    view: view.id,
    problems: [...traffic.pageProblems, ...traffic.problems],
    references: [...unique.values()],
    sightings,
  };
}

async function visitWithRetries(browser, analyst, request, item) {
  let result;
  for (let attempt = 1; attempt <= LOAD_ATTEMPTS; attempt += 1) {
    result = await visit(browser, analyst, request, item);
    if (result.problems.length === 0) break;
  }
  return result;
}

async function probe(input) {
  const request = assertRequest(input);
  request.site = fs.realpathSync(request.site);
  const queue = request.pages.flatMap((page) => request.views.map((view) => ({ page, view })));
  const results = [];
  const browser = await chromium.launch();
  try {
    const work = async () => {
      const analyst = await browser.newPage();
      while (queue.length) {
        results.push(await visitWithRetries(browser, analyst, request, queue.shift()));
      }
    };
    await Promise.all(Array.from({ length: WORKERS }, work));
  } finally {
    await browser.close();
  }
  return { results };
}

if (require.main === module) {
  probe(JSON.parse(fs.readFileSync(0, 'utf8')))
    .then((report) => { process.stdout.write(JSON.stringify(report)); })
    .catch((error) => {
      console.error(error.stack ?? String(error));
      process.exitCode = 1;
    });
}

module.exports = { assertRequest, builtFile, probe };
