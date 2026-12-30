// Bind ProteinTraitsMech benchmark resources to immutable source and built
// listing bytes (fleet #666, 2026-12-12). The capture command reads a native
// release and Git objects. Verification reads the independently saved contract.
"use strict";
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { createHash } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const sha256 = bytes => createHash("sha256").update(bytes).digest("hex");
const manifestPath = "data/facets.json";
const baseCode = ["browse.html", "browse.css", "browse.js", "facet-counts.js", "shard-selection.js", "theme-toggle.js"];
const sharedCode = ["record-content/record-facets.js", "record-content/record-facets.css"];

function capture(repo, revision, root, variant) {
  const code = variant === "candidate" ? [...baseCode, ...sharedCode] : baseCode;
  const tracked = Object.fromEntries(code.map(file => {
    const blob = execFileSync("git", ["-C", repo, "show", revision + ":docs/" + file]);
    assert.deepEqual(fs.readFileSync(path.join(root, file)), blob, "Published code differs from Git: " + file);
    return [file, sha256(blob)];
  }));
  const raw = fs.readFileSync(path.join(root, manifestPath));
  const manifest = JSON.parse(raw);
  assert.equal(manifest.total, 429421);
  assert.equal(manifest.shards.length, 73);
  const listings = Object.fromEntries(manifest.shards.map(shard => {
    const file = "data/" + shard.file;
    const bytes = fs.readFileSync(path.join(root, file));
    assert.equal(bytes.length, shard.bytes, "Listing size differs from the release manifest: " + file);
    return [file, sha256(bytes)];
  }));
  return { revision, tracked, manifest: sha256(raw), listings };
}

function verify({root, variant, revision, config, resources}) {
  const contract = require("./benchmark_record_content_proteintraits_inputs.json")[variant];
  const declared = config.provenance[variant];
  assert.equal(revision, contract.revision, "Unexpected " + variant + " revision");
  assert.equal(revision, declared.browserCommit, "Adapter revision differs from the frozen contract");
  const expected = { ...contract.tracked, [manifestPath]: contract.manifest };
  for (const [file, hash] of Object.entries(declared.files)) {
    const relative = "data/" + file;
    assert.equal(hash, relative === manifestPath ? contract.manifest : contract.listings[relative],
      "Adapter digest differs from the frozen contract: " + relative);
    expected[relative] = hash;
  }
  if (config.allListings) Object.assign(expected, contract.listings);
  const observed = new Map(resources.map(resource => {
    assert.ok(resource.path.startsWith(config.prefix), "Unexpected resource origin path");
    return [resource.path.slice(config.prefix.length), resource.sha256];
  }));
  assert.deepEqual([...observed.keys()].sort(), Object.keys(expected).sort(), "Served asset set differs");
  for (const [file, hash] of Object.entries(expected)) {
    assert.equal(observed.get(file), hash, "Served bytes differ from pinned release: " + file);
    assert.equal(sha256(fs.readFileSync(path.join(root, file))), hash, "Release file changed: " + file);
  }
}

module.exports = verify;
if (require.main === module) {
  const [mode, repo, revision, root, variant] = process.argv.slice(2);
  assert.ok(mode === "--capture" && ["baseline", "candidate"].includes(variant),
    "Use --capture SOURCE_REPO FULL_REVISION NATIVE_DOCS_DIRECTORY baseline|candidate");
  console.log(JSON.stringify(capture(repo, revision, root, variant), null, 2));
}
