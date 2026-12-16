// Verify the native PTM-style tree rollout from a site's catalogue to a complete
// record and back. Input: catalogue URL and tree URL. Output: widths and record
// identity verified in Chromium. Pass --directory and the X-Mech catalogue URL
// to check its directory against the local public manifest. X-Mech, 2026-12-15.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const projects = require("../../_data/mech_trees.json");

async function checkContrast(page, locator) {
  const previous = await page.locator("html").getAttribute("data-theme");
  for (const theme of ["light", "dark"]) {
    await page.locator("html").evaluate((root, value) => root.dataset.theme = value, theme);
    const ratio = await locator.evaluate(async node => {
      // Measure the settled theme after its CSS color transition.
      getComputedStyle(node).color;
      await Promise.all(node.getAnimations().map(animation => animation.finished));
      const context = document.createElement("canvas").getContext("2d");
      const rgba = css => {
        context.clearRect(0, 0, 1, 1);
        context.fillStyle = css;
        context.fillRect(0, 0, 1, 1);
        return context.getImageData(0, 0, 1, 1).data;
      };
      const luminance = rgb => {
        const [r, g, b] = Array.from(rgb).map(byte => {
          const x = byte / 255;
          return x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4;
        });
        return .2126 * r + .7152 * g + .0722 * b;
      };
      let background;
      for (let parent = node; parent; parent = parent.parentElement) {
        const color = rgba(getComputedStyle(parent).backgroundColor);
        if (color[3] === 255) { background = color; break; }
      }
      if (!background) throw Error("Check requires an opaque background");
      const pair = [luminance(rgba(getComputedStyle(node).color)), luminance(background)].sort((a, b) => b - a);
      return (pair[0] + .05) / (pair[1] + .05);
    });
    assert.ok(ratio >= 4.5, theme + " text contrast " + ratio);
  }
  await page.locator("html").evaluate((root, value) => {
    if (value === null) root.removeAttribute("data-theme");
    else root.dataset.theme = value;
  }, previous);
}

async function verify(browser, home, tree, width, empty = false) {
  const page = await browser.newPage({ viewport: { width, height: 850 } });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  try {
    await page.goto(home);
    const links = page.getByRole("link");
    const index = await links.evaluateAll((items, dest) =>
      items.findIndex(a => a.href === dest && a.getClientRects().length > 0), tree);
    assert.ok(index >= 0, "The catalogue must visibly link to its tree");
    await links.nth(index).click();
    if (empty) {
      await page.getByText(/has 0 curated records\b/).waitFor();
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
    const record = page.getByText(label, { exact: true }).first();
    await record.waitFor({ state: "attached" });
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
  try {
    await page.goto(home);
    const entry = page.getByRole("link", { name: "Browse the Mech tree directory" });
    await entry.focus();
    await entry.press("Enter");
    const rows = page.locator(".mech-tree-directory > li");
    await rows.first().waitFor();
    await checkContrast(page, rows.first().getByRole("link").first());
    assert.deepEqual(await rows.getByRole("heading").allTextContents(), projects.map(p => p.name));
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    for (const [i, project] of projects.entries()) {
      const links = rows.nth(i).getByRole("link");
      const action = links.filter({ hasText: project.published ? "Open " : "rollout PR" });
      const expected = project.published ? project.tree
        : "https://github.com/CultureBotAI/" + project.name + "/pull/" + project.pr;
      assert.equal(await action.getAttribute("href"), expected);
      await action.focus();
      assert.equal(await action.evaluate(a => a === document.activeElement), true);
    }
    console.log(width + "px " + projects.length + " project rows, native links and rollout actions");
  } finally {
    await page.close();
  }
}

async function main() {
  const args = process.argv.slice(2);
  const empty = args[0] === "--empty";
  if (empty) args.shift();
  assert.equal(args.length, 2, "Pass catalogue and tree URLs, or --directory and the X-Mech URL");
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    for (const width of [320, 1280]) {
      if (args[0] === "--directory") await verifyDirectory(browser, new URL(args[1]).href, width);
      else await verify(browser, new URL(args[0]).href, new URL(args[1]).href, width, empty);
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
