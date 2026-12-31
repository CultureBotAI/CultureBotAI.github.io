# X-Mech search visibility review, 30 December 2026

The [directory](https://culturebotai.github.io/mechs/) exposed a title, description, canonical URL and links before JavaScript ran. The map, tree directory and knowledge-gap page also returned HTML. All four inherited the same unrelated FAQ, article metadata and breadcrumb sequence. The theme emitted invalid social account metadata. See [#845](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/845) and [#847](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/847).

The [native site review](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/846) covered all 20 landing pages, 19 tree URLs and the RNA catalogue. Each returned HTTP 200. Every landing page had a title and one main heading. None had a canonical link, an Open Graph URL or a JSON-LD page type. Nine lacked a description. These are observations **before** the linked changes.

| Project | Landing description | Homepage in probed XML sitemaps | Native change |
|---|---|---|---|
| AIMech | Missing | Unconfirmed | [#511](https://github.com/CultureBotAI/AIMech/pull/511) |
| AntibioticMech | Present | Listed under pages/ | [#1404](https://github.com/CultureBotAI/AntibioticMech/pull/1404) |
| AssayMech | Present | Unconfirmed | [#84](https://github.com/CultureBotAI/AssayMech/pull/84) |
| CMMMech | Missing | Unconfirmed | [#1037](https://github.com/CultureBotAI/CMMMech/pull/1037) |
| CellStructureMech | Present | Unconfirmed | [#3170](https://github.com/CultureBotAI/CellStructureMech/pull/3170) |
| CofactorMech | Present | Unconfirmed | [#99](https://github.com/CultureBotAI/CofactorMech/pull/99) |
| CommunityMech | Missing | Unconfirmed | [#3000](https://github.com/CultureBotAI/CommunityMech/pull/3000) |
| CultureMech | Missing | Unconfirmed | [#854](https://github.com/CultureBotAI/CultureMech/pull/854) |
| DUFMech | Missing | Unconfirmed | [#508](https://github.com/CultureBotAI/DUFMech/pull/508) |
| EdgeMech | Present | Unconfirmed | [#1901](https://github.com/CultureBotAI/EdgeMech/pull/1901) |
| GapMech | Present | Omitted from docs sitemap | [#37](https://github.com/CultureBotAI/GapMech/pull/37) |
| HabitatMech | Present | Listed under pages/ | [#2539](https://github.com/CultureBotAI/HabitatMech/pull/2539) |
| MediaIngredientMech | Missing | Unconfirmed | [#2170](https://github.com/CultureBotAI/MediaIngredientMech/pull/2170) |
| NaturalProductMech | Present | Unconfirmed | [#1292](https://github.com/CultureBotAI/NaturalProductMech/pull/1292) |
| PathwayMech | Missing | Unconfirmed | [#1096](https://github.com/CultureBotAI/PathwayMech/pull/1096) |
| ProteinTraitsMech | Missing | Unconfirmed | [#1996](https://github.com/CultureBotAI/proteintraitsmech/pull/1996) |
| RNATraitsMech | Present | Omitted from docs sitemap | [#338](https://github.com/CultureBotAI/RNATraitsMech/pull/338) |
| ScaleupMech | Present | Unconfirmed | [#187](https://github.com/CultureBotAI/ScaleupMech/pull/187) |
| TaxonMech | Present | Unconfirmed | [#307](https://github.com/CultureBotAI/TaxonMech/pull/307) |
| TraitMech | Missing | Unconfirmed | [#2201](https://github.com/CultureBotAI/TraitMech/pull/2201) |

## Scope and method

Use the [search visibility skill](../../../.claude/skills/xmech-search-visibility/SKILL.md) to repeat the audit. The checks read the public host policy, project-root and landing-directory sitemap locations and initial HTML. Unconfirmed means those probes did not establish inclusion. Other sitemap locations and search engine indexes can differ. Ten recent entries had a native URL to sample. A response for a query or fragment can be a shared browser shell. The audit does not establish that every record is individually retrievable.

The proposed hub sitemap covers the 40 verified entry points on the shared Pages host. The JSON directory, optional Markdown guide and ordinary links offer alternate paths to project sites. The native changes scope page metadata to each landing page. Preserve the distinction between sample occurrences, discussions, registry descriptions and curated records. Keep record canonicals separate, including in shared templates.

## Verification and limits

- Build the hub, parse the emitted structured data, directory and sitemaps, then confirm the linked destinations in initial HTML. Check the live deployments again after approval.
- For future record indexing, test stable record URLs and readable evidence without JavaScript before adding record sitemaps. Prioritize fragment and query browsers such as ProteinTraitsMech and TaxonMech. Avoid generating URLs for arbitrary filter combinations.
- The audit measures public retrieval and markup. It cannot measure rankings, traffic, inclusion in an AI answer or training use. No crawler permissions changed and no URLs were submitted. See [Google's search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide) and [OpenAI's separate crawler controls](https://developers.openai.com/api/docs/bots).
