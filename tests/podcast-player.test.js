/** Podcast web player (#6275): the page's episode list is derived from the feed, never authored.
 *
 * The feed is written by src/tools/podcast/feed.py, so every rejection below is a case
 * that builder already refuses. A player that rendered a record the builder would refuse
 * would offer listeners audio the podcast does not serve.
 */
const fs = require("fs");
const path = require("path");

const player = require("../js/podcast-player");

const ROOT = path.join(__dirname, "..");
const PAGE = path.join(ROOT, "pages", "podcast.qmd");
const MODULE = path.join(ROOT, "js", "podcast-player.js");
const GUID = "urn:affinedrift:podcast:ep001-upstreamdrift-putting-core";
const TITLE = "One Shared Putting Core";
const URL = "https://audio.affinedrift.com/podcast/ep001.mp3";

/** One approved episode, rendered the way src/tools/podcast/feed.py renders it. */
function feedWith({ guid = GUID, url = URL, length = "12345", type = "audio/mpeg", extra = "" } = {}) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
  <channel>
    <title>AffineDrift Daily</title>
    <item>
      <title>${TITLE}</title>
      <description>Why eleven private putting implementations collapsed into one core.</description>
      <pubDate>Tue, 22 Dec 2026 00:00:00 +0000</pubDate>
      <guid isPermaLink="false">${guid}</guid>
      <itunes:duration>4:05</itunes:duration>
      <enclosure url="${url}" length="${length}" type="${type}"/>
    </item>${extra}
  </channel>
</rss>`;
}

function episode(overrides = {}) {
  return {
    guid: GUID,
    title: TITLE,
    description: "Why eleven private putting implementations collapsed into one core.",
    published: "Tue, 22 Dec 2026 00:00:00 +0000",
    publishedDate: "2026-12-22",
    duration: "4:05",
    url: URL,
    mimeType: "audio/mpeg",
    lengthBytes: 12345,
    ...overrides,
  };
}

describe("the page is wired to the feed, never to a copy of it", () => {
  const page = fs.readFileSync(PAGE, "utf8");

  test("it loads the player and points it at the committed feed", () => {
    expect(page).toContain('<script src="../js/podcast-player.js"></script>');
    expect(page).toContain('data-feed="../podcast/feed.xml"');
    expect(fs.existsSync(path.join(ROOT, "podcast", "feed.xml"))).toBe(true);
  });

  test("it offers a reader without JavaScript the feed itself", () => {
    const noscript = page.match(/<noscript>([\s\S]*?)<\/noscript>/);
    expect(noscript).not.toBeNull();
    expect(noscript[1]).toContain('<a href="../podcast/feed.xml"');
    expect(page.toLowerCase()).toMatch(/subscribe|podcast app/);
  });

  test("it ships no authored episode list, audio link or permanent guid", () => {
    const container = page.match(
      /<div class="podcast-player"[\s\S]*?<\/div>/,
    );
    expect(container).not.toBeNull();
    expect(container[0]).not.toMatch(/<li\b|<audio\b/);
    expect(page).not.toContain(".mp3");
    expect(page).not.toContain("urn:affinedrift:podcast:");
  });
});

describe("episodesFromFeed", () => {
  test("the committed feed parses, and it publishes nothing until an episode is approved", () => {
    const xml = fs.readFileSync(path.join(ROOT, "podcast", "feed.xml"), "utf8");
    expect(player.episodesFromFeed(xml)).toEqual([]);
  });

  test("reads every field the feed builder writes", () => {
    const [parsed] = player.episodesFromFeed(feedWith());
    expect(parsed).toEqual(episode());
  });

  test.each([
    ["an HTML page", "<html><body>Not a feed</body></html>"],
    ["a feed with no channel", "<rss version=\"2.0\"></rss>"],
  ])("refuses %s", (_label, xml) => {
    expect(() => player.episodesFromFeed(xml)).toThrow(TypeError);
  });

  test("keeps one entry per item, in feed order", () => {
    const second = `<item>
      <title>b</title>
      <description>second</description>
      <pubDate>Wed, 23 Dec 2026 00:00:00 +0000</pubDate>
      <guid isPermaLink="false">urn:affinedrift:podcast:ep002</guid>
      <itunes:duration>5:00</itunes:duration>
      <enclosure url="https://audio.affinedrift.com/ep002.mp3" length="2" type="audio/mpeg"/>
    </item>`;
    const parsed = player.episodesFromFeed(feedWith({ extra: second }));
    expect(parsed.map((entry) => entry.guid)).toEqual([GUID, "urn:affinedrift:podcast:ep002"]);
  });

  test("refuses an item that carries no enclosure, or more than one", () => {
    const stripped = feedWith().replace(/\s*<enclosure [^>]*\/>/, "");
    expect(() => player.episodesFromFeed(stripped)).toThrow(/enclosure/);
    const doubled = feedWith().replace(
      "</item>",
      `<enclosure url="${URL}" length="2" type="audio/mpeg"/></item>`,
    );
    expect(() => player.episodesFromFeed(doubled)).toThrow(/enclosure/);
  });

  test.each([
    ["a plain-http host", "http://audio.affinedrift.com/ep001.mp3"],
    ["a scheme-relative host", "//audio.affinedrift.com/ep001.mp3"],
    ["an inline script", "javascript:alert(1)"],
    ["an empty url", ""],
  ])("refuses %s", (_label, url) => {
    expect(() => player.episodesFromFeed(feedWith({ url }))).toThrow(/https/);
  });

  test.each([["audio/mp3"], ["application/octet-stream"], ["AUDIO/MPEG"]])(
    "refuses a %s enclosure",
    (type) => {
      expect(() => player.episodesFromFeed(feedWith({ type }))).toThrow(/audio\/mpeg/);
    },
  );

  test.each([
    ["zero", "0"],
    ["negative", "-12"],
    ["fractional", "1.5"],
    ["exponent", "1e6"],
    ["hex", "0x10"],
    ["padded", " 12345"],
    ["trailing text", "12345 bytes"],
    ["empty", ""],
    ["beyond the safe-integer range", "9007199254740992"],
  ])("refuses a %s byte length", (_label, length) => {
    expect(() => player.episodesFromFeed(feedWith({ length }))).toThrow(/length/);
  });

  test("refuses two items claiming the same permanent guid", () => {
    const duplicated = feedWith({
      extra: `<item>
        <title>again</title>
        <description>again</description>
        <pubDate>Wed, 23 Dec 2026 00:00:00 +0000</pubDate>
        <guid isPermaLink="false">${GUID}</guid>
        <itunes:duration>4:05</itunes:duration>
        <enclosure url="https://audio.affinedrift.com/ep001b.mp3" length="2" type="audio/mpeg"/>
      </item>`,
    });
    expect(() => player.episodesFromFeed(duplicated)).toThrow(/guid/);
  });
});

describe("renderEpisodes", () => {
  test("builds a seekable audio element per episode and replaces what was there", () => {
    const container = document.createElement("div");
    container.innerHTML = "<p id=\"stale\">Loading…</p>";
    expect(player.renderEpisodes(document, container, [episode()])).toBe(1);

    expect(container.querySelector("#stale")).toBeNull();
    const items = container.querySelectorAll("li");
    expect(items).toHaveLength(1);
    const audio = items[0].querySelector("audio");
    expect(audio.getAttribute("src")).toBe(episode().url);
    expect(audio.hasAttribute("controls")).toBe(true);
    expect(audio.getAttribute("preload")).toBe("metadata");
    expect(items[0].querySelector("time").getAttribute("datetime")).toBe("2026-12-22");
    expect(items[0].textContent).toContain("One Shared Putting Core");
  });

  test("renders nothing, and no error message, for an empty feed", () => {
    const container = document.createElement("div");
    container.innerHTML = "<p>Loading…</p>";
    expect(player.renderEpisodes(document, container, [])).toBe(0);
    expect(container.textContent).toBe("");
  });

  test.each([
    ["a non-array", "nope"],
    ["a null entry", [null]],
    ["a string byte length", [episode({ lengthBytes: "12345" })]],
    ["a boolean byte length", [episode({ lengthBytes: true })]],
    ["NaN bytes", [episode({ lengthBytes: NaN })]],
    ["infinite bytes", [episode({ lengthBytes: Infinity })]],
    ["zero bytes", [episode({ lengthBytes: 0 })]],
    ["negative bytes", [episode({ lengthBytes: -1 })]],
    ["a plain-http source", [episode({ url: "http://audio.affinedrift.com/ep001.mp3" })]],
  ])("refuses %s", (_label, list) => {
    const container = document.createElement("div");
    expect(() => player.renderEpisodes(document, container, list)).toThrow(TypeError);
    expect(container.textContent).toBe("");
  });
});

describe("mount", () => {
  test("renders the parsed feed after a successful fetch", async () => {
    const container = document.createElement("div");
    container.id = "podcast-player";
    const fetchImpl = async () => ({ ok: true, text: async () => feedWith() });
    await expect(
      player.mount(document, { feedUrl: "feed.xml", fetchImpl, container }),
    ).resolves.toBe(1);
    expect(container.querySelectorAll("audio")).toHaveLength(1);
  });

  test("reports an unreachable feed instead of throwing at the reader", async () => {
    const container = document.createElement("div");
    const fetchImpl = async () => ({ ok: false, status: 503, text: async () => "" });
    await expect(
      player.mount(document, { feedUrl: "feed.xml", fetchImpl, container }),
    ).resolves.toBe(0);
    expect(container.textContent).toMatch(/unavailable/i);
    expect(container.querySelector("[role=\"status\"]")).not.toBeNull();
  });

  test("says so, rather than showing an empty list, when no episode is published yet", async () => {
    const container = document.createElement("div");
    const fetchImpl = async () => ({
      ok: true,
      text: async () => fs.readFileSync(path.join(ROOT, "podcast", "feed.xml"), "utf8"),
    });
    await expect(
      player.mount(document, { feedUrl: "feed.xml", fetchImpl, container }),
    ).resolves.toBe(0);
    expect(container.textContent).toMatch(/no episodes/i);
  });
});

/** Map each module-scope function (at most one indent, inside the UMD factory) to its lines. */
function moduleFunctionLines(source) {
  const sites = new Map();
  source.split("\n").forEach((text, index) => {
    const match = /^(?: {2})?(?:async )?function\s*\*?\s*([\w$]+)\s*\(/.exec(text);
    if (match) sites.set(match[1], [...(sites.get(match[1]) || []), index + 1]);
  });
  return sites;
}

describe("module source", () => {
  // Hoisting silently keeps the last copy, so an edit to an earlier one changes nothing.
  test("declares each module-scope function exactly once", () => {
    const sites = moduleFunctionLines(fs.readFileSync(MODULE, "utf8"));
    expect([...sites.keys()]).toEqual(
      expect.arrayContaining(["episodesFromFeed", "renderEpisodes", "mount"]),
    );
    const duplicates = [...sites]
      .filter(([, lines]) => lines.length > 1)
      .map(([name, lines]) => `${name} declared at lines ${lines.join(", ")}`);
    expect(duplicates).toEqual([]);
  });
});
