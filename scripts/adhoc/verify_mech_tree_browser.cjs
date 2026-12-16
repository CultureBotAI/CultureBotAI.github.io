// Verify the native PTM-style tree rollout from a site's catalogue to a complete
// record and back. Input: catalogue URL and tree URL. Output: widths and record
// identity verified in Chromium. X-Mech tree directory, 2026-12-15.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");

async function verify(browser, home, tree, width) {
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
    const category = page.locator(".mt-chart-link").first();
    await category.waitFor();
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
    assert.deepEqual(errors, []);
    console.log(width + "px " + id + " " + native);
  } finally {
    await page.close();
  }
}

async function main() {
  const [home, tree] = process.argv.slice(2).map(url => new URL(url).href);
  assert.ok(home && tree, "Pass the catalogue and tree URLs");
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    for (const width of [320, 1280]) await verify(browser, home, tree, width);
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
