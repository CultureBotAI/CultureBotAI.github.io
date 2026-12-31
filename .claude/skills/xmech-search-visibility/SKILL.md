---
name: xmech-search-visibility
description: Audit and improve SEO and LLM search visibility for X-Mech and native Mech GitHub Pages. Use for crawler access, HTML before JavaScript, canonical URLs, JSON-LD, sitemap and public directory checks, and verification after publishing.
---

# Check X-Mech search visibility

Run from the CultureBotAI.github.io checkout. Use the installed skill's absolute scripts path if the checkout predates the skill. Read the local contributor agreements. Use a new private output folder for each observation. Keep fetched HTML, logs and personal data out of commits.

## Establish coverage

1. Read the pinned public manifest, reviewed site features, project sites, tree directory and recent terms. Compare public membership against current CLAW before claiming completeness. Include the infrastructure and registry projects. Separate sampled occurrences, open questions, project profiles and curated records.
2. Review the plan, run one public site and check the JSON and HTML on disk. Confirm a 200 response, expected page identity, and a nonempty document. Then run the rest with the same options. Example from a checkout containing the skill:

```sh
audit=.claude/skills/xmech-search-visibility/scripts/audit.py
out=.temp/search-before
python3 "$audit" --plan
python3 "$audit" --out "$out" --save-html --only RNATraitsMech
cat "$out"/RNATraitsMech/audit.json
wc -c "$out"/RNATraitsMech/home.html
python3 "$audit" --out "$out" --save-html --skip RNATraitsMech
```

3. For a release check, add `--verify-native` to both runs. It fails on mismatched or duplicate native landing metadata, invalid landing JSON-LD, redirects, noindex and sampled siblings that claim the landing URL. Review `identity_findings` in the JSON. Hub routes use the separate production Jekyll tests. This flag does not check rankings or crawler-specific policy.
4. Inspect each audit.json. Compare requested and final URLs (case matters), status, content identity, one relevant title and heading, static text, ordinary links, description, canonical, Open Graph URL, JSON-LD syntax/types and index controls. Inspect short pages in the browser with scripts disabled. Check map, trees and gaps from the hub. Record samples come from same-project recent URLs only. Inspect missing routes separately. Fragment and query views may return the same HTML. Never count these as verified distinct pages based on HTTP status.
5. Verify the host robots.txt and each declared sitemap, including nested indexes and the shared Mech sitemap. The audit probes conventional locations only. A missing project-level sitemap is fine when a host sitemap covers the URLs. Treat robotparser as a preliminary signal. Manually review agent-specific groups, response headers, noindex and crawl restrictions. The tool checks public retrieval, never actual index status or model citations.

## Improve and verify

- Link real destinations with descriptive anchors. Put project identity, scope, evidence and limitations in readable HTML. Keep canonical, redirects, internal links and sitemap aligned. Exclude redirects, private material and noindex pages. Scope structured data to visible content. Preserve existing access choices, including training policy. Separate OAI-SearchBot from GPTBot. Ask before changing permissions or submitting URLs externally.
- Update the authoritative templates and builders. Reassemble the hub with `python3 scripts/fleet/assemble_page.py`. Keep `_data/mech_discovery.json` consistent with the manifest and live sites. Treat the Markdown guide as optional navigation. Prefer stable links and verifiable sources to keyword repetition.
- Run `python3 -m unittest discover -s tests -p test_search_visibility.py` and repeat with `BUILT_SITE` set to the production Jekyll output. Validate actual Pages artifacts, compare HTML before and after, check JSON parsing, sitemap coverage and duplicate metadata. Scope member changes to verified routes. Never map a record or a tree back to its parent canonical.
- Use the repository PR and issue workflow. Recheck deployed URLs in a fresh output folder after authorized publication. Report a per-project table, scope, dates, unresolved errors and samples separately from live changes. Avoid ranking guarantees.

Consult [Google AI search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide), [canonical URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls), [sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) and [OpenAI bots](https://developers.openai.com/api/docs/bots) for current behaviour.
