// Serverless, sharded reader for X-Mech maps. Dot IDs are local to one build.
const $ = id => document.getElementById(id);
const root = $("xmap"), kgm = root.hasAttribute("data-kgm");
const requested = kgm ? new URLSearchParams(location.search).get("mech") || "" : "";
const sample = requested === "EdgeMech";
const base = root.dataset.base + (sample ? "edges/" : "");
const canvas = $("points"), ctx = canvas.getContext("2d");
const fmt = n => n.toLocaleString("en-US");
const pageSize = 12, cache = new Map();
const colours = {
  AIMech:"#5662a8", AntibioticMech:"#8f4e21", AssayMech:"#09697a", CMMMech:"#b54b3f",
  CellStructureMech:"#662cfc", CofactorMech:"#c85a00", CommunityMech:"#008bf3", CultureMech:"#829c00",
  DUFMech:"#566a7c", EdgeMech:"#466458", GapMech:"#82475e", HabitatMech:"#156f4a",
  MediaIngredientMech:"#9a61cb", NaturalProductMech:"#3559aa", PathwayMech:"#ac8200",
  ProteinTraitsMech:"#109c98", RNATraitsMech:"#135284", ScaleupMech:"#755221",
  TaxonMech:"#82307d", TraitMech:"#cc3867"
};
let data, sources, bySize, coordinates, projects = false;
let filter = "", query = "", matches = null, offset = 0, chosen = -1;
let matchRanges = new Map(), fitting = false;
let width, height, scale, dx, dy, zoom = 1, center = [32768,32768], hits;
let revision = 0, listVersion = 0, selection = 0, hover = -1, drag, frame;
const colour = name => colours[name] || "#466458";
const node = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
function swatch(name) {
  const dot = node("i", null, "dot");
  dot.style.setProperty("--swatch", colour(name));
  return dot;
}
function action(label, fn, cls) {
  const el = node("button", label, cls);
  el.type = "button";
  el.onclick = fn;
  return el;
}
function destination(label, path) {
  const url = new URL(path);
  if (url.protocol !== "https:" || !(url.hostname === "culturebotai.github.io" ||
      (url.hostname === "github.com" && url.pathname.startsWith("/CultureBotAI/")))) throw Error("Unexpected destination");
  const el = node("a", label + " ↗");
  el.href = url.href;
  return el;
}
function message(text) {
  $("map-message").hidden = !text;
  $("map-message").textContent = text;
}
async function asset(file) {
  if (!/^[a-z0-9-]+\.[0-9a-f]{16}\.bin$/i.test(file.path)) throw Error("Invalid filename");
  const response = await fetch(base + file.path);
  if (!response.ok) throw Error("Map asset unavailable");
  const bytes = await response.arrayBuffer();
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  const hex = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
  if (bytes.byteLength !== file.bytes || hex !== file.sha256) throw Error("Map data changed");
  return bytes;
}
async function unpack(file) {
  const content = new Blob([await asset(file)]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Response(content).json();
}
function shard(group, number) {
  const file = group.shards[number];
  if (cache.has(file.path)) return cache.get(file.path);
  if (cache.size >= 10) cache.delete(cache.keys().next().value);
  const request = unpack(file).catch(error => { cache.delete(file.path); throw error; });
  cache.set(file.path, request);
  return request;
}
const groupFor = i => sources.find(g => i >= g.start && i < g.start + g.count);
const nameOf = i => projects ? data.projects[i].name : groupFor(i).name;
const point = i => projects ? data.projects[i].point : [coordinates[i * 2], coordinates[i * 2 + 1]];
const scope = () => filter ? data.sources[filter] : {start:0, count:data.count};
const total = () => matches !== null ? matches.length : projects ? data.projects.length : scope().count;
const idAt = i => matches !== null ? matches[i] : projects ? i : scope().start + i;
const rank = i => matches !== null ? matches.indexOf(i) : projects ? i : i - scope().start;
async function record(i) {
  const group = groupFor(i), local = i - group.start;
  const row = (await shard(group, Math.floor(local / data.chunk)))[local % data.chunk];
  if (kgm) return {name:group.name, id:row[0], label:row[1], url:row[2], kind:row[3], nodes:row[4]};
  return {name: group.name, id: row[0], label: row[1], url: group.base ? group.base + encodeURIComponent(row[0]) : row[2],
          links: row.slice(group.base ? 2 : 3)};
}
function detail(i) {
  if (!projects) return record(i);
  const p = data.projects[i];
  return Promise.resolve({name:p.name, label:p.name, url:p.url, summary:p.summary});
}

function mark() {
  const el = $("pin");
  el.hidden = true;
  if (chosen < 0) return;
  const [x,y] = point(chosen);
  el.style.left = (x*scale + dx) + "px";
  el.style.top = (y*scale + dy) + "px";
  el.hidden = false;
}
function draw() {
  if (!data || !coordinates) return;
  width = canvas.clientWidth;
  height = canvas.clientHeight;
  if (!width || !height) return;
  const ratio = Math.min(2, window.devicePixelRatio || 1);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  scale = (Math.min(width, height) - 38) / 65536 * zoom;
  dx = width / 2 - center[0] * scale;
  dy = height / 2 - center[1] * scale;
  fitting = false;
  canvas.classList.toggle("zoomed", zoom > 1);
  ctx.scale(ratio, ratio);
  hits = new Int32Array(width*height);
  const ink = getComputedStyle(root).color;
  const dark = getComputedStyle(root).getPropertyValue("--card").trim().startsWith("#1");
  if (projects) {
    // Reserve every marker first, including the ones drawn after a label.
    const labels = [[0,0,154,55],[width-65,height-35,width,height]];
    for (let pos=0; pos<total(); pos++) {
      const [px,py]=point(idAt(pos)), x=px*scale+dx, y=py*scale+dy;
      labels.push([x-9,y-9,x+9,y+9]);
    }
    ctx.font = "600 12px system-ui";
    ctx.textBaseline = "middle";
    for (let pos = 0; pos < total(); pos++) {
      const id = idAt(pos), p = data.projects[id];
      const x = Math.floor(p.point[0]*scale+dx), y = Math.floor(p.point[1]*scale+dy);
      if (x<0 || y<0 || x>=width || y>=height) continue;
      ctx.beginPath();
      ctx.arc(x,y,7,0,2*Math.PI);
      ctx.fillStyle = colour(p.name);
      ctx.fill();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = ink;
      ctx.stroke();
      hits[y*width+x] = id+1;
      const w = Math.ceil(ctx.measureText(p.name).width)+4;
      for (const [a,b] of [[x+11,y],[x-w-11,y],[x-w/2,y-21],[x-w/2,y+21]]) {
        if (a<1 || a+w>width-1 || b<10 || b>height-10 ||
            labels.some(([l,t,r,u])=>a+w>l && a<r && b+10>t && b-10<u)) continue;
        ctx.fillStyle = ink;
        ctx.fillText(p.name,a,b);
        labels.push([a,b-10,a+w,b+10]);
        break;
      }
    }
  } else {
    // Rasterize the dense layers once per frame, never per pointer event.
    const image = ctx.createImageData(canvas.width,canvas.height);
    const pixels = image.data;
    const radius = total()<500 || zoom>40 ? 4 : total()<40000 || zoom>4 ? 2 : 1;
    const stencil = [];
    for (let y=-radius;y<=radius;y++) for (let x=-radius;x<=radius;x++) {
      if (x*x+y*y <= radius*radius) stencil.push([x,y]);
    }
    const plot = (id, rgb) => {
      const x = coordinates[2*id]*scale+dx, y = coordinates[2*id+1]*scale+dy;
      if (x<0 || y<0 || x>=width || y>=height) return;
      hits[Math.floor(y)*width+Math.floor(x)] = id+1;
      const px = Math.floor(x*ratio), py = Math.floor(y*ratio);
      for (let i=0;i<stencil.length;i++) {
        const a = px + stencil[i][0], b = py + stencil[i][1];
        if (a<0 || a>=canvas.width || b<0 || b>=canvas.height) continue;
        const k = (b*canvas.width+a)*4;
        pixels[k]=rgb[0]; pixels[k+1]=rgb[1]; pixels[k+2]=rgb[2];
        pixels[k+3]=Math.min(255,pixels[k+3]+(radius===1?115:216));
      }
    };
    const rgb = g => colour(g.name).slice(1).match(/../g).map(s=>parseInt(s,16));
    for (const g of bySize) {
      if (filter && filter !== g.name) continue;
      const c = rgb(g).map(v=>dark ? Math.round(70+v*.72) : v);
      if (matches !== null) {
        const range = matchRanges.get(g.name);
        if (range) for (let i=range.start; i<range.end; i++) plot(matches[i],c);
      } else {
        for (let i=g.start; i<g.start+g.count; i++) plot(i,c);
      }
    }
    ctx.putImageData(image,0,0);
  }
  $("magnification").textContent = Number(zoom.toFixed(1))+"×";
  $("closer").disabled = zoom >= 256;
  $("farther").disabled = zoom <= 1;
  mark();
}
function redraw() {
  hideHover();
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(draw);
}
function fit() {
  fitting = true; zoom = 1; center = [32768,32768]; redraw();
}
function clamp(value, min, max) { return Math.max(min, Math.min(max, value)); }
function magnify(factor, x=width/2, y=height/2) {
  const next = clamp(zoom * factor,1,256);
  if (next===1) return fit();
  const shift = (1-zoom/next)/scale;
  center = [clamp(center[0]+(x-width/2)*shift,0,65535),clamp(center[1]+(y-height/2)*shift,0,65535)];
  zoom = next;
  redraw();
}
function hit(x,y,r=10) {
  let distance = r*r+1, id=-1;
  if (!hits) return id;
  // Several dots can share a screen pixel. The centre of the visible selection
  // ring should always resolve to the record selected with the keyboard.
  if (chosen >= 0) {
    const [px,py]=point(chosen);
    if (Math.hypot(px*scale+dx-x,py*scale+dy-y)<=3) return chosen;
  }
  for (let b=Math.max(0,y-r); b<=Math.min(y+r,height-1); b++) {
    for (let a=Math.max(0,x-r); a<=Math.min(x+r,width-1); a++) {
      const pixel = hits[b*width+a], d=(a-x)**2+(b-y)**2;
      if (pixel && d<distance) { id=pixel-1; distance=d; }
    }
  }
  return id;
}
function hideHover() { hover=-1; $("hover").hidden=true; }
function showHover(id,x,y) {
  if (id < 0) return hideHover();
  const tip = $("hover");
  function position() {
    tip.style.left = clamp(x+15,5,width-tip.offsetWidth-5)+"px";
    tip.style.top = (y+tip.offsetHeight+20 < height ? y+14 : Math.max(5,y-tip.offsetHeight-12))+"px";
  }
  if (id === hover) return position();
  hover=id;
  tip.hidden=false;
  tip.replaceChildren(node("b", nameOf(id)));
  position();
  detail(id).then(row=>{
    if (hover !== id) return;
    tip.replaceChildren(node("b",row.name),node("span",row.summary || row.label));
    position();
  }).catch(()=>{ if (hover===id) tip.append("Label unavailable. Select to retry."); });
}

function setLabel(el,name,text,info) {
  el.replaceChildren(swatch(name), document.createTextNode(text));
  if (info) el.append(node("small",info));
}
async function list() {
  const token = ++listVersion, n=total();
  const rows = $("rows");
  const end = Math.min(offset+pageSize,n);
  $("list-title").textContent = projects ? "Projects" : query ? "Results" : sample ? "Occurrences" : "Records";
  $("range").textContent = n ? fmt(offset+1)+"–"+fmt(end)+" of "+fmt(n) : "0";
  $("previous").disabled=offset===0;
  $("next").disabled=end===n;
  rows.replaceChildren();
  if (!n) { rows.textContent="No matches. Try a shorter name or clear the filters."; return; }
  try {
    const ids = Array.from({length:end-offset},(_,i)=>idAt(i+offset));
    const items = await Promise.all(ids.map(detail));
    if (token!==listVersion) return;
    items.forEach((r,k)=>{
      const id=ids[k];
      const btn=action("",()=>select(id));
      setLabel(btn,r.name,r.label,projects ? "" : r.name + (r.id?" · "+r.id:""));
      btn.dataset.id=id;
      btn.setAttribute("aria-pressed",String(id===chosen));
      rows.append(btn);
    });
    rows.scrollTop=0;
    const current=rows.querySelector('[aria-pressed="true"]');
    if (current) rows.scrollTop=current.offsetTop-rows.firstElementChild.offsetTop;
  } catch {
    if (token===listVersion) rows.replaceChildren(action("Retry loading names",list));
  }
}
async function select(id) {
  if (!Number.isInteger(id) || id<0 || id>=(projects? data.projects.length:data.count)) return;
  const token=++selection;
  const i=rank(id);
  if (i<0 || i>=total()) return;
  chosen=id;
  hideHover();
  const [x,y]=point(id);
  // A match can reset the filters and select its target in one event.
  // The previous frame's transform is invalid until fit finishes.
  if (!fitting && (x*scale+dx<12 || x*scale+dx>width-12 || y*scale+dy<12 || y*scale+dy>height-12)) {
    center=[x,y]; redraw();
  } else if (!fitting) mark();
  const start=Math.floor(i/pageSize)*pageSize;
  if (offset!==start) { offset=start; list(); }
  for (const btn of $("rows").querySelectorAll("[data-id]")) btn.setAttribute("aria-pressed",String(Number(btn.dataset.id)===id));
  const box=$("details");
  box.replaceChildren(node("p","Loading "+nameOf(id)+"…"));
  try {
    const row=await detail(id);
    if (token!==selection) return;
    const title=node("h2", row.label);
    const byline=node("p");
    setLabel(byline,row.name,projects?"Project profile":row.name);
    box.replaceChildren(byline,title);
    if (row.id) box.append(node("code",row.id));
    if (row.summary) box.append(node("p",row.summary));
    box.append(destination(sample?"Open occurrence":projects?"Open project":"Open record",row.url));
    if (kgm) {
      const kinds={self:"Own identifier",mapping:"Mapped identifier",linked:sample?"Matched endpoints":"Linked terms"};
      box.append(node("strong",kinds[row.kind]+" · "+fmt(row.nodes.length)));
      const identifiers=node("div",row.nodes.join(" · "),"kgm-nodes");
      identifiers.tabIndex=0;
      identifiers.setAttribute("role","region");
      identifiers.setAttribute("aria-label","Matched KG-Microbe identifiers");
      box.append(identifiers);
      return;
    }
    if (projects) {
      if (data.sources[row.name]) {
        box.append(action("Map "+fmt(data.sources[row.name].count)+" records",()=>setView(false,row.name)));
      } else {
        box.append(node("p",data.infrastructure.includes(row.name)?"Shared infrastructure. Edge occurrences are outside the record map.":"No curated records at this snapshot."));
      }
      return;
    }
    if (!row.links.length) return;
    box.append(node("strong","Similar text in other Mechs"));
    box.append(node("p","These suggestions are based on wording. Check the sources for any stated relationship."));
    const holder=node("div");
    box.append(holder);
    try {
      const nodes=await Promise.all([0,2].map(async k=>{
        const other=row.links[k], match=await record(other);
        const button=action("",()=>{
          if (filter || query) setView(false);
          select(other);
        },"match");
        setLabel(button,match.name,match.label,match.name+" · cosine "+(row.links[k+1]/1000).toFixed(3));
        const context=node("div",null,"match-context");
        context.append(button);
        const notes=data.schemas.filter(s=>
          (s.from===row.name && s.to===match.name) || (s.to===row.name && s.from===match.name));
        if (!notes.length) context.append(node("small","X-Mech lists no schema link for this pair of catalogues."));
        for (const note of notes) {
          context.append(node("small",note.summary),destination("Schema evidence",note.url));
        }
        return context;
      }));
      if (token===selection) holder.replaceChildren(...nodes);
    } catch {
      if (token===selection) holder.replaceChildren(action("Retry similar records",()=>select(id)));
    }
  } catch {
    if (token===selection) box.replaceChildren(action("Retry record",()=>select(id)));
  }
}
function resetResults() {
  matchRanges.clear();
  revision++; selection++; listVersion++; chosen=-1; offset=0; matches=null;
  $("details").replaceChildren(); $("rows").replaceChildren();
  hits=null; hideHover(); $("pin").hidden=true;
  message("");
}
function updateResults() {
  const noun=sample?"sampled occurrence":projects?"project profile":"record";
  $("point-count").textContent=fmt(total())+" "+noun+(total()===1?"":"s");
  if (!filter && !query && !projects && data.examples?.length) {
    const box=$("details");
    box.replaceChildren(node("strong","Start with a recent addition"));
    for (const example of data.examples.slice(0,3)) {
      const button=action("",()=>select(data.sources[example.mech].start+example.local),"match");
      setLabel(button,example.mech,example.label,example.mech);
      box.append(button);
    }
  }
  fit(); list();
}
async function search() {
  const value = $("map-query").value.trim().toLowerCase();
  const active = projects?"":$("catalogue").value;
  resetResults();
  filter=active; query=value;
  if (kgm) {
    const url=new URL(location.href);
    if (sample || filter) url.searchParams.set("mech",sample?"EdgeMech":filter);
    else url.searchParams.delete("mech");
    history.replaceState(null,"",url);
    const group=sample?"EdgeMech":filter;
    const stats=data.coverage[group];
    $("map-lede").textContent=group ?
      group+" · "+fmt(stats.matched)+" of "+fmt(stats.total)+(sample?" sampled edge occurrences":" records")+
      " have a matching KG-Microbe node." :
      "Explore "+fmt(data.count)+" records from "+sources.length+" catalogues. Select a dot to see the KG-Microbe IDs that placed it.";
  }
  for (const btn of $("key").children) btn.setAttribute("aria-pressed",String(!projects && filter===btn.dataset.name));
  if (!value) return updateResults();
  const token=revision;
  const found=[];
  matches=[];
  $("range").textContent="";
  $("point-count").textContent="Searching…";
  $("previous").disabled=true; $("next").disabled=true;
  redraw();
  if (projects) {
    data.projects.forEach((p,i)=>{ if ((p.name+" "+p.summary).toLowerCase().includes(value)) found.push(i); });
  } else {
    const tasks=[];
    for (const group of sources) if (!active || group.name===active) {
      group.shards.forEach((file,i)=>tasks.push([group,i]));
    }
    let done=0, failed=false;
    const scan=async()=>{
      while (tasks.length && token===revision && !failed) {
        const [g,n]=tasks.shift();
        const items=await shard(g,n);
        if (token!==revision || failed) return;
        items.forEach((row,j)=>{
          if ((row[1]+" "+row[0]).toLowerCase().includes(value) ||
              (kgm && row[4].some(term=>term.toLowerCase().includes(value)))) found.push(g.start+n*data.chunk+j);
        });
        done+=items.length;
        $("point-count").textContent="Searched "+fmt(done)+" of "+fmt(scope().count);
      }
    };
    try { await Promise.all(Array.from({length:4},scan)); }
    catch {
      failed=true;
      if (token===revision) {
        $("point-count").textContent="Search incomplete";
        message("Some record labels could not load. Search again to retry, or clear the filter.");
      }
      return;
    }
    if (token!==revision) return;
  }
  matches=found.sort((a,b)=>a-b);
  if (!projects) {
    // Sorted record IDs occupy consecutive runs. Keep the small catalogues
    // on top without rescanning all results per catalogue on each frame.
    let end = 0;
    for (const group of sources) {
      const start = end;
      while (end < matches.length && matches[end] < group.start + group.count) end++;
      if (start < end) matchRanges.set(group.name, {start,end});
    }
  }
  updateResults();
}
function setView(isProjects,name="") {
  projects=isProjects;
  $("map-query").value="";
  $("map-query").placeholder=kgm?"Name, record ID or KG node":projects?"Project name or scope":"Record name or identifier";
  $("map-query").setAttribute("aria-label",$("map-query").placeholder);
  if (!kgm) {
    $("records").setAttribute("aria-pressed",String(!projects));
    $("projects").setAttribute("aria-pressed",String(projects));
  }
  $("catalogue").hidden=projects || sample;
  $("catalogue").value=name;
  if (!kgm) $("map-lede").textContent=projects ?
    "Compare the scope of all "+data.projects.length+" public Mechs. Select a profile to visit its site or browse its records." :
    "Explore "+fmt(data.count)+" records across "+sources.length+" catalogues. Select a dot to find similar text in other Mechs.";
  const groups = sample ? [] : projects ? data.projects : sources;
  $("key").hidden=sample;
  $("key").replaceChildren(...groups.map((g,i)=>{
    const button=action("",()=>{
      if (projects) {
        if (query) setView(true);
        select(i);
      } else setView(false,g.name===filter?"":g.name);
    });
    button.dataset.name=g.name;
    setLabel(button,g.name,g.name,projects ? "" : fmt(g.count));
    return button;
  }));
  search();
}
function controls() {
  if (!kgm) {
    $("projects").onclick=()=>setView(true);
    $("records").onclick=()=>setView(false);
  }
  $("map-filters").onsubmit=e=>{ e.preventDefault(); search(); };
  $("map-filters").onreset=e=>{ e.preventDefault(); setView(projects); };
  $("catalogue").onchange=search;
  $("map-query").oninput=()=>{ if (query && !$("map-query").value) search(); };
  $("previous").onclick=()=>{ offset=Math.max(0,offset-pageSize); list(); };
  $("next").onclick=()=>{ if (offset+pageSize<total()) { offset+=pageSize; list(); } };
  $("fit").onclick=fit;
  $("closer").onclick=()=>magnify(2);
  $("farther").onclick=()=>magnify(.5);
  canvas.onkeydown=e=>{
    const keys=["ArrowLeft","ArrowUp","ArrowRight","ArrowDown","Home","End","+","=","-","0","Escape","Enter"];
    if (!keys.includes(e.key)) return;
    e.preventDefault();
    if (e.key==="Escape") { hideHover(); return; }
    if (e.key==="0") return fit();
    if ("+=-".includes(e.key)) return magnify(e.key==="-" ? .5 : 2);
    if (!total()) return;
    if (e.key==="Enter" && chosen>=0) { $("details").querySelector("a")?.focus(); return; }
    const step=["ArrowLeft","ArrowUp"].includes(e.key)?-1:1;
    const next=e.key==="Home"?0:e.key==="End"?total()-1:chosen<0?offset:(rank(chosen)+total()+step)%total();
    select(idAt(next));
  };
  canvas.onpointerleave=hideHover;
  canvas.onpointerdown=e=>{
    if (!e.isPrimary || e.button!==0) return;
    hideHover();
    drag={x:e.clientX,y:e.clientY,center,mode:e.pointerId,moved:false};
    canvas.setPointerCapture(e.pointerId);
  };
  canvas.onpointermove=e=>{
    if (!drag) { if (e.pointerType!=="touch") showHover(hit(Math.floor(e.offsetX),Math.floor(e.offsetY)),e.offsetX,e.offsetY); return; }
    if (drag.mode!==e.pointerId) return;
    const x=e.clientX-drag.x,y=e.clientY-drag.y;
    drag.moved ||= Math.hypot(x,y)>4;
    if (!drag.moved || (e.pointerType==="touch" && zoom===1)) return;
    center=[clamp(drag.center[0]-x/scale,0,65535),clamp(drag.center[1]-y/scale,0,65535)];
    redraw();
  };
  canvas.onpointercancel=()=>{drag=null;};
  canvas.onpointerup=e=>{
    if (!drag || drag.mode!==e.pointerId) return;
    if (!drag.moved) select(hit(Math.floor(e.offsetX),Math.floor(e.offsetY), e.pointerType==="touch"?18:10));
    drag=null;
  };
  canvas.addEventListener("wheel",e=>{
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    magnify(e.deltaY>0 ? .8 : 1.25,e.offsetX,e.offsetY);
  },{passive:false});
  new ResizeObserver(redraw).observe(canvas);
  new MutationObserver(redraw).observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change",redraw);
}
function kgmCoverage() {
  $(sample?"edge-view":"catalogues").setAttribute("aria-current","page");
  $("kgm-data").href=base+"index.json";
  $("scope").textContent="The "+data.asOf+" X-Mech census supplies the record totals. Projects qualify when at least "+
    data.minimumPercent+"% of records have a usable vector. Empty registries have no denominator.";
  const rows=Object.entries(data.coverage).sort(([a],[b])=>
    Number(a==="EdgeMech")-Number(b==="EdgeMech") || a.localeCompare(b));
  for (const [name,r] of rows) {
    const tr=node("tr"), head=node("th");
    head.scope="row";
    if (name==="EdgeMech") tr.className="sample";
    const title=name+(name==="EdgeMech"?" (sample)":"");
    if (r.included) {
      const link=node("a",title);
      link.href="?mech="+encodeURIComponent(name);
      head.append(link);
    } else head.textContent=title;
    tr.append(head);
    for (const value of [r.total,r.own,r.mapped,r.linked,r.matched]) tr.append(node("td",value==null?"—":fmt(value)));
    tr.append(node("td",r.total?(100*r.matched/r.total).toFixed(1)+"%":"—"));
    $("coverage").append(tr);
  }
}
async function boot() {
  const response=await fetch(base+"index.json");
  if (!response.ok || typeof DecompressionStream==="undefined") throw Error("Map unavailable");
  data=await response.json();
  sources=Object.entries(data.sources).map(([name,g])=>({name,...g})).sort((a,b)=>a.start-b.start);
  bySize=sources.slice().sort((a,b)=>b.count-a.count);
  let offset=0;
  for (const group of sources) {
    if (group.start!==offset || group.shards.length!==Math.ceil(group.count/data.chunk)) throw Error("Invalid data ranges");
    offset+=group.count;
    $("catalogue").add(new Option(group.name+" · "+fmt(group.count),group.name));
  }
  if (data.version!==1 || offset!==data.count || data.positions.bytes!==4*offset) throw Error("Invalid map revision");
  const buffer=await asset(data.positions);
  const view=new DataView(buffer);
  coordinates=new Uint16Array(2*offset);
  for (let i=0;i<coordinates.length;i++) coordinates[i]=view.getUint16(i*2,true);
  if (kgm) {
    if (data.dimensions!==512 || Boolean(data.sources.EdgeMech)!==sample) throw Error("Unexpected map population");
    kgmCoverage();
  } else {
    const excluded=sources.reduce((n,g)=>n+g.excluded,0);
    const coverage=["The "+data.asOf+" UTC census includes "+fmt(data.count+excluded)+
      " records. This map shows "+fmt(data.count)+".",
      "The map includes CommunityMech isolates in addition to the communities counted on its card."];
    for (const g of sources) if (g.excluded) coverage.push(fmt(g.excluded)+" "+g.name+" entries contribute only to counts.");
    for (const {name} of data.projects) {
      if (data.infrastructure.includes(name)) coverage.push(name+" provides shared infrastructure.");
      else if (!data.sources[name]) coverage.push(name+" had no curated records at this snapshot.");
    }
    $("scope").textContent=coverage.join(" ");
  }
  $("projection").textContent="PaCMAP placed "+fmt(data.landmarks)+" reference records, up to "+fmt(data.limit)+
    " per catalogue. Other dots use a weighted average of the eight closest references in embedding space. Overlapping dots are individually accessible in the result list.";
  $("map-app").hidden=false;
  controls();
  const invalid=requested && !Object.hasOwn(data.sources,requested);
  setView(false,invalid || sample ? "" : requested);
  if (invalid) message("That project has no map in this release. Showing all mapped catalogues.");
}
boot().catch(()=>{
  $("map-app").hidden=true;
  message("The map could not load. Reload in a current browser or use the X-Mech directory above.");
});
