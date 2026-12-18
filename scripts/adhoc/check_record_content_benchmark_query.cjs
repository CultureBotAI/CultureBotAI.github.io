// Stage out-of-order count and card updates in Chrome for fleet #665
// (2026-12-12). Inputs: the native benchmark query observer and Playwright.
// Output: confirms stale record links and incomplete result batches are ignored.
"use strict";
const assert = require("node:assert/strict");
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const {runQuery} = require("./benchmark_record_content_browsers.cjs");

async function main() {
  const browser = await chromium.launch({executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || undefined});
  try {
    for (const updateOrder of ["count before links", "links before full batch"]) {
      const page = await browser.newPage();
      await page.route("http://bench.test/", route => route.fulfill({
        contentType: "text/html", body: '<input id="q"><p id="count">1 found</p><div id="cards"><a href="/old">New</a></div>',
      }));
      await page.goto("http://bench.test/");
      await page.evaluate(order => {
        const rows = document.getElementById("cards");
        const fragment = '<a href="/new">New</a>';
        const old = rows.innerHTML;
        document.getElementById("q").addEventListener("input", () => {
          document.getElementById("count").textContent = "9 found";
          rows.innerHTML = order === "count before links" ? old.repeat(3) : fragment;
          window.phase = "partial";
          setTimeout(() => {
            rows.innerHTML = fragment + '<a href="/b">B</a><a href="/c">C</a>';
            window.phase = "complete";
          }, 100);
        });
      }, updateOrder);
      const result = await page.evaluate(runQuery, {
        config: {querySelector: "#q", rowsSelector: "#cards a", statusSelector: "#count", countPattern: "^(\\d+)", minReadyRows: 3},
        query: {value: "new", expected: 9, firstIncludes: "New", firstLinkIncludes: "/new"},
      });
      assert.equal(await page.evaluate(() => window.phase), "complete", updateOrder);
      assert.equal(result.renderedRows, 3);
      assert.equal(result.firstHref, "/new");
      console.log(updateOrder, result.firstHref, result.renderedRows);
      await page.close();
    }
  } finally { await browser.close(); }
}
main().catch(error => {console.error(error); process.exitCode = 1;});
