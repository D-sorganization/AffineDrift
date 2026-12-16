#!/usr/bin/env node
// #5171 close-out: axe WCAG A/AA, geometry and full-page screenshots of live pages.
// Usage: CHROME_PATH=<chromium> node scripts/ux-evidence/5171/capture_closeout.js <outDir>
const path = require("path");
const { chromium } = require("playwright");
const AxeBuilder = require("@axe-core/playwright").default;

const BASE_URL =
  process.env.AFFINEDRIFT_BASE_URL || "https://www.affinedrift.com";
const AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

const PAGES = [
  { slug: "home", name: "Home", path: "/" },
  {
    slug: "theory",
    name: "Theory Part 1",
    path: "/articles/theory-part1.html",
  },
  {
    slug: "ch03",
    name: "Physics of Golf ch03",
    path: "/articles/The_Physics_of_Golf/quarto/ch03_double_pendulum.html",
  },
  { slug: "about", name: "About", path: "/pages/about.html", axeOnly: true },
];

const VIEWPORTS = [
  [375, 812],
  [768, 1024],
  [1440, 900],
].map(([width, height]) => ({ width, height }));

/** Geometry behind the slice targets in #5164, #5166, #5167 and #5168. */
function measureGeometry() {
  const box = (sel) =>
    document.querySelector(sel)?.getBoundingClientRect() ?? null;
  const main = box("main.content, #quarto-document-content");
  const paragraph = document.querySelector("main p");
  let proseCh = null;
  if (paragraph) {
    const probe = document.createElement("span");
    probe.textContent = "0";
    paragraph.appendChild(probe);
    proseCh =
      paragraph.getBoundingClientRect().width /
      probe.getBoundingClientRect().width;
    probe.remove();
  }
  const title = box("#title-block-header, header#title-block-header");
  return {
    contentWidthPx: main ? Math.round(main.width) : null,
    headerHeightPx: Math.round(box("#quarto-header")?.height ?? 0),
    bodyFontPx: paragraph
      ? parseFloat(getComputedStyle(paragraph).fontSize)
      : null,
    proseMeasureCh: proseCh ? Math.round(proseCh) : null,
    overflowPx: document.documentElement.scrollWidth - window.innerWidth,
    titleBlockShare: title
      ? +(title.bottom / window.innerHeight).toFixed(2)
      : null,
  };
}

async function scanPage(page, entry, viewport, outDir) {
  await page.goto(`${BASE_URL}${entry.path}`, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  const label = `${viewport.width}x${viewport.height}`;
  if (!entry.axeOnly) {
    const file = path.join(outDir, `${entry.slug}-${label}.jpg`);
    await page.screenshot({ path: file, fullPage: true, quality: 60 });
  }
  const geometry = await page.evaluate(measureGeometry);
  const result = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze();
  return {
    page: entry.name,
    viewport: label,
    passes: result.passes.length,
    violations: result.violations.map((v) => `${v.id}:${v.impact}`),
    ...geometry,
  };
}

async function main() {
  const outDir = process.argv[2];
  if (!outDir) throw new Error("usage: capture_closeout.js <outDir>");
  const executablePath = process.env.CHROME_PATH;
  const browser = await chromium.launch({ executablePath });
  const rows = [];
  for (const viewport of VIEWPORTS) {
    const options = { viewport, reducedMotion: "reduce" };
    const context = await browser.newContext(options);
    const page = await context.newPage();
    for (const entry of PAGES)
      rows.push(await scanPage(page, entry, viewport, outDir));
    await context.close();
  }
  await browser.close();
  for (const row of [{ axeTags: AXE_TAGS }, ...rows])
    console.log(JSON.stringify(row));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
