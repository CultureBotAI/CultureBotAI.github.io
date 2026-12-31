// X-Mech #848, 2026-12-30. Check a local production build without site JavaScript.
// Inputs are Jekyll output directory and viewport widths. Output is a JSON line per width.
const { chromium } = require("playwright");
const path = require("node:path");
const fs = require("node:fs");
const assert = require("node:assert/strict");

const root = path.resolve(process.argv[2]);
const origin = "https://culturebotai.github.io";
const projects = JSON.parse(fs.readFileSync(path.join(root, "mechs/projects.json"), "utf8"));

async function inspect(browser, width) {
  const page = await browser.newPage({ javaScriptEnabled: false, viewport: { width, height: 900 } });
  await page.route("**/*", async route => {
    const url = new URL(route.request().url());
    const file = path.resolve(root, "." + url.pathname, url.pathname.endsWith("/") ? "index.html" : "");
    if (url.origin !== origin || !file.startsWith(root + path.sep) || !fs.existsSync(file))
      return route.abort();
    await route.fulfill({ path: file });
  });
  await page.goto(origin + "/mechs/");
  const heading = await page.locator("h1").innerText();
  assert(heading.includes(String(projects.length)));
  const links = new Set(await page.locator("a[href]").evaluateAll(nodes => nodes.map(a => a.href)));
  for (const project of projects) assert(links.has(project.url), project.name);
  assert.equal(await page.locator("link[rel=canonical]").getAttribute("href"), origin + "/mechs/");
  for (const url of ["/llms.txt", "/mechs/projects.json"]) {
    assert(await page.locator('a[href="' + url + '"]').isVisible());
    const response = await page.goto(origin + url);
    assert(response.ok());
    const body = await response.text();
    for (const project of projects) assert(body.includes(project.url));
    await page.goBack();
  }
  console.log(JSON.stringify({width, heading, projects: projects.length, formats: ["Markdown", "JSON"]}));
  await page.close();
}

(async () => {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    assert(process.argv.length > 3);
    for (const width of process.argv.slice(3).map(Number)) await inspect(browser, width);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
