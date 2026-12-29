// 2026-12-20 X-Mech feature PR. Read --observe browser receipts and apply
// the independent review notes below, separate from the primary audit. Output
// one compact JSON per catalogue. Run --plan first and inspect before review.
const fs=require("node:fs");
const path=require("node:path");
const assert=require("node:assert/strict");
const {execFileSync}=require("node:child_process");
const root=path.resolve(__dirname,"../..");
const baseline=JSON.parse(execFileSync("git",["show","039e1672dd4d60f015b0307c4f216e39a7289522:_fleet/data/site_features.json"],{cwd:root}));
const batch=process.env.SKEPTIC_BATCH || new Date().toISOString().slice(0,10).replaceAll("-","");
assert.match(batch,/^\d{8}$/);
const output=path.join(root,"_fleet/reviews/site-features-"+batch+"/skeptic");
const trees=require(path.join(root,"_data/mech_trees.json"));
// Secondary figures read in public statistics panels, checked with
// web_skeptic_20261220_cards.cjs and the interactive browser.
const cards={
  AIMech:"1,932 concepts, including 1,490 curated concepts and 442 imported AIO classes.",
  AntibioticMech:"3,125 compounds with 2,782 ontology groundings. The chemical map covers the same 3,125 structures.",
  CMMMech:"713 materials and commodities, including 500 with mechanisms. The site identifies 609 curated mechanisms.",
  CellStructureMech:"1,022 structures in 13 categories. The landing page reports 873 GO-grounded records.",
  CofactorMech:"The 122 records include 30 coenzymes, 16 metal ions and 81 prosthetic groups. Category counts overlap.",
  CommunityMech:"The home page lists 512 communities in 16 categories.",
  CultureMech:"The landing page separately counts 6,325 merged records and 15,915 normalized recipes in five populated categories. The browser uses the normalized total.",
  DUFMech:"The catalogue lists 8,296 families. The landing page also shows counts of families linked to InterPro and structures.",
  HabitatMech:"3,220 habitat records, 2,067 ontology-grounded, 166 with at least two sources and 1,418 marked REVIEWED.",
  MediaIngredientMech:"The populated browser reports 2,956 ingredients and 2,611 mapped to ontologies.",
  NaturalProductMech:"The 3,136 structures have 3,441 producer claims, 840 supported by organism-specific evidence. The site lists 2,351 records with cited occurrences.",
  PathwayMech:"The landing page reports 330 pathways, 130 taxa and 16,450 mechanistic edges. The stated text-map coverage is 270 of 330.",
  ProteinTraitsMech:"The 429,421 records include 118,338 structure, 147,149 sequence, 392 sequence and structure, 163,527 function and 15 evolution records.",
  TaxonMech:"626,048 taxa, 100,745 distinct listed strains and 20,648 taxa with a type strain.",
  TraitMech:"The landing page reports 97.2% embedding coverage. The catalogue displayed 1,162 trait strips."
};
const decisions={
  ProteinTraitsMech:{
    total:429421,profile:"The evidence filter returned 78,875 records with evidence and 350,546 without. The first page displayed 60 strips. The bookmarked search restored 15 matches.",
    search:"After the data loaded, cd05137 returned one record and the test label returned 16. An unmatched term returned zero.",
    term_links:"~Details link readable terms and identifiers, but the sampled ECOD source lacks an entry resolver.",
    domain_view:"Both text maps show 344,797 of 429,421 records. The protein and sequence views show 68,657 and 12,705 points, respectively.",
    domainURL:"map.html",
    cross_mech_links:"-The sampled details link internal traits and external authorities without links to records in sibling Mechs.",
    downloads:"~The linked catalogue manifest and listing shards cover the corpus. Complete details load separately by record.",
    license:"~Core pages distinguish data and code licences. The linked SLC10 pilot lacks the same notices.",
    build_provenance:"~The project records upstream versions and map coverage without a clear build timestamp or deployment revision.",
    theme_toggle:"~The landing theme button left the background unchanged and the SLC10 pilot uses separate styling.",
    responsive:"~Expanding the 63 category values widened the document to 400 pixels at a viewport width of 390 pixels.",
    load_failure:"Blocking the index showed an explicit failure with Retry. All four map views displayed a loading error when data requests failed.",
    graph:["browse.html#record=MCSA%3A1","The diagram catalogue links seven records. The sampled MCSA record displays a directed diagram alongside supporting evidence."]
  },
  TraitMech:{
    total:1162,profile:"The synonyms selector returned 820 traits with synonyms and 342 without. The bookmarked combination restored 50 results.",
    search:"The public METPO identifier returned one trait and the corresponding term returned 14.",
    term_links:"~Some ontology cross-references link an identifier without a readable term label.",
    domain_view:"The site rendered distinct text, sequence, embedding and graph views.",
    schema_docs:"~Visible schema links point to annotated YAML.",
    license:"~The standard footer states the project data and code licences. The discussion listing omits the notice.",
    responsive:"~The text and sequence maps each measured 553 pixels in a 390-pixel viewport.",
    load_failure:"Each of the four map modes showed an explicit failure when its request was blocked.",
    graph:["traits/metabolism/aerobic_respiration.html","The reviewed trait page displays a directed SVG with seven edges and supporting evidence."],
    shared_map:"-The text, sequence, embedding and graph layouts are site-specific SVG views."
  },
  TaxonMech:{
    total:626048,profile:"The synonym filter returned 138,499 records with synonyms and 487,549 without. The first page displayed 200 strips.",
    search:"NCBITaxon:2173 matched 32 records and Methanobrevibacter smithii matched 26.",
    domain_view:"The map shows the embedded subset of the catalogue. The record view describes taxonomic lineages.",
    cross_mech_links:"-The sample showed generic links to sibling searches and homepages without links to specific sibling records.",
    downloads:"~A downloadable index covers the corpus and points to the individual detail routes. The index omits full records.",
    schema_docs:"~The linked schema is annotated YAML. The sampled navigation lacked a rendered schema reference.",
    build_provenance:"~The source dates and digest do not identify the project build date or release.",
    load_failure:"Blocking data disabled search while preserving static pagination. The blocked map displayed a load error.",
    graph:["taxon.html?id=NCBITaxon:562","The E. coli detail includes a graph of 18 nodes and 48 directed relationships with supporting evidence. The second taxon sampled had no diagram."]
  },
  CultureMech:{
    total:15915, profile:"The identifier selector returned 10,592 recipes with identifiers and 5,323 without.",
    search:"The recipe identifier matched one normalized recipe. Halophilic medium matched four.",
    sorting:"-The main browser offers no record sort selector.",
    full_catalogue:"~The catalogue gives 15,915 normalized recipes. The distinct merged recipe collection is not exposed through the same listing.",
    term_links:"~Many terms resolve, but some medium identifiers remain plain text.",
    evidence:"~DOI links are present alongside unlinked references in notes.",
    review_status:"-The sampled recipe does not state a whole-record review status.",
    source_link:"~The footer names the individual YAML file but does not directly link it.",
    domain_view:"The recipe site displays a text projection and ingredient comparisons.",
    domainURL:"text_map.html",
    cross_mech_links:"A normalized recipe links a particular community record.",
    downloads:"~The JSON index has 15,915 rows with recipe fields and ingredient names. Full compositions and evidence require individual records.",
    license:"~The main footers do not separately explain data rights and code licensing.",
    build_provenance:"-The sampled catalogue and individual recipe did not show their build or revision.",
    theme_toggle:"~The core catalogue supports dark mode, but the linked growth review has independent styling.",
    responsive:"~The media growth report measured 520 pixels in a 390-pixel viewport.",
    responsiveURL:"../pages/media_growth_review.html",
    load_failure:"Blocking the catalogue script displayed an explicit recipe loading failure.",
    graph:["../pages/normalized/000252.html","-The recipe presents composition and properties without a record-level directed causal diagram."]
  },
  MediaIngredientMech:{
    total:2956,profile:"The aliases selector returned 1,902 ingredients with aliases and 1,054 without.",
    search:"The indexed identifier and table salt each located one record.",
    evidence:"~Some literature references are linked. The GYPS component evidence also includes an unlinked DOI.",
    source_link:"~The ingredient page identifies the YAML file in plain text.",
    domain_view:"The ingredient map shows 2,872 entries. The record browser lists 2,956 ingredients.",
    cross_mech_links:"The GYPS page links an individual CultureMech recipe.",
    downloads:"~The JSON and CSV exports cover catalogue fields. Full evidence remains in repository records.",
    license:"~Landing and record pages distinguish data and code rights. The browser does not display the same notice.",
    load_failure:"Blocking the browser data made the unavailable state visible.",
    graph:["records/ingredient/mapped/Nacl.html","-The sampled ingredient documents relationships without a directed causal mechanism diagram."]
  },
  AntibioticMech:{
    total:3125,profile:"The alias selector split 3,125 records into 2,788 with aliases and 337 without.",
    search:"~A ChEBI identifier and rifampicin each matched one record. The antibiotic query reported 553 results and displayed 500 without an available Show more control.",
    term_links:"~The record identifies its terms. Some displayed identifiers lack direct resolver links.",
    domain_view:"The chemical view plots 3,125 compounds. The protein view covers 132 proteins associated with 71 compounds.",
    cross_mech_links:"The D-cycloserine page points to a particular pathway.",
    downloads:"~Downloads provide catalogue indexes or map data without a single linked export of all full records.",
    schema_docs:"~The site links source schema files without rendered class documentation.",
    build_provenance:"~The upstream dates and digest do not identify a dated version of the whole publication.",
    load_failure:"~Blocking the sequence map initially reports failure. Searching then shows zero of zero proteins.",
    failureURL:"sequence-map.html",
    graph:["antibacterial/avibactam.html","-The record presents a causal graph as text or tables without a directed diagram."]
  },
  HabitatMech:{
    total:3220,profile:"The broader habitat field has recorded and missing selectors. Searching marine with the recorded selector restored 191 visible results.",
    search:"The ENVO identifier matched one record and marine sediment matched three. For water, Show more expanded the listing from 200 to 310 results.",
    term_links:"~The ENVO identifier resolves. Associated organism identifiers are displayed with separate search links.",
    evidence:"~The marine sediment record includes DOI and PMID references displayed as plain text.",
    domain_view:"The shared semantic map shows 3,220 of 3,220 records, matching the landing page.",
    cross_mech_links:"~Associated taxa have specific identifiers but the TaxonMech links initiate searches.",
    downloads:"~The linked data include subsets of records and projection data without a complete native record export.",
    schema_docs:"~The published schema link opens the source document.",
    license:"~The shared map identifies data and code rights, but the standalone map source does not carry those notices.",
    build_provenance:"~The footer refers to an upstream extraction date and the map records projection provenance.",
    theme_toggle:"~Core pages support themes but the retained standalone map source uses its own styling.",
    responsive:"~The aquatic macrophyte habitat detail reached 404 pixels in a 390-pixel viewport.",
    load_failure:"Blocking all eight category indexes yielded an explicit unavailable message with Retry. The map separately reports a fetch error.",
    failureURL:"browse.html",
    graph:["habitats/marine-sediment-envo-03000033.html","The marine sediment graph has fourteen directed SVG connections and a supporting evidence section."],
    shared_map:"The shared viewer loads 3,220 habitats. Activating a result link with Enter opened its record."
  },
  NaturalProductMech:{
    total:3136,profile:"The external reference field selected 2,459 records with entries and 677 without.",
    search:"The chemical identifier and the label marneral each matched a single compound.",
    term_links:"~Some terms are accompanied by names and links. Others appear only as plain identifiers.",
    evidence:"~The anisomycin page presents PMID and DOI references as plain text.",
    curation_history:"-The sampled compound pages did not display a chronology of attributed curation events.",
    domain_view:"The chemical map shows 3,136 structures. The sequence map locates 763 proteins from 303 products.",
    cross_mech_links:"Anisomycin provides a link to a particular AntibioticMech structure.",
    downloads:"~The site links map exports without an export of the full compound records.",
    schema_docs:"~The site refers to source schema files.",
    build_provenance:"~A corpus digest is shown alongside upstream dates without a dated build revision.",
    responsive:"~The anisomycin, rebeccamycin and staurosporine pages measured 409, 407 and 415 pixels respectively at 390 pixels.",
    responsiveURL:"alkaloids/anisomycin.html",
    load_failure:"~A blocked sequence request first displays a failure. Entering a search replaces it with zero of zero proteins.",
    failureURL:"sequence-map.html",
    graph:["terpenoids/carotene.html","The carotene page presents two evidence-backed graphs on a single published record. Diagram coverage is limited."]
  },
  CMMMech:{
    total:713,profile:"The criticality field returned 90 materials with a recorded value and 623 without.",
    search:"The cobalt identifier returned one material and the name returned 24.",
    review_status:"-The sampled material has references and history without a single overall review status.",
    domain_view:"The material map shows 602 items. The akaganeite record has a directed mechanism diagram.",
    domainURL:"map.html",
    cross_mech_links:"-The record pages link to other resources and searches, without a corresponding specific sibling record.",
    downloads:"~The index is linked, but the complete source catalogue requires the repository.",
    schema_docs:"~The visible schema link opens LinkML source.",
    responsive:"~Cobalt measured 597 pixels and akaganeite 669 at a 390 pixel viewport.",
    load_failure:"*Blocking data requests on the listing and embedding map intercepted no requests.",
    graph:["materials/akaganeite.html","The akaganeite diagram has four arrows and nine links to supporting entries. All nine local targets exist."]
  },
  CellStructureMech:{
    total:1022,profile:"Synonyms filtered 690 records with entries and 332 without.",
    search:"The GO identifier and the label MitoStore each found one record.",
    domain_view:"A populated SVG text map appears alongside the record browser.",
    cross_mech_links:"The S-layer record links the corresponding trait.",
    schema_docs:"~The schema links lead to source YAML.",
    load_failure:"Blocking the embedding artifacts caused an explicit map load error.",
    graph:["structures/appendage/archaeal_type_flagellum_motor.html","-The motor assembly mechanism is presented as tabular data without a directed diagram."]
  },
  CofactorMech:{
    total:122,profile:"Linked records selected 102 records with links and 20 without.",
    search:"Both the biotin identifier and the name returned the same record.",
    sorting:"-The table has a fixed order and no sorting control.",
    term_links:"~Biotin has labelled identifiers. The grounding text does not link each identifier directly to a resolver.",
    review_status:"-The biotin record has provenance but no overall review status.",
    domain_view:"The biotin page shows a directed diagram with definitions and evidence.",
    cross_mech_links:"Biotin links pinned ingredient, protein trait and pathway files.",
    downloads:"~The record offers its individual YAML file. The manifest inventories files without a bulk record export.",
    schema_docs:"~The LinkML link opens the raw schema.",
    theme_toggle:"-No toggle appeared and changing the system preference left the background unchanged.",
    load_failure:"*The catalogue, tree and sampled records were self-contained in the browser. Blocking data requests intercepted none.",
    graph:["records/biotin/index.html#causal-graphs","Biotin has one SVG, two arrows and five working local endpoints."],
    shared_map:"*The catalogue publishes no corpus map."
  },
  AIMech:{
    total:1932,profile:"Alias filters returned 1,466 records with aliases and 466 without. The profile also identifies inapplicable claims.",
    search:"The KernelPCA identifier returned one record and Adam returned 131.",
    curation_history:"~Concepts identify curators and creation and update dates. These fields do not provide a history of individual changes.",
    domain_view:"The concept map reports 1,259 displayed entries. Adam has an ontology grounding diagram.",
    cross_mech_links:"-The sampled curated records offer sibling navigation, without a direct handoff to a particular sibling record.",
    downloads:"~The linked JSON index contains concept summaries. The displayed map covers a subset.",
    schema_docs:"~The site links raw LinkML schema files.",
    license:"~The footer lists data licences without clearly assigning them to each dataset.",
    build_provenance:"The footer identifies the December 1 project snapshot and its digest.",
    responsive:"~The imported TrainingStrategy page reached 412 pixels in a 390-pixel viewport.",
    load_failure:"*Blocking fetch and XHR intercepted no requests for the populated browser and text map.",
    graph:["curated/Adam.html","*The Adam SVG shows ontology grounding. Biological causal diagrams do not apply to this concept catalogue."]
  },
  PathwayMech:{
    total:330,profile:"All 330 rows have labelled strips. The publications field selected 211 pathways with entries and 119 without. The separate unassessed option was disabled.",
    search:"The MetaCyc identifier returned one record and trehalose returned three.",
    term_links:"~Grounding and evidence are linked in some sections. Other pathway identifiers remain plain text.",
    review_status:"-Sampled pathway records did not show an overall review status.",
    domain_view:"The shared maps load 270 text points and a sequence dataset of 994 proteins with a 216-pathway view.",
    cross_mech_links:"-The pathway records link to outside authorities and repository sources without a direct sibling record.",
    schema_docs:"~The schema is available as source YAML.",
    license:"~The landing page states data rights without the code licence. The listing and record views lack a complete notice.",
    build_provenance:"~Upstream source versions appear without a consistent deployment identifier.",
    theme_toggle:"~The theme attribute persisted on navigation, but the measured light background remained unchanged after selecting dark.",
    load_failure:"Both blocked map indexes displayed a fetch failure and Retry.",
    graph:["records/MetaCyc_PWY-6543.html","The sampled MetaCyc record displays sixteen SVG arrows beside its evidence. All 32 local diagram targets resolved."],
    shared_map:"The text, protein and pathway-centroid views share the CLAW viewer. In each view, activating a result with Enter opened a populated record."
  },
  CommunityMech:{
    total:512,profile:"Associated datasets returned 133 communities with datasets and 379 without.",
    search:"~A known community identifier returned no rows. Searching the marine methane consortium name returned one.",
    review_status:"-The sampled community did not show an overall workflow status.",
    curation_history:"-The community detail did not show a dated, attributed event history.",
    domain_view:"Community pages draw interaction networks. The text map shows 458 communities and the catalogue lists 512.",
    cross_mech_links:"~A recipe record is linked directly, but some other sibling destinations are broad or broken.",
    downloads:"~The JSON index covers 512 communities. It gives a member count without individual members or their interaction evidence.",
    license:"~The reviewed footers state BSD 3-Clause without distinguishing the separate data licence.",
    build_provenance:"-The sampled landing, listing and record pages gave no dated build identifier.",
    theme_toggle:"~The landing and listing retained the dark setting. Some linked pages use their own styling.",
    responsive:"~The schema document measured 1,321 pixels at a viewport of 390 pixels.",
    load_failure:"*Blocking data requests intercepted none on the listing or the text map.",
    graph:["communities/Kombucha_KMC_IMBG1_Fermentation_Community.html#downstream-heading","The kombucha record shows a directed downstream interaction with the supporting descriptions below. This release covers selected records."]
  },
  DUFMech:{
    total:8296,profile:"The citation filter returned 2,035 families with citations and 6,261 without.",
    search:"The Pfam accession and the full DUF397 family name each returned one family.",
    domain_view:"The family records have domain tracks and the catalogue offers an embedding map.",
    cross_mech_links:"Family pages use links to specific protein trait records.",
    downloads:"The site links a JSON export covering all 8,296 families.",
    load_failure:"With the catalogue blocked, the site reported unavailable search and offered static pagination.",
    graph:["families/PF01207.html","A subset of families has diagrams. The four diagrams on PF01207 and PF01940 linked to five local evidence targets. All five resolved."]
  }
};

function render(name) {
  const input=path.join(output,name+".observed.json");
  const data=JSON.parse(fs.readFileSync(input));
  const cfg=decisions[name];
  const old=baseline.mechs[name];
  const t=trees.find(p=>p.name===name).tree;
  const facts=data.checks;
  facts.card={url:name==="MediaIngredientMech"?old.features.search.url:old.site,observed:cards[name]};
  // Same-document anchors can yield no response object. Only retain one
  // observation if a full successful browser load of this same URL exists.
  for(const [href,info] of Object.entries(facts.pages)){
    if(info.error && href.includes("#") && facts.pages[href.split("#")[0]]?.width){
      facts.pages[href]={alreadyLoadedDocument:href.split("#")[0]};
    }
  }
  const followup=path.join(output,name+".extra.json");
  if(fs.existsSync(followup)){
    const evidence=JSON.parse(fs.readFileSync(followup));
    assert.equal(evidence.deployment.id,data.deployment.id);
    facts.additional=evidence.checks;
  }
  const get=k=>old.features[k].url;
  const seek=cfg.graph?new URL(cfg.graph[0],old.site).href:get("record_pages");
  const {listing,tree}=facts;
  assert.equal(tree.status,200);
  assert.ok(listing.initial&&listing.reset&&listing.reloaded);
  for(const option of ["present","missing"]){
    assert.ok(listing[option].content.some(([key,value])=>key===listing.field&&value===option));
  }
  assert.equal(listing.reset.content.length,0);
  assert.equal(listing.reloaded.query.toLowerCase(),listing.combined.query.toLowerCase());
  assert.equal(listing.reloaded.strips,listing.combined.strips);
  assert.deepEqual(listing.reloaded.content,listing.combined.content);
  if(name==="TaxonMech"){
    const domain=facts.additional.domain;
    cfg.shareable_state=domain.value==="BACTERIA" && domain.restored===domain.value
      ?"Both the combined search and the Bacteria domain filter restored their selections after reopening the links."
      :"~The combined search restored, but reopening the domain filter did not restore Bacteria.";
  }
  if(cfg.shared_map&&!cfg.shared_map.startsWith("*")&&!cfg.shared_map.startsWith("-")){
    assert.equal(facts.additional.maps.length,name==="PathwayMech"?3:1);
    for(const mode of facts.additional.maps)assert.equal(mode.status,200);
  }
  const gallery=cfg.total.toLocaleString("en-US");
  function add(key,message,url) {
    const description=typeof cfg[key]==="string"?cfg[key]:message;
    const sign={"~":"partial","-":"missing","*":"not_applicable","?":"unknown"}[description[0]];
    const note=sign?description.slice(1):description;
    data.features[key]={status:sign||"present",note,url:url||get(key)};
  }
  add("search",cfg.search);
  add("facets","The content selector changes the matching results. Clearing the selection restores the unfiltered view.");
  add("result_counts","The page reports the current matching count for positive and unmatched queries.");
  add("sorting","Changing the sort selection reordered the listing.");
  add("shareable_state","Opening the saved URL restored the search and the selected content field.",listing.combined.url);
  add("full_catalogue","The listing covers "+gallery+" entries and has working individual routes.");
  add("record_pages","The sampled record page displayed its details. The tree’s full record link returned HTTP 200.");
  add("term_links","Record terms include readable labels and links to the corresponding identifier resources.");
  add("evidence","The sampled detail links the cited sources alongside its evidence.");
  add("review_status","The record view exposes its recorded curation or review status.");
  add("curation_history","The detail includes dated curation events with attribution and actions.");
  add("source_link","The record view links to the corresponding repository file.");
  add("domain_view",cfg.domain_view,cfg.domainURL?new URL(cfg.domainURL,old.site).href:facts.maps[0]?.url||seek);
  add("cross_mech_links","The sampled record links a named sibling record directly.");
  add("corpus_stats","The site reports a catalogue of "+gallery+" entries.");
  add("category_browse","The tree opens a category subset with individual record links.",tree.subset||t);
  add("suite_nav","The site links back to the X-Mech directory.");
  add("downloads","A linked machine-readable export covers the catalogue.");
  add("schema_docs","The site links rendered schema documentation.");
  add("license","Published notices identify data and code licensing.");
  add("build_provenance","The site provides a dated or versioned view of its own records.");
  add("theme_toggle","The selected theme carries across navigations.");
  add("responsive","The sampled listing, tree and detail pages fit the 390-pixel viewport.",cfg.responsiveURL?new URL(cfg.responsiveURL,old.site).href:undefined);
  add("load_failure",cfg.load_failure,cfg.failureURL?new URL(cfg.failureURL,old.site).href:get("load_failure"));
  add("catalogue_tree","Selecting a category and an entry with the keyboard opened its details and full record.",t);
  add("content_profile",cfg.profile,get("facets"));
  add("causal_diagrams",cfg.graph[1],seek);
  add("shared_map","-The tested corpus map uses its own renderer.",facts.maps[0]?.url||old.site);
  assert.equal(Object.keys(data.features).length,28);
  assert.ok(Object.values(data.features).every(f=>f.note&&f.url.startsWith("https://")));
  return data;
}
for(const name of process.argv.slice(2).filter(e=>!e.startsWith("--"))){
  const result=render(name);
  const fn=path.join(output,name+".json");
  if(!process.argv.includes("--plan"))fs.writeFileSync(fn,JSON.stringify(result,null,2)+"\n");
  console.log(name,Object.keys(result.features).length,result.deployed_revision.slice(0,7));
}
