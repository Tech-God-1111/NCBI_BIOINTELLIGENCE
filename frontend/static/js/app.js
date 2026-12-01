const $ = (id) => document.getElementById(id);
function showResult(target, data) {
  const node = $(target);
  node.classList.remove("muted");
  const pre = document.createElement("pre");
  pre.textContent = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  node.replaceChildren(pre);
}
async function api(url, options = {}) {
  const response = await fetch(url, options);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail || "Request failed");
  return payload;
}
function showError(target, error) { showResult(target, {error: error.message}); }
async function checkHealth() {
  try { await api("/api/health"); $("api-status").textContent = "online"; }
  catch { $("api-status").textContent = "offline"; }
}
async function searchNCBI(database, term, target) {
  showResult(target, "Searching NCBI…");
  try {
    const data = await api("/api/ncbi/search", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({database, term, limit:10})
    });
    showResult(target, data);
  } catch (error) { showError(target, error); }
}
$("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  searchNCBI($("database").value, $("search-term").value, "search-results");
});
$("global-search-button").addEventListener("click", () => {
  const term = $("global-search").value.trim();
  if (!term) { $("global-search").focus(); return; }
  $("database").value = $("global-database").value;
  $("search-term").value = term;
  searchNCBI($("global-database").value, term, "search-results");
  location.hash = "#ncbi-search";
});
$("global-search").addEventListener("keydown", (event) => {
  if (event.key === "Enter") { event.preventDefault(); $("global-search-button").click(); }
});
$("sequence-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  showResult("sequence-results", "Analyzing sequence…");
  try {
    const data = await api("/api/analyze/sequence", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({sequence:$("sequence-input").value,molecule:$("molecule").value})
    });
    showResult("sequence-results", data);
  } catch (error) { showError("sequence-results", error); }
});
$("upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = $("bio-file").files[0];
  if (!file) return;
  showResult("file-results", "Parsing biological file…");
  try {
    const form = new FormData(); form.append("file", file);
    const data = await api("/api/files/analyze", {method:"POST",body:form});
    showResult("file-results", data);
  } catch (error) { showError("file-results", error); }
});
$("compare-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  showResult("compare-results", "Aligning sequences…");
  try {
    const data = await api("/api/analyze/compare", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({
        sequence_a:$("sequence-a").value,
        sequence_b:$("sequence-b").value,
        molecule:$("compare-molecule").value
      })
    });
    showResult("compare-results", data);
  } catch (error) { showError("compare-results", error); }
});
document.querySelectorAll(".nav-item").forEach((item) => {
  item.addEventListener("click", () => {
    document.querySelectorAll(".nav-item").forEach((nav) => nav.classList.remove("active"));
    item.classList.add("active");
  });
});
checkHealth();

const genomePanel = $("genome-explorer");
if (genomePanel) {
 const form=document.createElement("form"); form.className="control-row"; form.innerHTML='<input id="genome-accession" placeholder="GenBank accession" required><button type="submit">Load annotated features</button>'; genomePanel.appendChild(form);
 const out=document.createElement("div"); out.id="genome-feature-results"; out.className="result-area muted"; genomePanel.appendChild(out);
 form.addEventListener("submit",async e=>{e.preventDefault();showResult(out,"Retrieving annotations…");try{showResult(out,await api("/api/genome/features?accession="+encodeURIComponent($("genome-accession").value.trim())))}catch(err){showError(out,err)}});
}
const reportPanel=$("reports");
if(reportPanel){
 const form=document.createElement("form");form.className="control-row";form.innerHTML='<input id="report-title" value="BioIntelligence analysis"><select id="report-format"><option value="json">JSON</option><option value="csv">CSV</option></select><button type="submit">Download report</button>';reportPanel.appendChild(form);
 const out=document.createElement("div");out.className="result-area muted";reportPanel.appendChild(out);
 form.addEventListener("submit",async e=>{e.preventDefault();try{const format=$("report-format").value;const res=await fetch("/api/reports/export",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({title:$("report-title").value,format})});if(!res.ok)throw Error("Export failed");const blob=await res.blob(),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="biointelligence-report."+format;a.click();URL.revokeObjectURL(url);out.textContent="Report downloaded."}catch(err){out.textContent=err.message}});
}

const structurePanel=$("structure-explorer");
if(structurePanel){
 const form=document.createElement("form");form.className="control-row";form.innerHTML='<input id="pdb-id" placeholder="PDB ID (e.g. 1CRN)" maxlength="4" required><button type="submit">Load 3D structure</button>';structurePanel.appendChild(form);
 const info=document.createElement("div");info.className="result-area muted";info.textContent="Enter a four-character PDB ID to load an archived structure.";structurePanel.appendChild(info);
 const viewer=document.createElement("iframe");viewer.title="RCSB molecular structure viewer";viewer.loading="lazy";viewer.style.cssText="width:100%;height:520px;border:0;border-radius:12px;display:none";viewer.allow="fullscreen";structurePanel.appendChild(viewer);
 form.addEventListener("submit",async e=>{e.preventDefault();showResult(info,"Looking up RCSB entry…");viewer.style.display="none";try{const data=await api("/api/structures/"+encodeURIComponent($("pdb-id").value.trim()));showResult(info,data);viewer.src=data.viewer_url;viewer.style.display="block"}catch(err){showError(info,err)}});
}
