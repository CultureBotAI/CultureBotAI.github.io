// Verify the native PTM-style tree rollout from a site's catalogue to a complete
// record and back. Input: catalogue URL and tree URL. Output: widths and record
// identity verified in Chromium. Pass --directory and the X-Mech catalogue URL
// to check its directory against the local public manifest. --target URL checks
// a single destination and its first full record or empty state. For a catalogue
// and tree URL, --empty checks an empty registry and --toggle tests the theme
// button and preference after reload. X-Mech #740, 2026-12-16.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const projects = require("../../_data/mech_trees.json");

async function checkContrast(page, locator) {
  const previous = await page.locator("html").getAttribute("data-theme");
  for (const theme of ["light", "dark"]) {
    await page.locator("html").evaluate((root, value) => root.dataset.theme = value, theme);
    await locator.scrollIntoViewIfNeeded();
    const sample = await locator.evaluate(async node => {
      const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
      let text;
      while ((text = walker.nextNode()) && !text.textContent.trim()) {}
      if (!text) throw Error("The contrast target has no text");
      const animations = [];
      for (let parent = text.parentElement; parent; parent = parent.parentElement) {
        getComputedStyle(parent).backgroundColor;
        animations.push(...parent.getAnimations().filter(a => Number.isFinite(a.effect?.getComputedTiming().endTime)));
      }
      await Promise.all(animations.map(a => a.finished));
      const range = document.createRange();
      range.selectNodeContents(text);
      const rect = range.getClientRects()[0];
      const origin = node.getBoundingClientRect();
      const ink = getComputedStyle(text.parentElement);
      return { color: ink.webkitTextFillColor || ink.color, y: rect.y - origin.y + rect.height / 2,
        xs: [.2, .5, .8].map(f => rect.x - origin.x + rect.width * f) };
    });
    // A screenshot with invisible glyphs preserves gradients and translucent layers.
    const background = await locator.screenshot({scale: "css", animations: "disabled",
      style: "* { -webkit-text-fill-color: transparent !important; text-shadow: none !important; text-decoration-color: transparent !important; }"});
    const ratio = await page.evaluate(async ({sample, png}) => {
      const image = new Image();
      image.src = "data:image/png;base64," + png;
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = image.width;
      canvas.height = image.height;
      const ctx = canvas.getContext("2d");
      ctx.drawImage(image, 0, 0);
      const luminance = ([r, g, b]) => {
        const linear = c => c <= 10 ? c / 3294.6 : ((c / 255 + .055) / 1.055) ** 2.4;
        return .2126 * linear(r) + .7152 * linear(g) + .0722 * linear(b);
      };
      const y = Math.max(0, Math.min(canvas.height - 1, Math.floor(sample.y)));
      const xs = sample.xs.map(offset => Math.max(0, Math.min(canvas.width - 1, Math.floor(offset))));
      const luminanceAt = x => luminance(ctx.getImageData(x, y, 1, 1).data);
      const surfaces = xs.map(luminanceAt);
      ctx.fillStyle = sample.color;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      return Math.min(...xs.map((x, i) => {
        const ink = luminanceAt(x), bg = surfaces[i];
        return (Math.max(bg, ink) + .05) / (Math.min(bg, ink) + .05);
      }));
    }, {sample, png: background.toString("base64")});
    assert.ok(ratio >= 4.5, theme + " text contrast " + ratio);
  }
  await page.locator("html").evaluate((root, value) => {
    if (value === null) root.removeAttribute("data-theme");
    else root.dataset.theme = value;
  }, previous);
}

async function verify(browser, home, tree, width, empty = false, toggle = false) {
  const page = await browser.newPage({ viewport: { width, height: 850 } });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  try {
    await page.goto(home);
    const entry = await page.waitForFunction(dest => Array.from(document.links)
      .find(link => link.href === dest && link.getClientRects().length > 0), tree);
    await entry.asElement().click();
    await page.waitForURL(tree);
    if (toggle) {
      const button = page.locator("button.theme-toggle");
      await button.press("Enter");
      const choice = await page.locator("html").getAttribute("data-theme");
      assert.ok(["light", "dark"].includes(choice));
      await page.reload();
      assert.equal(await page.locator("html").getAttribute("data-theme"), choice);
      await button.click();
      assert.notEqual(await page.locator("html").getAttribute("data-theme"), choice);
    }
    if (empty) {
      const message = page.getByText(/has 0 curated records\b/);
      await message.waitFor();
      await checkContrast(page, message);
      assert.equal(await page.locator(".mt-chart-link, .mt-record").count(), 0);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      assert.deepEqual(errors, []);
      console.log(width + "px confirmed empty native registry " + tree);
      return;
    }
    const category = page.locator(".mt-chart-link").first();
    await category.waitFor();
    await checkContrast(page, page.locator(".mt-lookup label"));
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    await category.focus();
    await page.keyboard.press("Enter");
    const item = page.locator(".mt-record").first();
    await item.waitFor();
    const categoryURL = page.url();
    const id = await item.locator(".mt-id").textContent();
    await item.focus();
    await page.keyboard.press("Enter");
    const full = page.getByRole("link", { name: "Open full record" });
    await full.waitFor();
    const selected = page.url();
    assert.equal(await page.locator(".mt-primary-id").textContent(), id);
    const label = await page.locator(".mt-heading").textContent();
    const native = new URL(await full.getAttribute("href"), selected).href;
    await Promise.all([page.waitForURL(native), full.click()]);
    const record = page.getByText(label, { exact: true }).and(page.locator(":visible")).first();
    await record.waitFor();
    await page.goBack();
    await full.waitFor();
    assert.equal(page.url(), selected);
    await page.goBack();
    await item.waitFor();
    assert.equal(page.url(), categoryURL);
    await page.goto("about:blank");
    await page.goto(selected);
    await full.waitFor();
    assert.equal(await page.locator(".mt-primary-id").textContent(), id);
    const stale = new URL(selected);
    const params = new URLSearchParams(stale.hash.slice(1));
    params.set("record", "test:missing-record");
    stale.hash = params;
    await page.goto("about:blank");
    await page.goto(stale.href);
    const recover = page.getByRole("link", { name: "Return to category" });
    await recover.click();
    await item.waitFor();
    assert.equal(page.url(), categoryURL);
    assert.deepEqual(errors, []);
    console.log(width + "px " + id + " " + native);
  } finally {
    await page.close();
  }
}

async function verifyDirectory(browser, home, width) {
  const page = await browser.newPage({ viewport: { width, height: 850 } });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  try {
    await page.goto(home);
    const entry = page.getByRole("link", { name: "Browse the Mech tree directory" });
    await checkContrast(page, entry);
    await entry.focus();
    await entry.press("Enter");
    const rows = page.locator(".mech-tree-directory > li");
    await rows.first().waitFor();
    const returnLink = page.getByRole("navigation", { name: "Parent directory", exact: true })
      .getByRole("link", { name: "Back to X-Mech directory", exact: true });
    await checkContrast(page, returnLink);
    await checkContrast(page, rows.first().getByRole("link").first());
    assert.deepEqual(await rows.getByRole("heading").allTextContents(), projects.map(p => p.name));
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    for (const [i, project] of projects.entries()) {
      const links = rows.nth(i).getByRole("link");
      const site = new URL(project.tree);
      const slug = site.pathname.split("/")[1];
      const expected = [];
      if (project.published) expected.push(["Open " + project.name + " tree", project.tree]);
      if (project.subset) expected.push([project.subset.label, project.subset.url]);
      if (!project.published) {
        expected.push([project.name + " site", site.origin + "/" + slug + "/"]);
        expected.push([project.name + " rollout PR", "https://github.com/CultureBotAI/" + slug + "/pull/" + project.pr]);
      }
      assert.equal(await links.count(), expected.length);
      for (const [name, href] of expected) {
        const action = rows.nth(i).getByRole("link", {name, exact: true});
        assert.equal(await action.getAttribute("href"), href);
        await action.focus();
        assert.equal(await action.evaluate(a => a === document.activeElement), true);
      }
    }
    await returnLink.focus();
    await returnLink.press("Enter");
    await page.waitForURL(home);
    await entry.waitFor({state: "visible"});
    assert.deepEqual(errors, []);
    console.log(width + "px " + projects.length + " project rows, native links, rollout actions and return navigation");
  } finally {
    await page.close();
  }
}

async function verifyTarget(browser, url, width) {
  const project = projects.find(p => p.tree === url || p.subset?.url === url);
  assert.ok(project, "Expected a directory destination");
  const page = await browser.newPage({viewport: {width, height: 850}});
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  try {
    const response = await page.goto(url);
    assert.ok(response?.ok(), url);
    let result = "empty registry";
    if (project.empty && project.tree === url) {
      await page.getByText(/has 0 curated records\b/).waitFor();
      assert.equal(await page.locator(".mt-chart-link, .mt-record").count(), 0);
    } else {
      await page.locator(".mt-chart-link").first().press("Enter");
      const item = page.locator(".mt-record").first();
      const id = await item.locator(".mt-id").textContent();
      assert.ok(id.trim());
      await item.press("Enter");
      await page.locator(".mt-primary-id").waitFor();
      assert.equal(await page.locator(".mt-primary-id").textContent(), id);
      const full = page.getByRole("link", {name: "Open full record", exact: true});
      await full.waitFor();
      const destination = await full.evaluate(link => link.href);
      assert.ok(/^https?:/.test(destination), destination);
      const record = await page.goto(destination);
      assert.ok(record?.ok(), "Could not open " + destination);
      result = id + " " + record.url();
    }
    assert.deepEqual(errors, []);
    console.log(width + "px " + url + " " + result);
  } finally {
    await page.close();
  }
}

async function main() {
  const args = process.argv.slice(2);
  const empty = args[0] === "--empty";
  const toggle = args[0] === "--toggle";
  if (empty || toggle) args.shift();
  assert.equal(args.length, 2,
    "Pass [--empty | --toggle] CATALOGUE_URL TREE_URL, --target TREE_URL, or --directory XMECH_URL");
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    for (const width of [320, 1280]) {
      if (args[0] === "--directory") await verifyDirectory(browser, new URL(args[1]).href, width);
      else if (args[0] === "--target") await verifyTarget(browser, new URL(args[1]).href, width);
      else await verify(browser, new URL(args[0]).href, new URL(args[1]).href, width, empty, toggle);
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
