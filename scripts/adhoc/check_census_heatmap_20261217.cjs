// Hub #54, #58 and #759, 2026-12-17. Inspect a live mid-tone heatmap cell
// in Chrome and print font sizes and focus contrast. Optional asset paths
// compare the deployed bytes with the local census files after publication.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {chromium} = require("playwright");
const origin = "https://culturebotai.github.io";

async function measure(page) {
  const buttons = page.locator("#fleet-heat tbody td button");
  await buttons.first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  const index = await buttons.evaluateAll(nodes => nodes.findIndex((node, i) => {
    const shade = Number(node.parentElement.dataset.l);
    return i > 0 && shade >= 65 && shade <= 75;
  }));
  assert.ok(index > 0, "No populated mid-tone cell");
  const target = buttons.nth(index);
  await buttons.nth(index - 1).focus();
  await page.keyboard.press("Tab");
  await target.evaluate(node => node.scrollIntoView({behavior: "instant", block: "center", inline: "center"}));
  const png = await target.screenshot({animations: "disabled"});
  const result = await target.evaluate(async (node, data) => {
    if (!node.matches(":focus-visible")) throw Error("Keyboard focus missed the target");
    const image = new Image();
    image.src = "data:image/png;base64," + data;
    await image.decode();
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    ctx.drawImage(image, 0, 0);
    function luminance(y) {
      const rgb = ctx.getImageData(Math.floor(image.width / 2), y, 1, 1).data.slice(0, 3);
      return Array.from(rgb, c => c / 255).map(c =>
        c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4
      ).reduce((sum, c, i) => sum + c * [.2126, .7152, .0722][i], 0);
    }
    const a = luminance(1), b = luminance(3);
    return {shade: node.parentElement.dataset.l, text: node.textContent,
      font: parseFloat(getComputedStyle(node).fontSize),
      root: parseFloat(getComputedStyle(document.documentElement).fontSize),
      bandContrast: (Math.max(a, b) + .05) / (Math.min(a, b) + .05)};
  }, png.toString("base64"));
  console.log(result);
  assert.ok(result.font >= .75 * result.root);
  assert.ok(result.bandContrast >= 3);
}

async function main() {
  const browser = await chromium.launch({channel: "chrome"});
  try {
    for (const colorScheme of ["light", "dark"]) {
      const page = await browser.newPage({colorScheme, deviceScaleFactor: 1});
      assert.ok((await page.goto(origin + "/mechs/")).ok());
      console.log(colorScheme);
      await measure(page);
      await page.close();
    }
    const context = await browser.newContext();
    for (const file of process.argv.slice(2)) {
      assert.match(file, /^assets\/fleet\/(cells|edges)\/[\w.-]+\.json$/);
      const response = await context.request.get(origin + "/" + file);
      assert.equal(response.status(), 200, file);
      assert.ok(fs.readFileSync(file).equals(await response.body()), file);
      console.log("Matched", file);
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
