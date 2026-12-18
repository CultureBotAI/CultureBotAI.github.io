// Hub #54, #58, #759 and #761, 2026-12-17. Inspect live heatmap cells in Chrome
// or use --local-styles for the candidate CSS. Print font sizes and ring
// contrast for keyboard, mixed and pointer states. Optional asset paths
// compare the deployed bytes with the local census files after publication.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {chromium} = require("playwright");
const origin = "https://culturebotai.github.io";

async function measure(page, low, high) {
  const buttons = page.locator("#fleet-heat tbody td button");
  await buttons.first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  const index = await buttons.evaluateAll((nodes, [min, max]) => nodes.findIndex((node, i) => {
    const shade = Number(node.parentElement.dataset.l);
    return i > 0 && shade >= min && shade <= max;
  }), [low, high]);
  assert.ok(index > 0, "No populated cell in requested shade range");
  const target = buttons.nth(index);
  await page.mouse.move(0, 0);
  await buttons.nth(index - 1).focus();
  await page.keyboard.press("Tab");
  await target.evaluate(node => node.scrollIntoView({behavior: "instant", block: "center", inline: "center"}));
  const focus = await sample(target, true, false);
  await target.hover();
  const combined = await sample(target, true, true);
  await target.evaluate(node => node.blur());
  const hover = await sample(target, false, true);
  assert.deepEqual(combined.bands, focus.bands, "Hover changed the keyboard focus indicator");
  assert.notDeepEqual(hover.bands, focus.bands, "Focus and pointer states are indistinguishable");
  for (const result of [focus, combined, hover]) {
    assert.ok(result.font >= .75 * result.root);
    // At 9:1 between bands, at least one contrasts by 3:1 with any fill.
    assert.ok(result.bandContrast >= 9);
  }
}

async function sample(target, focused, hovered) {
  const png = await target.screenshot({animations: "disabled"});
  const result = await target.evaluate(async (node, data) => {
    const image = new Image();
    image.src = "data:image/png;base64," + data;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = image.width;
    canvas.height = image.height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(image, 0, 0);
    function luminance(y) {
      const rgb = ctx.getImageData(Math.floor(image.width / 2), y, 1, 1).data.slice(0, 3);
      return Array.from(rgb, c => c / 255).map(c =>
        c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4
      ).reduce((sum, c, i) => sum + c * [.2126, .7152, .0722][i], 0);
    }
    const a = luminance(1), b = luminance(3);
    return {shade: node.parentElement.dataset.l, bands: [a, b],
      focused: node.matches(":focus-visible"), hovered: node.matches(":hover"),
      font: parseFloat(getComputedStyle(node).fontSize),
      root: parseFloat(getComputedStyle(document.documentElement).fontSize),
      bandContrast: (Math.max(a, b) + .05) / (Math.min(a, b) + .05)};
  }, png.toString("base64"));
  console.log(result);
  assert.equal(result.focused, focused);
  assert.equal(result.hovered, hovered);
  return result;
}

async function main() {
  const browser = await chromium.launch({channel: "chrome"});
  const files = process.argv.slice(2);
  const local = files[0] === "--local-styles";
  if (local) files.shift();
  try {
    for (const colorScheme of ["light", "dark"]) {
      const page = await browser.newPage({colorScheme, deviceScaleFactor: 1});
      assert.ok((await page.goto(origin + "/mechs/")).ok());
      if (local) {
        const fragment = fs.readFileSync("_fleet/fleet_fragment.html", "utf8");
        const css = fragment.match(/<style>([\s\S]*?)<\/style>/)[1];
        await page.evaluate(css => {
          const styles = [...document.querySelectorAll("style")].filter(s => s.textContent.includes(".fleet-heat-wrap"));
          if (styles.length !== 1) throw Error("Missing heatmap stylesheet");
          styles[0].textContent = css;
        }, css);
      }
      console.log(colorScheme);
      await measure(page, 65, 75);
      await measure(page, 100, 100);
      await page.emulateMedia({forcedColors: "active"});
      const target = page.locator("#fleet-heat tbody td button").first();
      await target.focus();
      await page.keyboard.press("Tab");
      const outline = await page.locator("#fleet-heat td button:focus-visible").evaluate(node => {
        const css = getComputedStyle(node);
        return [css.outlineStyle, css.outlineWidth, css.outlineColor];
      });
      assert.equal(outline[0], "solid");
      assert.equal(outline[1], "2px");
      assert.notEqual(outline[2], "rgba(0, 0, 0, 0)");
      console.log("Forced colors", outline);
      await page.close();
    }
    const context = await browser.newContext();
    for (const file of files) {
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
