/* Compare published browsers before and after record-content facets (fleet #663,
 * 2026-12-12). Inputs are two checked-out Pages artifacts and their revisions.
 * Output is a JSON receipt with raw paired measurements and resource digests.
 * Run --canary baseline once before a paired batch. See the report in _fleet/reviews. */
"use strict";
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const {createHash} = require("node:crypto");
const fs = require("node:fs");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const {parseArgs} = require("node:util");
const {gzipSync} = require("node:zlib");
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || "playwright");

const adapters = {
  duf: {
    prefix: "/DUFMech/pages/", entry: "index.html", scope: "All 8,296 published family records", gitTracked: true,
    readySelector: "#family-controls:not([hidden])", rowsSelector: "#family-table tbody tr",
    querySelector: "#family-query", statusSelector: "#family-count", countPattern: "^([\\d,]+) of ",
    minReadyRows: 50, queries: [{value: "PF28257", expected: 1, firstLinkIncludes: "families/PF28257.html"},
      {value: "DUF", expected: 6532, firstLinkIncludes: "families/PF04149.html"}],
  },
  taxon: {
    prefix: "/TaxonMech/pages/", entry: "browse.html", scope: "All 626,048 published taxon records", gitTracked: true,
    readySelector: "#taxon-dynamic-pages:not([hidden])", rowsSelector: "#taxon-results tbody tr",
    querySelector: "#taxon-query", statusSelector: "#taxon-status", countPattern: "^([\\d,]+) of ",
    minReadyRows: 200, queries: [{value: "NCBITaxon:3796088", expected: 1, firstLinkIncludes: "taxon.html?id=NCBITaxon:3796088"},
      {value: "NCBITaxon:3", expected: 86718, firstLinkIncludes: "taxon.html?id=NCBITaxon:3879924"}],
  },
  proteintraits: {prefix: "/proteintraitsmech/", ...require("./benchmark_record_content_proteintraits.cjs")},
  "proteintraits-global": {prefix: "/proteintraitsmech/",
    ...require("./benchmark_record_content_proteintraits_global.cjs")},
};
const types = {".html": "text/html", ".css": "text/css", ".js": "application/javascript",
  ".json": "application/json", ".gz": "application/gzip", ".svg": "image/svg+xml",
  ".png": "image/png", ".ico": "image/x-icon", ".woff2": "font/woff2"};
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const round = value => Math.round(value * 10) / 10;

async function serve(prefix) {
  const cache = new Map();
  let root;
  const server = http.createServer((req, res) => {
    const pathname = decodeURIComponent(new URL(req.url, "http://localhost").pathname);
    if (pathname === "/favicon.ico") return res.writeHead(204).end();
    if (!pathname.startsWith(prefix)) return res.writeHead(404).end();
    const file = path.resolve(root, pathname.slice(prefix.length));
    if (!file.startsWith(root + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
      return res.writeHead(404).end();
    }
    if (!cache.has(file)) {
      const raw = fs.readFileSync(file);
      const ext = path.extname(file).toLowerCase();
      const compress = [".html", ".css", ".js", ".json", ".svg", ".txt"].includes(ext);
      const gitBlob = createHash("sha1").update("blob " + raw.length + "\0").update(raw).digest("hex");
      cache.set(file, {body: compress ? gzipSync(raw, {level: 6}) : raw, sha256: sha(raw), gitBlob,
        type: types[ext] || "application/octet-stream", encoding: compress ? "gzip" : "identity"});
    }
    const asset = cache.get(file);
    res.writeHead(200, {"Cache-Control": "no-store", "Content-Type": asset.type,
      "Content-Length": asset.body.length, "Content-Encoding": asset.encoding}).end(asset.body);
  });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  return {url: "http://127.0.0.1:" + server.address().port + prefix,
    select: dir => { root = path.resolve(dir); },
    identify: pathname => {
      const asset = cache.get(path.resolve(root, pathname.slice(prefix.length)));
      assert.ok(asset, "unidentified asset " + pathname);
      return {path: pathname, encoding: asset.encoding, bytes: asset.body.length, sha256: asset.sha256,
        git_blob: asset.gitBlob};
    },
    close: () => new Promise(resolve => server.close(resolve))};
}

// Installed before application scripts. MutationObserver sees the published DOM
// at the end of the task that made the result usable; it does not wait for paint.
function observe(config) {
  performance.setResourceTimingBufferSize(4000);
  const marks = window.__recordBenchmark = {};
  const observer = new MutationObserver(() => {
    const first = document.querySelector(config.rowsSelector);
    if (!first) return;
    if (marks.firstResult === undefined && (first.matches("a[href]") || first.querySelector("a[href]"))) {
      marks.firstResult = performance.now();
    }
    const ready = document.querySelector(config.readySelector);
    const count = document.querySelector(config.statusSelector)?.textContent.match(new RegExp(config.countPattern))?.[1];
    const correctInitialCount = config.expectedInitialMatches === undefined ||
      (count !== undefined && Number(count.replaceAll(",", "")) === config.expectedInitialMatches);
    if (ready && ready.getClientRects().length && !ready.disabled && correctInitialCount &&
        document.querySelectorAll(config.rowsSelector).length >= config.minReadyRows) {
      marks.ready = performance.now();
    }
    if (marks.firstResult !== undefined && marks.ready !== undefined) observer.disconnect();
  });
  observer.observe(document, {subtree: true, childList: true, attributes: true, characterData: true});
}

async function runQuery({config, query}) {
  const input = document.querySelector(config.querySelector);
  const matches = new RegExp(config.countPattern);
  const expectedRows = Math.min(query.expected, config.minReadyRows);
  if (!query.firstLinkIncludes) throw Error("Missing expected first record link: " + query.value);
  const anchors = row => row.matches("a[href]") ? [row] : [...row.querySelectorAll("a[href]")];
  const observedBatch = () => {
    const summary = document.querySelector(config.statusSelector)?.textContent || "";
    const number = summary.match(matches)?.[1];
    if (number === undefined || Number(number.replaceAll(",", "")) !== query.expected) return null;
    const rows = [...document.querySelectorAll(config.rowsSelector)];
    if (rows.length !== expectedRows || !rows.every(row => row.getClientRects().length && anchors(row).length)) return null;
    if (query.firstIncludes && !rows[0].textContent.includes(query.firstIncludes)) return null;
    for (const a of anchors(rows[0])) {
      const url = new URL(a.href, location.href);
      const target = url.pathname + url.search + url.hash;
      if (decodeURIComponent(target).endsWith(decodeURIComponent(query.firstLinkIncludes))) {
        return {renderedRows: rows.length, firstHref: target};
      }
    }
    return null;
  };
  if (observedBatch()) throw Error("Query outcome already present before dispatch: " + query.value);
  const started = performance.now();
  input.value = query.value;
  input.dispatchEvent(new Event(config.inputEvent || "input", {bubbles: true}));
  let batch;
  while (!(batch = observedBatch())) {
    if (performance.now() - started > 45000) throw Error("Expected full batch and first link not reached: " + query.value);
    await new Promise(requestAnimationFrame);
  }
  const matched = performance.now();
  await new Promise(requestAnimationFrame);
  return {value: query.value, matched: query.expected, ...batch, toMatchingDOM: matched - started,
    toNextFrame: performance.now() - started};
}

async function trial(browser, server, config, root) {
  server.select(root);
  const context = await browser.newContext({viewport: {width: 1280, height: 850}, serviceWorkers: "block"});
  try {
    const origin = new URL(server.url).origin;
    await context.route("**/*", route => new URL(route.request().url()).origin === origin
      ? route.continue() : route.abort());
    const page = await context.newPage();
    const failures = [];
    page.on("pageerror", error => failures.push(String(error)));
    page.on("response", response => { if (response.status() >= 400) failures.push(response.url()); });
    await page.addInitScript(observe, config);
    await page.goto(server.url + config.entry, {waitUntil: "domcontentloaded", timeout: 120000});
    await page.waitForFunction(() => Number.isFinite(window.__recordBenchmark?.ready) &&
      Number.isFinite(window.__recordBenchmark?.firstResult), null, {timeout: 120000});
    const timings = await page.evaluate(() => {
      const nav = performance.getEntriesByType("navigation")[0];
      const entries = [nav, ...performance.getEntriesByType("resource")].filter(entry =>
        new URL(entry.name).origin === location.origin && entry.encodedBodySize > 0);
      return Object.fromEntries(Object.entries(window.__recordBenchmark).map(([name, ms]) => [name, {
        ms, bodies: entries.filter(entry => entry === nav || (entry.responseEnd > 0 && entry.responseEnd <= ms))
          .map(entry => ({path: new URL(entry.name).pathname, bytes: entry.encodedBodySize})),
      }]));
    });
    const resources = new Map();
    for (const milestone of Object.values(timings)) {
      milestone.ms = round(milestone.ms);
      milestone.bytes = 0;
      for (const body of milestone.bodies) {
        const file = server.identify(body.path);
        assert.equal(file.bytes, body.bytes, "Chrome and server payload bytes: " + body.path);
        resources.set(body.path, file);
        milestone.bytes += body.bytes;
      }
      milestone.bodies = milestone.bodies.map(body => body.path);
      assert.ok(milestone.bytes > 0);
    }
    const queries = [];
    if (config.expectedReadyFiles) {
      const {pattern, count} = config.expectedReadyFiles;
      const files = timings.ready.bodies.filter(file => new RegExp(pattern).test(file));
      assert.equal(new Set(files).size, count, "Missing native listings at readiness");
    }
    for (const query of config.queries) {
      const result = await page.evaluate(runQuery, {config, query});
      queries.push({...result, toMatchingDOM: round(result.toMatchingDOM), toNextFrame: round(result.toNextFrame)});
    }
    assert.deepEqual(failures, []);
    return {timings, queries, resources: Array.from(resources.values())};
  } finally { await context.close(); }
}

async function main() {
  const names = ["adapter", "baseline", "candidate", "baseline-ref", "candidate-ref", "runs", "out", "canary"];
  const args = parseArgs({options: Object.fromEntries(names.map(key => [key, {type: "string"}]))}).values;
  const config = adapters[args.adapter];
  const runs = Number(args.runs || 5);
  if (!config || !args.out || !args.baseline || !args.candidate || !Number.isInteger(runs) || runs < 1 ||
      runs > 20 || (args.canary && !["baseline", "candidate"].includes(args.canary)) ||
      ![args["baseline-ref"], args["candidate-ref"]].every(ref => /^[0-9a-f]{40}$/.test(ref || ""))) {
    throw Error("Supply --adapter, --baseline, --candidate, full --baseline-ref/--candidate-ref, --out, optional --runs 1–20 or --canary baseline|candidate");
  }
  const server = await serve(config.prefix);
  const browser = await chromium.launch({executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || undefined});
  try {
    const records = [], resources = {baseline: {}, candidate: {}};
    const variants = ["baseline", "candidate"];
    // Prime server-side file reads and compression. Each measured Chromium context
    // below is new. Running one variant in canary mode still exercises every query.
    if (!args.canary) for (const variant of variants) await trial(browser, server, config, args[variant]);
    const rounds = args.canary ? 1 : runs;
    for (let round = 0; round < rounds; round++) {
      const order = args.canary ? [args.canary] : (round % 2 ? [...variants].reverse() : variants);
      for (const variant of order) {
        const run = await trial(browser, server, config, args[variant]);
        for (const asset of run.resources) resources[variant][asset.path] = asset;
        records.push({round: round + 1, variant, ...run.timings, queries: run.queries});
      }
    }
    for (const variant of (args.canary ? [args.canary] : variants)) {
      const dir = path.resolve(args[variant]);
      if (!config.gitTracked) {
        require("./verify_record_content_proteintraits.cjs")({root: dir, variant, config,
          revision: args[variant + "-ref"], resources: Object.values(resources[variant])});
        continue;
      }
      const git = (...parameters) => execFileSync("git", ["-C", dir, ...parameters], {encoding: "utf8"}).trim();
      const repo = git("rev-parse", "--show-toplevel");
      for (const asset of Object.values(resources[variant])) {
        const relative = path.relative(repo, path.resolve(dir, asset.path.slice(config.prefix.length)));
        assert.equal(asset.git_blob, git("rev-parse", args[variant + "-ref"] + ":" + relative),
          "Served asset differs from the pinned commit: " + asset.path);
      }
    }
    const result = {measured_at: new Date().toISOString(), adapter: args.adapter, canary: args.canary || null,
      scope: config.scope, route: config.prefix + config.entry,
      refs: {baseline: args["baseline-ref"], candidate: args["candidate-ref"]},
      provenance: config.provenance || "Served resource buffers were checked against the immutable Git blobs.",
      browser: browser.version(), playwright: require((process.env.PLAYWRIGHT_MODULE || "playwright") + "/package.json").version,
      node: process.version,
      os: [os.platform(), os.release(), os.arch()].join(" "), viewport: [1280, 850],
      method: {repetitions_per_variant: rounds, cache: "Fresh Chromium context per trial, no-store, service worker disabled. Paired batches prewarm server assets and alternate order.",
        compression: "Same loopback HTTP server, gzip level 6 for text and identity for previously compressed files.",
        firstResult: "First linked result in the DOM, including static HTML. Times are ms from navigationStart.",
        ready: "Visible native interactive controls and first result batch. Timings end at a DOM mutation checkpoint, before guaranteed paint.",
        bytes: "Encoded HTTP body sizes for the entire HTML shell plus same-origin resource responses complete by the milestone. Excludes headers, partial subresources, TLS and external traffic.",
        query: "Native input event to the expected cohort count, fully mounted linked first batch and expected first record URL. Async updates are polled at animation-frame resolution. Timings in milliseconds."},
      resources, trials: records};
    fs.mkdirSync(path.dirname(args.out), {recursive: true});
    fs.writeFileSync(args.out, JSON.stringify(result, null, 2) + "\n");
    assert.equal(JSON.parse(fs.readFileSync(args.out)).trials.length, records.length);
    console.log(args.out, records.length, "trials", records.map(row => row.ready.bytes).join(","));
  } finally { await browser.close(); await server.close(); }
}
module.exports = {runQuery};
if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 1; });
