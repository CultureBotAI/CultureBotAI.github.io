// Exercise positive releases and rejected provenance for #666 (2026-12-12).
// Run with the complete original and candidate native docs directories.
"use strict";
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const verify = require("./verify_record_content_proteintraits.cjs");
const category = require("./benchmark_record_content_proteintraits.cjs");
const global = require("./benchmark_record_content_proteintraits_global.cjs");
const inputs = require("./benchmark_record_content_proteintraits_inputs.json");

const directories = process.argv.slice(2);
assert.equal(directories.length, 2, "Supply the complete baseline and candidate docs directories");
let accepted = 0, rejected = 0;
for (const [index, variant] of ["baseline", "candidate"].entries()) {
  const root = directories[index];
  const contract = inputs[variant];
  for (const adapter of [category, global]) {
    const config = {prefix: "/proteintraitsmech/", ...adapter};
    const listingFiles = adapter.allListings ? Object.keys(contract.listings) :
      ["data/records.STRUCTURE.STRUCT_ARCHITECTURE.json"];
    const paths = [...Object.keys(contract.tracked), "data/facets.json", ...listingFiles];
    const resources = paths.map(file => ({
      path: config.prefix + file,
      sha256: createHash("sha256").update(fs.readFileSync(path.join(root, file))).digest("hex"),
    }));
    const good = {root, variant, config, resources, revision: contract.revision};
    verify(good);
    accepted++;
    assert.throws(() => verify({...good, revision: "0".repeat(40)}), /Unexpected .* revision/);
    assert.throws(() => verify({...good, resources: resources.slice(1)}), /asset set differs/);
    rejected += 2;
    for (const file of ["data/facets.json", listingFiles.at(-1), "browse.js"]) {
      const bad = resources.map(asset => asset.path === config.prefix + file
        ? {...asset, sha256: "0".repeat(64)} : asset);
      assert.throws(() => verify({...good, resources: bad}), /Served bytes differ/);
      rejected++;
    }
  }
}
console.log(accepted + " matched complete inputs; " + rejected + " mismatched revisions, asset sets or digests rejected.");
