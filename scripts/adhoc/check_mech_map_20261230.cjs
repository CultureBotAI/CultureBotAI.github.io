// X-Mech text map, 2026-12-30. Verify a local pilot, CI preview or deployed Pages.
// Input: --pilot SITE, --local SITE (base shell), --nav SITE (local CSS), --preview SITE, or --live, then widths.
// Output: JSON evidence on stdout, screenshots under .temp. No edits to site data.
const {chromium} = require("playwright");
const fs = require("node:fs"), path = require("node:path"), assert = require("node:assert/strict");
const root = path.resolve(__dirname,"../.."), args = process.argv.slice(2), mode = args.shift();
const origin = "https://culturebotai.github.io", pagePath = "/mechs/map/";
assert(["--local","--pilot","--preview","--nav","--live"].includes(mode));
const folder = mode==="--live" ? null : path.resolve(args.shift());
const widths = args.map(Number);
assert(widths.length>0 && widths.every(n=>n>=320 && n<=2000));
const local = mode==="--local" || mode==="--pilot";
const read = file => fs.readFileSync(path.join(root,file),"utf8");
const data = JSON.parse(read("assets/mech-map/index.json"));
const examples = mode==="--pilot" ? "AIMech" : "RNATraitsMech";
const out = path.join(root,".temp/map-browser"+mode);
fs.mkdirSync(out,{recursive:true});
async function check(browser,width) {
  const page=await browser.newPage({viewport:{width,height:900},colorScheme:"light",hasTouch:width===390});
  const errors=[], responses=[];
  page.on("pageerror",e=>errors.push(String(e)));
  page.on("response",r=>{ if (r.url().includes("/assets/mech-map/")) responses.push([r.url(),r.status()]); });
  if (folder) {
    await page.route("**/*", async route=>{
      const url=new URL(route.request().url());
      if (url.origin!==origin) return route.abort();
      const file=url.pathname.endsWith("/") ? url.pathname+"index.html" : url.pathname;
      if (local && url.pathname===pagePath) {
        const shell=fs.readFileSync(path.join(folder,"mechs/index.html"),"utf8");
        const html=read("mech-map.html").replace(/^---[\s\S]*?---\n/,"").replace(/\{\{ '([^']+)' \| relative_url \}\}/g,"$1");
        const body=shell.replace(/(<main[^>]*>)[\s\S]*?<\/main>/,(_,m)=>m+'<div class="wrapper">'+html+"</div></main>");
        return route.fulfill({body,contentType:"text/html"});
      }
      if (!file.startsWith("/assets/") && !file.startsWith("/mechs/")) return route.abort();
      const src=path.join(local && file.startsWith("/assets/mech-map")?root:folder,file);
      if (fs.existsSync(src)) return route.fulfill({path:src});
      return route.abort();
    });
  }
  const fits=async(expected=width)=>assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),expected);
  if (!local) {
    await page.goto(origin+"/mechs/");
    const link=page.locator('nav.fleet-section-nav a[href="/mechs/map/"]');
    await link.locator("svg").waitFor();
    if (mode==="--nav") {
      const css=read("mechs.md").split("/* ---- On-page section links ---- */")[1].split("/* ---- Graph shell ---- */")[0];
      // The generated hub places its navigation rules inside the page body.
      await page.evaluate(content=>{
        const style=document.createElement("style");
        style.textContent=content;
        document.body.append(style);
      },css);
    }
    await page.evaluate(()=>document.fonts.ready);
    for (const w of width===1280 ? [455,600,601,768,1050,1051,width] : [width]) {
      await page.setViewportSize({width:w,height:900});
      await fits(w);
      assert(await page.locator(".fleet-section-nav").evaluate(nav=>{
        const box=nav.getBoundingClientRect(), parent=nav.parentElement.getBoundingClientRect();
        return nav.scrollWidth<=nav.clientWidth+1 && box.left>=parent.left-1 && box.right<=parent.right+1;
      }),"Navigation overflows at "+w+" px");
      const bad=await page.locator(".fleet-section-nav a").evaluateAll(links=>links.flatMap(a=>{
        const label=a.querySelector("span"), text=label.firstChild, r=document.createRange();
        if (a.scrollWidth>a.clientWidth+1) return [label.textContent];
        for (const word of text.data.matchAll(/[A-Za-z]+/g)) {
          r.setStart(text,word.index);
          r.setEnd(text,word.index+word[0].length);
          if (r.getClientRects().length>1) return [label.textContent];
        }
        return [];
      }));
      if (bad.length) {
        console.log(await page.locator(".fleet-section-nav").evaluate(nav=>{
          const a=nav.firstElementChild, s=a.querySelector("span");
          return [getComputedStyle(nav).gridTemplateColumns,getComputedStyle(a).minWidth,
                  getComputedStyle(s).overflowWrap,getComputedStyle(s).wordBreak,a.clientWidth,a.scrollWidth,s.clientWidth];
        }));
        await page.locator(".fleet-section-nav").screenshot({path:path.join(out,"broken-"+w+".png")});
      }
      assert.deepEqual(bad,[],"Broken navigation labels at "+w+" px: "+bad.join(", "));
    }
    await page.locator(".fleet-section-nav").screenshot({path:path.join(out,"nav-"+width+".png")});
    if (mode==="--nav") { await page.close(); return; }
    await link.click();
    await page.waitForURL(origin+pagePath);
  } else await page.goto(origin+pagePath);
  const by=id=>page.locator("#"+id);
  const waitText=(id,text)=>page.waitForFunction(([i,t])=>document.getElementById(i)?.textContent.includes(t),[id,text]);
  await page.locator("#rows button").first().waitFor({timeout:60000});
  await page.evaluate(()=>document.fonts.ready);
  await waitText("point-count",data.count.toLocaleString("en-US"));
  await fits();
  const capture=async name=>{
    await page.evaluate(()=>window.scrollTo({top:0,behavior:"instant"}));
    await page.screenshot({fullPage:true,path:path.join(out,name+"-"+width+".png")});
  };
  await capture("records");
  const painted=()=>page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
  assert((await by("scope").textContent()).includes(data.asOf));
  if (mode!=="--pilot" && width===1280 && Object.keys(data.sources).length>3) {
    // Load both compact URL formats, including the last partial shard. The
    // first page of search results cannot test the end of these ranges.
    for(const [name,group] of Object.entries(data.sources)) {
      await by("catalogue").selectOption(name);
      await waitText("range","of "+group.count.toLocaleString("en-US"));
      await by("points").press("End");
      await page.locator("#details .match").nth(1).waitFor();
      assert((await by("details").innerText()).startsWith(name));
      const href=await page.locator("#details > a").getAttribute("href");
      assert(href.startsWith(group.base || "https://"));
      await fits();
    }
    await page.locator("#map-filters [type=reset]").click();
    await by("map-query").fill("UNCG tetraloop");
    await by("map-query").press("Enter");
    await page.waitForFunction(()=>document.querySelector("#rows")?.textContent.includes("RNATraitsMech"),
                               null,{timeout:180000});
    await page.locator("#map-filters [type=reset]").click();
    console.log("Full catalogue search, plus last record of each of",Object.keys(data.sources).length,"sources");
  }
  if (mode!=="--pilot") {
    await page.locator("#details .match").first().click();
    await page.locator("#details > a").waitFor();
    assert.equal(await page.locator("#details h2").innerText(),data.examples[0].label);
    if (Object.keys(data.sources).length===3 && data.sources.HabitatMech) {
      await by("catalogue").selectOption("HabitatMech");
      await page.locator("#rows button").first().click();
      await page.locator(".match-context a").first().waitFor();
      assert.match(await page.locator(".match-context a").first().getAttribute("href"),/^https:\/\/github.com\/CultureBotAI\//);
      assert((await by("details").innerText()).includes("no schema link"));
    }
  }
  await by("catalogue").selectOption(examples);
  await page.locator("#rows button").first().waitFor();
  const selectedCount=data.sources[examples].count;
  await waitText("range","of "+selectedCount.toLocaleString("en-US"));
  await by("points").focus();
  await by("points").press("Home");
  await page.locator("#details > a").waitFor();
  const url=await page.locator("#details > a").getAttribute("href");
  assert(url.startsWith("https://"));
  if (mode!=="--pilot") {
    assert.match(url,/RNATraitsMech\/records\/records\/.+\.html$/);
    // The selected inventory can outgrow the viewer's twelve-row page (#860).
    const firstPage=Math.min(selectedCount,12);
    await page.locator("#rows button[data-id]").nth(firstPage-1).waitFor();
    assert.deepEqual(await page.locator("#rows button[data-id]").evaluateAll(
      rows=>rows.map(row=>Number(row.dataset.id))),
      Array.from({length:firstPage},(_,i)=>data.sources[examples].start+i));
    assert.equal(await by("next").isDisabled(),selectedCount===firstPage);
    await page.locator("#details .match").nth(1).waitFor();
  }
  await by("points").evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
  await painted();
  const pin=await by("pin").boundingBox();
  await page.mouse.move(pin.x+pin.width/2,pin.y+pin.height/2);
  await page.locator("#hover span").waitFor();
  assert((await by("hover").innerText()).includes(examples));
  const label=await page.locator("#details h2").innerText();
  assert.equal(await page.locator("#hover span").innerText(),label);
  await page.mouse.click(pin.x+pin.width/2,pin.y+pin.height/2);
  await page.locator("#details h2").waitFor();
  assert.equal(await page.locator("#details h2").innerText(),label);
  await fits();
  await by("points").press("ArrowRight");
  await page.waitForFunction(old=>{const h=document.querySelector("#details h2");return h && h.textContent!==old;},label);
  await by("points").press("ArrowLeft");
  await waitText("details",label);
  await by("closer").click(); await waitText("magnification","2×");
  if (width===1280) {
    const canvas=await by("points").boundingBox();
    const x=canvas.x+canvas.width/2, y=canvas.y+canvas.height/2;
    const before=await by("pin").evaluate(el=>el.style.left);
    await page.mouse.move(x,y);
    await page.mouse.down();
    await page.mouse.move(x+45,y+30,{steps:4});
    await page.mouse.up();
    await painted();
    assert.notEqual(await by("pin").evaluate(el=>el.style.left),before);
    await page.keyboard.down("Control");
    await page.mouse.wheel(0,-120);
    await page.keyboard.up("Control");
    await waitText("magnification","2.5×");
  }
  await by("fit").click(); await waitText("magnification","1×");
  const query=mode==="--pilot"?"AbstractRNNCell":"uncg";
  await by("map-query").fill(query);
  await by("map-query").press("Enter");
  await page.waitForFunction(q=>document.querySelector("#rows button")?.textContent.toLowerCase().includes(q),query.toLowerCase());
  await page.locator("#rows button").first().click();
  await page.locator("#details > a").waitFor();
  if (mode!=="--pilot") {
    assert((await page.locator("#details > a").getAttribute("href")).endsWith("/uncg_tetraloop.html"));
    for (let i=0;i<5;i++) await by("closer").click();
    await waitText("magnification","32×");
    await page.locator("#details .match").first().click();
    await page.waitForFunction(()=>document.querySelector("#details > a") && !document.querySelector("#details > a").href.includes("RNATraitsMech"));
    await waitText("magnification","1×");
    const position=()=>by("pin").evaluate(el=>[el.style.left,el.style.top]);
    const initial=await position();
    await by("fit").click();
    await painted();
    assert.deepEqual(await position(),initial);
    await fits();
  }
  await by("map-query").fill("absent-string-901983missing");
  await by("catalogue").selectOption(examples);
  await waitText("rows","No matches");
  await page.locator("#map-filters [type=reset]").click();
  await by("projects").click();
  await waitText("point-count","20 project profiles");
  assert.equal(await page.locator("#key button").count(),20);
  const names=width===1280 ? data.projects.map(p=>p.name) : ["EdgeMech","GapMech","ScaleupMech"];
  for(const name of names) {
    await page.locator("#key button[data-name='"+name+"']").click();
    await waitText("details",name);
    await page.locator("#details > a").waitFor();
    assert.equal(await page.locator("#details > a").getAttribute("href"),data.projects.find(p=>p.name===name).url);
    assert.equal(await page.locator("#details button").count(),data.sources[name]?1:0);
  }
  await fits();
  await capture("projects");
  await page.locator("#key button[data-name='"+examples+"']").click();
  await page.locator("#details button").click();
  await waitText("range","of "+selectedCount.toLocaleString("en-US"));
  const surface=()=>by("plot").evaluate(el=>getComputedStyle(el).backgroundColor);
  const light=await surface();
  await page.emulateMedia({colorScheme:"dark"});
  await painted();
  assert.notEqual(await surface(),light);
  assert(await by("points").evaluate(el=>{
    const pixels=el.getContext("2d").getImageData(0,0,el.width,el.height).data;
    return pixels.some((v,i)=>i%4===3 && v>0);
  }));
  await fits();
  if (width===390) {
    const canvas=by("points");
    await canvas.evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
    const frame=await canvas.boundingBox();
    const client=await page.context().newCDPSession(page);
    const touch=(type,dy)=>client.send("Input.dispatchTouchEvent",{type,touchPoints:type==="touchEnd"?[]:
      [{x:frame.x+frame.width/2, y:frame.y+frame.height/2+dy}]});
    const top=await page.evaluate(()=>window.scrollY);
    assert((await canvas.evaluate(el=>getComputedStyle(el).touchAction)).includes("pan-y"));
    await touch("touchStart",0);
    for (let i=1;i<=6;i++) await touch("touchMove",-16*i);
    await touch("touchEnd",0);
    await page.waitForFunction(y=>window.scrollY>y+20,top);
    await client.detach();
    await painted();
    console.log("Emulated touch scroll at fitted scale");
  }
  if (folder && mode!=="--pilot" && width===390) {
    // Local fault injection and a future-registry fixture. Never change live data.
    const mock=structuredClone(data);
    mock.asOf="2027-02-01";
    mock.sources.GapMech=mock.sources.AssayMech;
    delete mock.sources.AssayMech;
    mock.examples=[];
    await page.route("**/assets/mech-map/index.json",r=>r.fulfill({json:mock}),{times:1});
    const shard=mock.sources.AIMech.shards[0];
    const bytes=Buffer.from(fs.readFileSync(path.join(root,"assets/mech-map",shard.path)));
    bytes[bytes.length-1]^=1;
    await page.route("**/assets/mech-map/"+shard.path,r=>r.fulfill({body:bytes}),{times:1});
    await page.reload();
    await waitText("rows","Retry loading names");
    const coverage=await by("scope").textContent();
    assert(coverage.includes(mock.asOf) && !coverage.includes("GapMech had no") && coverage.includes("ScaleupMech had no"));
    await page.locator("#rows button").click();
    await waitText("rows","AIMech");
    await by("projects").click();
    await page.locator('#key button[data-name="GapMech"]').click();
    await by("details").locator("button").click();
    await waitText("point-count",mock.sources.GapMech.count+" records");
    console.log("Simulated corruption, retry and newly populated registry");
  }
  assert.deepEqual(errors,[]);
  assert(responses.length>2 && responses.every(([,status])=>status===200));
  console.log(JSON.stringify({mode,width,projects:data.projects.length,points:data.count,label,url,requests:responses.length}));
  await page.close();
}
(async()=>{
  const browser=await chromium.launch({channel:"chrome",headless:true});
  try { for(const w of widths) await check(browser,w); } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
