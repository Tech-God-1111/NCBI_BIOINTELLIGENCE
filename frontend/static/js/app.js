const $ = (id) => document.getElementById(id);
const session = {source_records: [], analyses: [], methods: []};
function remember(section, value) { session[section].push(value); updateSessionCount(); }
function updateSessionCount() {
  const n = session.source_records.length + session.analyses.length;
  const el = $("session-count"); if (el) el.textContent = n;
}
function showResult(target, data) {
  const node = typeof target === "string" ? $(target) : target;
  if (!node) return;
  node.classList.remove("muted");
  const pre = document.createElement("pre");
  pre.textContent = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  node.replaceChildren(pre);
}
async function api(url, options = {}) {
  const response = await fetch(url, options);
  const type = response.headers.get("content-type") || "";
  const payload = type.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) throw new Error(payload.detail || "Request failed");
  return payload;
}
function showError(target, error) { showResult(target, {error: error.message}); }
async function checkHealth() {
  try { await api("/api/health"); $("api-status").textContent = "online"; $("api-dot").className = "dot ok"; }
  catch { $("api-status").textContent = "offline"; $("api-dot").className = "dot bad"; }
}
async function searchNCBI(database, term, target) {
  showResult(target, "Searching NCBI…");
  try {
    const data = await api("/api/ncbi/search", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({database,term,limit:10})});
    remember("source_records", {database, query:term, returned_ids:data.ids, count:data.count, source:"NCBI Entrez", retrieved_at_utc:new Date().toISOString()});
    showResult(target, data);
  } catch (error) { showError(target, error); }
}
$("search-form").addEventListener("submit", e => { e.preventDefault(); searchNCBI($("database").value,$("search-term").value,"search-results"); });
$("global-search-button").addEventListener("click", () => {
  const term=$("global-search").value.trim(); if(!term){$("global-search").focus();return;}
  $("database").value=$("global-database").value; $("search-term").value=term;
  searchNCBI($("global-database").value,term,"search-results"); location.hash="#ncbi-search";
});
$("global-search").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();$("global-search-button").click();}});
$("sequence-form").addEventListener("submit",async e=>{
  e.preventDefault();showResult("sequence-results","Analyzing sequence…");
  try{const data=await api("/api/analyze/sequence",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({sequence:$("sequence-input").value,molecule:$("molecule").value})});
    remember("analyses",{kind:"sequence",input_id:$("sequence-input").value.slice(0,32),result:data,method:"Biopython sequence analysis"});showResult("sequence-results",data);updateComposition(data);
  }catch(error){showError("sequence-results",error);}
});
$("upload-form").addEventListener("submit",async e=>{
  e.preventDefault();const file=$("bio-file").files[0];if(!file)return;showResult("file-results","Parsing biological file…");
  try{const form=new FormData();form.append("file",file);const data=await api("/api/files/analyze",{method:"POST",body:form});
    remember("source_records",{filename:file.name,format:data.format,record_count:data.record_count,source:"User-uploaded file"});
    remember("analyses",{kind:"file_analysis",result:data,method:"Biopython file parsing and analysis"});showResult("file-results",data);
  }catch(error){showError("file-results",error);}
});
$("compare-form").addEventListener("submit",async e=>{
  e.preventDefault();showResult("compare-results","Aligning sequences…");
  try{const data=await api("/api/analyze/compare",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({sequence_a:$("sequence-a").value,sequence_b:$("sequence-b").value,molecule:$("compare-molecule").value})});
    remember("analyses",{kind:"sequence_comparison",result:data,method:"Biopython PairwiseAligner global alignment"});showResult("compare-results",data);
  }catch(error){showError("compare-results",error);}
});
async function loadGenomeFeatures(){
  const accession=$("genome-accession").value.trim();if(!accession)return;
  showResult("genome-feature-summary","Retrieving GenBank annotations…");$("genome-feature-map").replaceChildren();$("genome-feature-list").replaceChildren();
  try{
    const data=await api("/api/genome/features?accession="+encodeURIComponent(accession));
    remember("source_records",{database:"NCBI nuccore",accession:data.record_id,description:data.description,organism:data.organism,retrieved_at_utc:data.provenance?.retrieved_at_utc});
    remember("analyses",{kind:"genome_feature_explorer",feature_count:data.feature_count,sequence_length:data.sequence_length,features:data.features,provenance:data.provenance,method:"NCBI GenBank feature annotations"});
    showResult("genome-feature-summary",{record_id:data.record_id,description:data.description,organism:data.organism,sequence_length:data.sequence_length,topology:data.topology,feature_count:data.feature_count,coordinate_convention:data.coordinate_convention});
    drawFeatureMap(data);renderFeatureList(data.features);
  }catch(error){showError("genome-feature-summary",error);}
}
function drawFeatureMap(data){
  const host=$("genome-feature-map"),width=900,height=130,pad=20,trackY=56,ns="http://www.w3.org/2000/svg";
  const svg=document.createElementNS(ns,"svg");svg.setAttribute("viewBox",`0 0 ${width} ${height}`);svg.setAttribute("role","img");svg.setAttribute("aria-label",`Annotated features across ${data.sequence_length} bases`);
  const axis=document.createElementNS(ns,"line");axis.setAttribute("x1",pad);axis.setAttribute("x2",width-pad);axis.setAttribute("y1",trackY);axis.setAttribute("y2",trackY);axis.setAttribute("stroke","#7189a5");axis.setAttribute("stroke-width","2");svg.append(axis);
  const palette={gene:"#dbe2ef",CDS:"#3f72af",rRNA:"#7ea3d6",tRNA:"#a9c0e2",source:"#6b82a3",misc_feature:"#f9f7f7"};
  (data.features||[]).forEach((f,i)=>{
    const x=pad+(Math.max(1,f.start)-1)/Math.max(1,data.sequence_length)*(width-2*pad);
    const w=Math.max(2,(f.end-f.start+1)/Math.max(1,data.sequence_length)*(width-2*pad));
    const rect=document.createElementNS(ns,"rect");rect.setAttribute("x",x);rect.setAttribute("y",f.strand===-1?trackY+7:trackY-17);rect.setAttribute("width",Math.min(w,width-pad-x));rect.setAttribute("height","12");rect.setAttribute("rx","2");rect.setAttribute("fill",palette[f.type]||"#6ca6b8");
    const title=document.createElementNS(ns,"title");title.textContent=`${f.type}: ${f.gene||f.product||"annotation"} (${f.start}–${f.end}), strand ${f.strand??"unknown"}`;rect.append(title);svg.append(rect);
  });
  const start=document.createElementNS(ns,"text");start.setAttribute("x",pad);start.setAttribute("y","112");start.setAttribute("fill","#a9bbcf");start.textContent="1 bp";
  const end=document.createElementNS(ns,"text");end.setAttribute("x",width-pad);end.setAttribute("y","112");end.setAttribute("text-anchor","end");end.setAttribute("fill","#a9bbcf");end.textContent=data.sequence_length.toLocaleString()+" bp";svg.append(start,end);host.append(svg);
}
function renderFeatureList(features){
  const host=$("genome-feature-list");if(!features?.length){host.textContent="No annotated features were present in this record.";return;}
  const table=document.createElement("table");table.className="feature-table";table.innerHTML="<thead><tr><th>Feature</th><th>Coordinates</th><th>Strand</th><th>Gene / product</th></tr></thead>";
  const body=document.createElement("tbody");
  features.forEach(f=>{const tr=document.createElement("tr");[f.type,`${f.start.toLocaleString()}–${f.end.toLocaleString()}`,f.strand===1?"+":f.strand===-1?"−":"?",f.gene||f.product||f.locus_tag||"—"].forEach(v=>{const td=document.createElement("td");td.textContent=v;tr.append(td);});body.append(tr);});
  table.append(body);host.append(table);
}
$("genome-load").addEventListener("click",loadGenomeFeatures);
$("genome-accession").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();loadGenomeFeatures();}});
async function loadStructure(){
  const id=$("pdb-id").value.trim().toUpperCase();if(!id)return;
  showResult("structure-info","Looking up archive metadata…");$("structure-viewer").style.display="none";$("structure-actions").hidden=true;
  try{
    const data=await api("/api/structures/"+encodeURIComponent(id));remember("source_records",{database:"RCSB PDB",pdb_id:data.pdb_id,title:data.title,experimental_method:data.experimental_method,resolution_angstrom:data.resolution_angstrom,metadata_url:data.metadata_url});
    showResult("structure-info",data);$("structure-viewer").src=data.viewer_url;$("structure-viewer").style.display="block";
    $("structure-coordinate-link").href=data.coordinates_source;$("structure-record-link").href=data.metadata_url;$("structure-actions").hidden=false;
  }catch(error){showError("structure-info",error);}
}
$("structure-load").addEventListener("click",loadStructure);
$("pdb-id").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();loadStructure();}});
async function loadRelationships(){
  const database=$("relationship-database").value,query=$("relationship-query").value.trim();if(!query)return;
  showResult("relationship-results","Resolving NCBI records and linked databases…");
  try{
    const data=await api("/api/ncbi/relationships?database="+encodeURIComponent(database)+"&identifier="+encodeURIComponent(query));
    remember("source_records",{database,query,match_count:data.match_count,source:"NCBI Entrez ELink"});
    remember("analyses",{kind:"ncbi_record_relationships",result:data,method:"NCBI Entrez ESearch + ELink"});
    showResult("relationship-results",data);
  }catch(error){showError("relationship-results",error);}
}
$("relationship-load").addEventListener("click",loadRelationships);
$("relationship-query").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();loadRelationships();}});
$("report-export").addEventListener("click",async()=>{
  const format=$("report-format").value;showResult("report-status","Preparing session report…");
  try{
    const response=await fetch("/api/reports/export",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({title:$("report-title").value,format,source_records:session.source_records,analyses:session.analyses,methods:[...new Set(session.analyses.map(x=>x.method).filter(Boolean))]})});
    if(!response.ok){const error=await response.json();throw new Error(error.detail||"Export failed");}
    const blob=await response.blob(),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="biointelligence-report."+format;document.body.append(a);a.click();a.remove();URL.revokeObjectURL(url);
    showResult("report-status",`Exported ${session.source_records.length} source record entries and ${session.analyses.length} analysis results as ${format.toUpperCase()}.`);
  }catch(error){showError("report-status",error);}
});
checkHealth();

/* ---------- New UI: view router, theme, shortcuts, examples, live composition ---------- */
const SECTION_VIEW = {
  overview:"overview", workflows:"overview",
  "ncbi-search":"search", "ncbi-relationships":"search",
  "sequence-lab":"sequence", "file-analysis":"sequence", "variant-comparison":"sequence",
  "genome-explorer":"genome", "structure-explorer":"structure", reports:"reports"
};
function showView(view, sectionId) {
  document.querySelectorAll(".view").forEach(v => v.classList.toggle("active", v.dataset.view === view));
  document.querySelectorAll(".tab").forEach(t => t.classList.toggle("active", t.dataset.viewLink === view));
  const target = sectionId && document.getElementById(sectionId);
  if (target && sectionId !== "overview") target.scrollIntoView({behavior:"smooth", block:"start"});
  else window.scrollTo({top:0});
}
function route() {
  const id = decodeURIComponent(location.hash.slice(1)) || "overview";
  showView(SECTION_VIEW[id] || "overview", id);
}
window.addEventListener("hashchange", route);
route();

$("theme-toggle").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("bi-theme", next); } catch {}
});
document.addEventListener("keydown", e => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); $("global-search").focus(); $("global-search").select(); }
});

document.querySelectorAll(".example").forEach(btn => btn.addEventListener("click", () => {
  const {example, value} = btn.dataset;
  if (example === "search") { $("global-database").value = "gene"; $("global-search").value = value; $("global-search-button").click(); }
  else if (example === "genome") { location.hash = "#genome-explorer"; $("genome-accession").value = value; loadGenomeFeatures(); }
  else if (example === "structure") { location.hash = "#structure-explorer"; $("pdb-id").value = value; loadStructure(); }
}));

function updateComposition(data) {
  const comp = data && data.composition; if (!comp) return;
  const isProtein = /protein/i.test(data.molecule || "");
  const donut = $("donut"), bars = $("mini-bars"); if (!donut || !bars) return;
  if (isProtein) {
    $("donut-gc").textContent = "—"; $("donut-title").textContent = "Protein composition";
    $("donut-note").textContent = (data.length || 0) + " residues analyzed. Base-composition chart applies to DNA / RNA.";
    return;
  }
  const a = comp.A || 0, t = (comp.T || 0) + (comp.U || 0), g = comp.G || 0, c = comp.C || 0, total = a + t + g + c;
  if (!total) return;
  const frac = [a, t, g, c].map(x => x / total * 100);
  let acc = 0; const stops = frac.map((f, i) => { const s = `var(--seg${i + 1}) ${acc}% ${acc + f}%`; acc += f; return s; });
  donut.style.background = `conic-gradient(${stops.join(",")})`;
  $("donut-gc").textContent = (data.gc_percent != null ? Number(data.gc_percent).toFixed(1) : ((g + c) / total * 100).toFixed(1)) + "%";
  $("donut-title").textContent = (data.molecule || "Sequence") + " · " + (data.length || total).toLocaleString() + " bases";
  $("donut-note").textContent = "Live from your last analysis. A, T/U, G, C shown in order.";
  const labels = ["A", "T/U", "G", "C"];
  bars.replaceChildren();
  labels.forEach((l, i) => {
    const s = document.createElement("span"); s.textContent = `${l} ${frac[i].toFixed(1)}%`;
    const bar = document.createElement("i"), fill = document.createElement("b"); fill.style.width = frac[i] + "%"; bar.append(fill);
    bars.append(s, bar);
  });
}
