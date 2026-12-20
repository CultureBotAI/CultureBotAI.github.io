// X-Mech site audit, 2026-12-20. Human-readable judgments from the
// observed public browser tests. Consumed by web_audit_20261220_judge.cjs.
// Y present, p partial, N missing, - inapplicable. Optional evidence path follows |.
module.exports={
 CofactorMech:{
   search:'YBoth CofactorMech:biotin and biotin found the same single record.',
   sorting:'NThe fixed name listing provides no sort selector or sortable headers.',
   shareable_state:'YThe address records both the coenzyme category and the search term. Reload restored both selections.|?category=COENZYME&q=a',
   full_catalogue:'YThe complete catalogue lists 122 records, each with a record link.',
   term_links:'pBiotin links its ChEBI identity evidence. Some identifiers in its relation tables are plain text.',
   review_status:'NVerification labels belong to the relationships. The sampled record has no overall review status.',
   curation_history:'YThe biotin page shows dated curation provenance and links to its source history.',
   domain_view:'YBiotin has an SVG mechanism diagram with linked node definitions and relationship evidence.|records/biotin/index.html#causal-graphs',
   causal_diagrams:'YThe biotin diagram links five node and edge targets. The second sampled cofactor diagram links three.|records/biotin/index.html#causal-graphs',
   shared_map:'-The catalogue offers a cofactor tree and individual diagrams, with no corpus map.|./',
   cross_mech_links:'YBiotin links specific ingredient, protein-trait and pathway files at pinned revisions.',
   corpus_stats:'YThe catalogue reports 122 cofactors. Categories overlap and include 30 coenzymes.',
   downloads:'pThe biotin record links its own YAML. The corpus manifest lists the separate files without a bulk record archive.',
   license:'YThe catalogue and biotin footers identify CC BY 4.0 data, CC0 code and schemas, and upstream attribution requirements.|./',
   build_provenance:'YThe footer shows the corpus and schema digests and the deployed repository revision.|./',
   theme_toggle:'NThe listing and sampled record offer no light or dark switch.',
   load_failure:'-The listing and biotin detail use embedded data. Blocking fetch and XHR intercepted no data requests on those pages.'
 },
 AIMech:{
   search:'YThe concept identifier AIMech:KernelPCA gives one match. Adam gives 131 across the 1,932 concepts.',
   full_catalogue:'YThe initial listing exposes all 1,932 concepts with individual links and content indicators.',
   term_links:'YThe sampled curated and imported pages show linked ontology mappings or labelled class relationships.',
   curation_history:'pCurated entries list authoring details and timestamps. The sampled pages lack a chronological list of changes.',
   domain_view:'YThe graph and text map both render. The map reports 1,259 concepts out of 1,932.|pages/map.html',
   causal_diagrams:'-These pages depict relationships among AI concepts. Biological causal mechanisms are outside this catalogue’s stated scope.|pages/index.html',
   cross_mech_links:'NSampled record navigation points to site directories and searches. It did not identify specific related records in other Mechs.',
   corpus_stats:'YThe catalogue comprises 1,490 curated entries and 442 imported concepts.',
   downloads:'pThe linked concept index and map data provide summaries and coordinates. Individual pages link their own record files.',
   evidence:'YThe sampled curated entries link claims to their primary sources and evidence descriptions.',
   license:'pThe footer lists both CC BY 4.0 and BSD-3-Clause for data without explaining how they apply to each part of the catalogue.',
   build_provenance:'YThe footer identifies a dated snapshot and corpus digest.',
   load_failure:'-No data requests were intercepted when fetch and XHR were blocked on the sampled browser, detail, graph and map pages.'
 },
};


Object.assign(module.exports,{
 CellStructureMech:{
   search:'YGO:0097589 and MitoStore each returned one record in the full catalogue.',
   full_catalogue:'YThe unfiltered catalogue exposed all 1,022 structures. The sampled record and tree destination opened successfully.',
   term_links:'YStructure pages link labelled GO identities and related terms to ontology resolvers.',
   domain_view:'YThe sampled structure renders a labelled mechanism table. Linked map pages provide a structure projection and a sequence view.|pages/sequence-map.html',
   causal_diagrams:'NThe sampled archaellum page lists mechanism nodes and edges in tables. It did not render a directed diagram.',
   cross_mech_links:'YThe S-layer record links the corresponding trait in TraitMech.',
   corpus_stats:'YThe site describes 1,022 structures and the full catalogue displays that total.',
   downloads:'YThe site links the complete corpus JSON separately from its catalogue index.',
   build_provenance:'YGenerated footers supply a dated corpus snapshot and digest.',
   load_failure:'YBlocking embedding requests produced an explicit failure message on the embedding map. The main catalogue retained its records.|pages/embedding-map.html'
 },
 CommunityMech:{
   search:'pThe full ANME-SRB community name found one result, but CommunityMech:000134 returned none.',
   full_catalogue:'YThe catalogue exposes 512 community entries with record links and content strips.',
   term_links:'YThe sampled communities link labelled organism and environmental terms to external authorities.',
   review_status:'NThe sample pages show ecological properties and claim evidence without an overall record review label.',
   curation_history:'NSampled community records show references and source details without a dated list of curator changes.',
   domain_view:'YThe sampled record pages include directed community interaction networks. The separate text map reports 458 communities.|text_map.html',
   causal_diagrams:'YThe yogurt starter page shows two directed downstream interactions alongside the supporting descriptions and references. Only selected communities have this view.',
   cross_mech_links:'pThe Copper Biomining page links a working CultureMech recipe. Its TaxonMech link for NCBITaxon:920 returned HTTP 404.',
   corpus_stats:'YThe landing page and catalogue report 512 communities.',
   downloads:'pThe landing links community summaries as JSON and TSV. Complete interaction evidence is on the individual pages.',
   license:'pThe footer gives BSD-3-Clause without distinguishing the project’s data licence from the code licence.',
   schema_docs:'YThe linked schema page documents the community data model and its fields.|schema.html',
   build_provenance:'NProvenance identifies the source directory and schema without a dated build or repository revision.',
   theme_toggle:'pDark persisted on the catalogue and community details, while the text and sequence maps kept a light background.',
   load_failure:'-No data requests were intercepted when fetch and XHR were blocked on the tested listing, record and map pages.'
 },
 CMMMech:{
   search:'YCHEBI:27638 returned one record and Cobalt returned 24 matches among 713 materials.',
   full_catalogue:'YThe unfiltered listing displayed all 713 materials with individual links and content strips.',
   term_links:'YMaterial identities and related terms carry readable names with external resolver links.',
   review_status:'NThe sampled materials identify their kind and criticality without an overall record review status.',
   domain_view:'YThe material catalogue links a mechanism network and a separate embedding map. The akaganeite record has its own directed diagram.',
   causal_diagrams:'YThe akaganeite diagram links nine node and relationship targets to their definitions and supporting evidence. This view is available on selected materials.|pages/materials/akaganeite.html',
   cross_mech_links:'NThe sampled pages offer navigation to sibling sites without identifying specific related records.',
   corpus_stats:'YThe site reports 713 materials. The record-kind filter returned 66 elements.',
   downloads:'pThe linked JSON index contains catalogue summaries. Detailed mechanism evidence remains in the source records.',
   build_provenance:'YThe generated pages identify the date of the latest curation and a corpus digest.',
   load_failure:'-The tested listing, record, graph and map pages used no fetch or XHR data requests during the blocking test.'
 },
 HabitatMech:{
   search:'pENVO:03000033 returned one record and marine sediment returned three. Large filtered lists showed 200 rows, including a selection with 1,046 matches.',
   full_catalogue:'YEight category listings provide access to the 3,220 habitats beyond the limit on search results.',
   term_links:'pMarine sediment links its ENVO identity. The sampled mechanism sections mix resolver links with plain identifiers.',
   review_status:'YRecords expose curation status. The site lists 1,418 REVIEWED entries and distinguishes workflow status from human review.',
   evidence:'pThe sampled habitat page shows identifiers for citations without corresponding PubMed or DOI anchors.',
   domain_view:'YThe text map reports coverage of all 3,220 habitats. Agricultural soil shows a separate directed graph.',
   causal_diagrams:'YThe agricultural soil page renders a series of arrows between labelled nodes with supporting PMID references.',
   shared_map:'YThe shared text map loaded its index and point data. A sampled record link returned the full habitat page.|pages/text-map/',
   cross_mech_links:'pThe associated taxa section identifies specific taxa but links TaxonMech searches instead of individual taxon records.',
   corpus_stats:'YThe landing shows 3,220 habitats, 2,067 ontology-grounded and 1,418 with REVIEWED status.',
   downloads:'pThe category indexes and semantic map data contain compact records or coordinates. They omit full habitat details.',
   license:'pThe core templates identify the data and code licences. The standalone map source omits them.',
   build_provenance:'pUpstream dates and map metadata are available. The catalogue has no complete dated site revision.',
   theme_toggle:'pThe core pages share a theme control. The standalone map source uses a separate presentation without that control.',
   load_failure:'YWhen data requests fail, the text map reports a fetch error and the browser offers a retry for unavailable category indexes.'
 }
});

Object.assign(module.exports,{
 DUFMech:{
   search:'YPF04149 and Domain of unknown function (DUF397) each returned a single family.',
   full_catalogue:'YThe paginated listing and downloadable index cover the 8,296 family catalogue.',
   term_links:'YFamily pages label and link Pfam and InterPro identifiers.',
   review_status:'YFamily headers separate curation, seed and characterization status.',
   evidence:'YThe PF04149 record links cited sources in its description and evidence sections.',
   domain_view:'YFamily views include functional evidence and domain context. The separate text and protein maps offer corpus projections.',
   causal_diagrams:'YPF01207 renders two directed diagrams with their relationship and evidence details. This pilot covers only selected families.',
   cross_mech_links:'YThe sampled families link related ProteinTraitsMech records.',
   corpus_stats:'YThe landing reports 8,296 families and breaks out structure and integrated-entry counts.',
   downloads:'YThe landing links the complete family index with metadata and provenance, alongside individual family downloads.',
   schema_docs:'YThe linked schema guide describes family records and their evidence.|schema.html',
   build_provenance:'YThe generated footer identifies both the site build and corpus source.',
   load_failure:'YA blocked index request displayed an unavailable-search message and preserved the static catalogue. Both maps offered Retry when loading failed.'
 },
 AntibioticMech:{
   search:'pCHEBI:2637 and rifampicin each found one compound. Larger filtered searches show only the first 500 results.',
   full_catalogue:'YThe class listings provide paginated access to the catalogue beyond the 500-result search limit.',
   term_links:'pThe sampled records link compound identifiers but also show unresolved identifiers without readable labels.',
   domain_view:'YThe chemical structure map and associated text and sequence views load. The chemical map provides a view of the 3,125 compounds.',
   causal_diagrams:'NThe sampled compound pages show mechanism information in text or tables. No directed diagram appeared in those records.',
   cross_mech_links:'YThe D-cycloserine record links directly to the related WP5060 pathway in PathwayMech.',
   corpus_stats:'YThe site lists 3,125 compounds. Search and the map retain that total.',
   downloads:'pThe linked search and map downloads contain compound indexes or projections. Full details remain in individual records.',
   load_failure:'pThe blocked search index and chemical map show explicit failures. The sequence view can replace its warning with empty results after a query.'
 }
});

Object.assign(module.exports,{
 NaturalProductMech:{
   search:'YCHEBI:338412 and marneral each returned a single matching compound.',
   full_catalogue:'YThe browser shows all 3,136 compounds with links and individual content indicators.',
   term_links:'pThe sampled producer and biosynthetic sections show several unlinked taxonomy and sequence identifiers.',
   evidence:'pThe sampled anisomycin page displays literature identifiers as text. The detail has no PubMed or DOI anchors.',
   curation_history:'NSampled compounds link provenance and source history without displaying an attributed chronology of curation actions.',
   domain_view:'YThe compound collection provides a chemical map alongside text and protein projections.',
   causal_diagrams:'YThe beta-carotene page renders two directed mechanism diagrams alongside their evidence tables. These graphs cover one selected compound.',
   cross_mech_links:'YAnisomycin links the matching AntibioticMech compound by chemical identifier.',
   corpus_stats:'YThe catalogue reports 3,136 compounds. The alkaloid selection returns 512.',
   downloads:'pThe linked chemistry and map files cover selected attributes and projections. They omit complete record evidence.',
   load_failure:'pThe maps initially report failed requests. A search in the failed sequence view can replace the error with a zero-result count.|pages/sequence-map.html'
 }
});

Object.assign(module.exports,{
 CultureMech:{
   search:'YThe CultureMech:000252 query returned one record and Halophilic medium returned four recipes.',
   sorting:'NThe normalized recipe listing exposes filters but no sort selector or sortable column headings.',
   full_catalogue:'pThe main browser covers all 15,915 normalized recipes. The separate 6,325 merged recipes use a different index outside the landing navigation.',
   term_links:'pSampled recipe components have labelled resolver links, but recipe 000252 explicitly marks its source link unavailable.',
   evidence:'pFormal citations have links in the sampled recipes. Additional source references in notes appear as plain text.',
   review_status:'NSampled normalized recipes show provenance without an overall workflow status.',
   source_link:'pSampled recipes name source paths and link the repository without a direct link to each corresponding file.',
   domain_view:'YThe app offers recipe, ingredient and text projections. Each map has its own data scope.',
   causal_diagrams:'NThe sampled recipes show composition, provenance and growth information without a directed causal diagram.',
   cross_mech_links:'YRecipe 015438 links a specific CommunityMech source record.',
   corpus_stats:'YThe landing distinguishes canonical media from normalized recipes. The normalized catalogue displays 15,915 entries.',
   downloads:'pThe catalogue provides normalized recipe index downloads. These omit full record contents.',
   schema_docs:'YThe linked guide documents recipe and evidence classes and their fields.|app/schema.html',
   license:'pCore pages identify the BSD code licence without clearly distinguishing project-authored data terms.',
   build_provenance:'NThe sampled pages identify record sources and generators without a dated project build or commit.',
   theme_toggle:'pThe dark setting carried to recipes and maps. The separate growth report kept a light background.',
   load_failure:'YBlocking recipe data displayed a catalogue error and a Retry action in the browser.|app/browser.html'
 }
});
Object.assign(module.exports,{
 MediaIngredientMech:{
   search:'YUNMAPPED_0196 and table salt each find one ingredient. An unmatched query clears the results.',
   full_catalogue:'YThe browser and the record index show all 2,956 ingredients.',
   term_links:'YThe sampled ingredient pages link ontology identifiers beside readable names and provide permanent record IDs.',
   evidence:'pThe GYPS record links publications, but the material component citation for Bergey DOI 10.1002/9781118960608.gbm00618 remains plain text.',
   review_status:'YThe browser and individual records distinguish mapping status and quality. The catalogue counts 2,611 mapped ingredients.',
   source_link:'pThe ingredient footer names the individual YAML path without a direct link to its source.',
   domain_view:'YThe text map shows 2,872 ingredients and the knowledge graph projection shows 2,337.',
   causal_diagrams:'NThe ingredient pages show composition and related records. The plotted ingredient relationships do not encode a directed record mechanism.',
   cross_mech_links:'YGYPS links directly to normalized recipe 002799 in CultureMech.',
   corpus_stats:'YThe homepage and browser agree on 2,956 ingredients, including 2,611 mapped and 262 unmapped.',
   downloads:'pThe catalogue downloads provide summary fields. Component evidence and history remain on individual records.',
   schema_docs:'YThe rendered schema index includes IngredientRecord and links to field and enumeration definitions.',
   license:'pIndividual records identify CC BY 4.0 data and BSD-3-Clause code. The maps and schema omit these notices.',
   build_provenance:'YThe records include UTC generation times on 16 December 2026, source paths and a build manifest.',
   load_failure:'YBlocking the catalogue request marks the totals unavailable. The knowledge graph projection shows a load error and a retry button.'
 },
 TraitMech:{
   search:'YThe public ontology identifier found one entry, the text query found 14, and the unmatched query returned zero.',
   full_catalogue:'YThe browser lists 1,162 of 1,162 traits. The site also provides a full-record download.',
   term_links:'pThe ontology cross-reference section links identifiers but does not label each linked term.',
   domain_view:'YThe text map shows 1,130 traits. The sequence map shows 156 related proteins. Both sampled trait pages render directed diagrams.',
   causal_diagrams:'YThe two sampled public metabolism records show diagrams with nine and sixteen directed edges respectively, alongside linked evidence.',
   cross_mech_links:'YThe sampled pathway context links to a specific PathwayMech record with its organism scope and source revision.',
   corpus_stats:'YThe catalogue and landing report 1,162 records. The text map covers 1,130 of them.',
   downloads:'YThe catalogue links a JSON export of complete trait records including evidence and history.',
   license:'pThe main pages identify CC BY 4.0 data and BSD-3-Clause code. The separate discussions index omits the statements.',
   build_provenance:'YThe site footer names a dated trait corpus and ontology release.',
   shareable_state:'YThe browser updates the URL with selected filters. Reloading the sampled search restored its query and 14 results.',
   load_failure:'YAll three tested map routes report unavailable data and offer a retry after a blocked request.'
 },
 ProteinTraitsMech:{
   search:'Ycd05137 found one record. The query homogentisate 1,2-dioxygenase found 16 and retained them on reload.',
   full_catalogue:'YAll 429,421 entries are indexed. The evidence filter splits them into 78,875 with references and 350,546 without.',
   term_links:'pThe browser links labeled terms. The sampled ECOD record lacks a source-entry resolver.',
   responsive:'pAt a 390-pixel viewport, expanding all 63 browser categories widens the document to 400 pixels. The sampled record and maps fit.',
   review_status:'YRecord details display workflow status alongside the classification. MCSA:1 is marked REVIEWED.',
   curation_history:'YThe causal graph history for MCSA:1 includes the dated event, action and change summary.|browse.html#record=MCSA%3A1',
   domain_view:'YThe text map plots 344,797 of 429,421 records. The protein and sequence views show 68,657 and 12,705 proteins.',
   causal_diagrams:'YMCSA:1 renders 21 directed edges and provides record evidence links. Diagrams apply to selected records.',
   cross_mech_links:'NSampled record pages link internal records and external databases. The suite link goes to the directory.',
   corpus_stats:'YThe landing page gives a breakdown by axis and the same 429,421 total as the browser.',
   downloads:'pCatalogue shards provide listing fields. Full details load by record and map exports cover plotted subsets.',
   schema_docs:'YThe schema guide explains ProteinTraitRecord, field groups and enumerations and links the source.',
   license:'pCore pages state the terms for data and code. The SLC10 pilot omits these notices.',
   theme_toggle:'pThe landing page switch left its background unchanged. The SLC10 pilot does not share the browser theme.',
   build_provenance:'pThe site gives upstream versions and map coverage but omits a date or revision for the published site build.',
   load_failure:'YFailed catalogue and map requests both produce explicit errors with retry controls.'
 }
});
Object.assign(module.exports,{
 PathwayMech:{
   search:'YMetaCyc:PWY-6543 matched one pathway and trehalose matched three. Reload restored the three matches.',
   full_catalogue:'YBrowse initially displays 330 of 330 pathways. Clearing the filters restores the 330 results.',
   term_links:'pOrganism names link to taxon identifiers. The component and edge tables retain some plain identifiers for chemicals, proteins and reactions.',
   review_status:'NBoth sampled pages show pathway type and dated curation history but omit overall record review status.',
   domain_view:'YThe text map covers 270 of 330 pathways. The sequence map distinguishes 216 pathway centroids from 994 protein points.',
   causal_diagrams:'YThe two pathway networks contain 17 and 18 directed edges. The links target the corresponding components and mechanism evidence.',
   shared_map:'YThe shared viewer loaded pathway texts, pathway centroids and proteins. A record link in each mode returned a full pathway page.|pages/map.html',
   cross_mech_links:'NThe sampled MetaCyc and GO records link sources and external databases without a link to a specific sibling record.',
   corpus_stats:'YThe catalogue shows 330 pathways. The text and sequence maps separately report their coverage.',
   downloads:'YThe landing page links the complete pathway index and KGX node and edge downloads.',
   license:'pThe homepage identifies CC BY 4.0 data and upstream terms. It omits the code licence.',
   theme_toggle:'pThe dark preference persists across pages. Under a light system preference the body retains a light background.',
   load_failure:'YThe text, centroid and protein views each display a map unavailable error when their data request fails.|pages/map.html'
 },
 TaxonMech:{
   search:'YNCBITaxon:2173 returned 32 rows. Methanobrevibacter smithii returned 26, including after reload.',
   full_catalogue:'YThe index makes 626,048 records available across 3,131 browser pages.',
   term_links:'YThe sampled records link labeled lineage terms, nomenclature and taxonomy mappings.',
   shareable_state:'YReloading restored the query and, in a separate test, all three domain, rank and source filters.|pages/browse.html?domain=BACTERIA&rank=SPECIES&source=NCBITAXON',
   domain_view:'YThe map displays 31,258 embedded taxa from 626,048 catalogue records. Taxon pages provide lineage and strain information.',
   causal_diagrams:'YThe Escherichia coli page renders a directed lactose transport and catabolism graph with evidence. The other two sampled taxa did not display diagrams.|pages/taxon.html?id=NCBITaxon:562',
   cross_mech_links:'NSampled taxon pages link project and sibling search pages without identifying specific related records.',
   corpus_stats:'YThe landing and browser report 626,048 taxon records. The browser lists 605,695 in Bacteria.',
   downloads:'pThe downloadable compressed index covers the catalogue and detail routes. Full taxon details are separate.',
   load_failure:'YSearch falls back to paginated browsing with an explicit warning. Blocked record and map data also produce visible errors.'
 }
});
