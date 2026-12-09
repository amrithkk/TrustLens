"use strict";
// All untrusted strings are inserted with textContent, never HTML.
const $ = (id) => document.getElementById(id);
let state = null;
let role = null;
let busy = false;

function element(tag, text, parent) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = String(text);
  if (parent) parent.append(node);
  return node;
}
function reset(id) { $(id).replaceChildren(); return $(id); }
function table(id, headers, rows) {
  const parent = reset(id);
  const wrap = element("div", undefined, parent);
  wrap.className = "table-wrap";
  const t = element("table", undefined, wrap);
  const head = element("tr", undefined, element("thead", undefined, t));
  headers.forEach((header) => element("th", header, head));
  const body = element("tbody", undefined, t);
  rows.forEach((row) => {
    const tr = element("tr", undefined, body);
    row.forEach((value) => {
      const td = element("td", undefined, tr);
      if (value instanceof Node) td.append(value);
      else td.textContent = value === null || value === undefined ? "Unknown" : String(value);
    });
  });
  if (!rows.length) element("p", "No records available.", parent);
}
function money(value) {
  return Number.isFinite(value) ? (value / 100).toLocaleString("en-IN", {style:"currency", currency:"INR"}) : "Unknown";
}
function tx() { return encodeURIComponent($("tx").value.trim()); }
function path(name) { return "/transactions/" + tx() + "/" + name; }
function casePath(name) { return "/cases/" + tx() + "/" + name; }
async function api(url, method = "GET", body) {
  const headers = {Authorization: "Bearer " + $("token").value};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(url, {method, headers, cache:"no-store", body: body === undefined ? undefined : JSON.stringify(body)});
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "HTTP " + response.status);
  return data;
}
function visibility() {
  document.querySelectorAll("[data-roles]").forEach((node) => {
    node.hidden = !node.dataset.roles.split(" ").includes(role);
  });
}
function clearCase() {
  state = null;
  $("decision").textContent = "No assessment loaded.";
  $("question").textContent = "No question loaded.";
  ["facts","evidence","hypotheses","answers","graph-result","timeline-result","simulation-result"].forEach(reset);
}
function signOut() {
  role = null; state = null; $("role").textContent = "Not connected";
  clearCase(); ["dataset-result","queue-result","metrics-result"].forEach(reset);
  $("dataset").replaceChildren(new Option("Built-in Rahul fixture","fixture"));
  ["reason","mapping","transactions","entities","sanctions"].forEach((id) => { $(id).value = ""; });
  $("confirm").checked = false;
  visibility();
}
function render(value) {
  state = value;
  const recommendation = value.recommendation;
  $("decision").textContent = recommendation ? recommendation.action + " — " + recommendation.reason : value.status;
  const facts = reset("facts");
  const current = value.current || value;
  element("p", "Amount: " + money(current.amount_minor) + " · Revision: " + value.revision, facts);
  if (value.case_status) element("p", "Case: " + value.case_status + " · Reviewer: " + (value.assigned_reviewer || "Unassigned") + " · Disposition: " + (value.authorized_action || "Not recorded"), facts);
  if (value.investigation_outcome) element("p", "Finding: " + value.investigation_outcome.status + " (simulated)", facts);
  if (value.features) {
    const f = value.features;
    element("p", "30-day mean " + money(f.mean_minor) + " · Ratio " + (f.ratio === null ? "Unknown" : f.ratio.toFixed(2)) + " · History " + f.count, facts);
  }
  table("evidence",["Evidence","Observation","Sources"],(value.evidence || []).map((e) => [e.id,e.fact,e.sources.join(", ")]));
  table("hypotheses",["Intent","Support","Supporting","Contradicting","Missing"],(value.hypotheses || []).map((h) => [h.intent,h.support,h.supporting.join(", ") || "None",h.contradicting.join(", ") || "None",h.missing.join("; ") || "None recorded"]));
  $("question").textContent = value.question ? value.question.text : "No question available.";
  reset("answers");
  if (role === "customer" && value.question) {
    for (const choice of value.question.options) {
      const button = element("button", choice, $("answers"));
      button.addEventListener("click", () => run(async () => render(await api(path("clarification"),"POST",{revision:state.revision,question_id:state.question.id,answer:choice}))));
    }
  }
}
async function run(task) {
  if (busy) return;
  busy = true;
  const controls = [...document.querySelectorAll("button,input,select,textarea")];
  controls.forEach((node) => node.disabled = true);
  $("status").className = ""; $("status").textContent = "Working…";
  try { await task(); $("status").textContent = "Completed."; }
  catch (error) { $("status").className = "error"; $("status").textContent = error.message; }
  finally { busy = false; controls.forEach((node) => node.disabled = false); }
}
function bind(id, task) { $(id).addEventListener("click", () => run(task)); }
async function datasets() {
  const list = await api("/datasets/list");
  const selected = $("dataset").value;
  $("dataset").replaceChildren(...list.map((d) => new Option(d.id === "fixture" ? "Built-in Rahul fixture" : d.id.slice(0,12) + " · " + d.transactions + " payments",d.id)));
  if (list.some((d) => d.id === selected)) $("dataset").value = selected;
}
async function file(id) {
  const selected = $(id).files[0];
  if (!selected) throw new Error("Choose " + id + " CSV.");
  if (selected.size > 2000000) throw new Error("CSV exceeds demo size limit.");
  return selected.text();
}
bind("login", async () => {
  signOut();
  const session = await api("/session");
  role = session.role; $("role").textContent = role + " · " + session.actor;
  visibility();
  if (["analyst","supervisor"].includes(role)) await datasets();
});
bind("logout", async () => { $("token").value = ""; signOut(); });
$("token").addEventListener("input", signOut);
$("tx").addEventListener("input", clearCase);
bind("dataset-list", datasets);
bind("upload", async () => {
  const mapping = $("mapping").value.trim() ? JSON.parse($("mapping").value) : {};
  const result = await api("/datasets","POST",{transactions:await file("transactions"),entities:await file("entities"),sanctions:await file("sanctions"),mapping,synthetic_confirmed:$("confirm").checked});
  await datasets(); $("dataset").value = result.id;
  table("dataset-result",["Rejected row","Reason"],result.quarantine.map((r) => [r.row,r.reason]));
  element("p", result.transactions + " valid records registered; " + result.quarantine.length + " quarantined.",$("dataset-result"));
});
bind("replay", async () => {
  const result = await api("/replay/next","POST",{dataset_id:$("dataset").value});
  if (result.done) { reset("dataset-result").textContent = "Replay completed."; return; }
  $("tx").value = result.assessment.transaction_id; clearCase(); render(result.assessment);
  reset("dataset-result").textContent = "Next replay index: " + result.next_index;
});
bind("queue", async () => {
  const list = await api("/cases");
  table("queue-result",["Transaction","Recommendation","Case","Reviewer"],list.map((c) => {
    const button = element("button",c.transaction_id);
    button.addEventListener("click", () => run(async () => {
      $("tx").value = c.transaction_id; clearCase(); render(await api(path("assessment")));
    }));
    return [button,c.recommendation,c.case_status,c.assigned_reviewer];
  }));
});
bind("assess", async () => render(await api("/payments/" + tx() + "/assess?dataset_id=" + encodeURIComponent($("dataset").value),"POST")));
bind("new-payment", async () => {
  if (!$("confirm").checked) throw new Error("Confirm synthetic data first.");
  const result = await api("/payments/assess","POST",{dataset_id:$("dataset").value,transaction_id:$("new-id").value,timestamp:$("new-time").value,sender_id:$("new-sender").value,receiver_id:$("new-receiver").value,amount:$("new-amount").value,description:$("new-description").value,synthetic_confirmed:true});
  $("tx").value = result.transaction_id; clearCase(); render(result);
});
bind("load", async () => { clearCase(); render(await api(path("assessment"))); });
function revision() { if (!state) throw new Error("Load a case first."); return state.revision; }
for (const action of ["review","override"]) bind(action, async () => render(await api(casePath(action),"POST",{revision:revision(),action:$("action").value,reason:$("reason").value})));
bind("assign", async () => render(await api(casePath("assign"),"POST",{revision:revision(),reviewer:$("reviewer").value})));
bind("outcome", async () => render(await api(casePath("outcome"),"POST",{revision:revision(),status:$("outcome-status").value,reason:$("reason").value})));
function svgElement(tag, attributes, parent, content) {
  const node = document.createElementNS("http://www.w3.org/2000/svg",tag);
  Object.entries(attributes).forEach(([k,v]) => node.setAttribute(k,String(v)));
  if (content !== undefined) node.textContent = content;
  parent.append(node); return node;
}
bind("graph", async () => {
  const data = await api(path("graph"));
  const parent = reset("graph-result");
  element("h3","Historical exposure, not a designation",parent);
  element("p",Object.entries(data.screenings).map(([side,s]) => side + ": " + s.status).join(" · "),parent);
  if (data.scope.truncated) element("p","Bounded search truncated; additional paths may exist.",parent);
  for (const item of data.paths) {
    const width = Math.max(300, item.path.length * 170);
    const svg = svgElement("svg",{viewBox:"0 0 " + width + " 120",role:"img","aria-label":"Historical exposure path"},parent);
    item.path.forEach((id,i) => {
      const x = 20 + i * 170;
      if (i) {
        svgElement("line",{x1:x-55,y1:50,x2:x,y2:50,stroke:"#526575","stroke-width":2},svg);
        svgElement("text",{x:x-28,y:38,"text-anchor":"middle","font-size":10,fill:"#172c3d"},svg,item.transaction_ids[i-1].slice(-12));
      }
      svgElement("rect",{x,y:30,width:115,height:40,rx:7,fill:i===item.path.length-1?"#fbe6da":"#e1f1ef",stroke:"#526575"},svg);
      svgElement("text",{x:x+57,y:54,"text-anchor":"middle","font-size":12,fill:"#172c3d"},svg,id.slice(0,16));
    });
    element("p",item.transaction_ids.join(" → ") + " · " + item.timestamps.join(" · "),parent);
  }
  if (!data.paths.length) element("p","No path identified within the available scope.",parent);
});
bind("timeline", async () => {
  const data = await api(path("timeline"));
  table("timeline-result",["Revision","Time","Actor","Event","Recommendation","Disposition"],data.map((row) => [row.revision,row.recorded_at,row.actor,row.event,row.state.recommendation.action,row.state.authorized_action]));
  for (const row of data) {
    const details = element("details",undefined,$("timeline-result"));
    element("summary","Revision " + row.revision + " · evidence snapshot",details);
    for (const e of row.state.evidence) element("p",e.id + " — " + e.fact,details);
  }
});
bind("simulate", async () => {
  const result = await api(path("simulate") + "?scenario=" + encodeURIComponent($("scenario").value),"POST");
  reset("simulation-result").textContent = "Hypothetical only: " + result.before.action + " → " + result.after.action + ". Actual assessment unchanged.";
});
bind("metrics", async () => {
  const result = await api("/metrics/extended");
  table("metrics-result",["Method","TP","FP","TN","FN","Recall"],Object.entries(result.counts).map(([name,c]) => [name,c.tp,c.fp,c.tn,c.fn,c.tp+c.fn ? (100*c.tp/(c.tp+c.fn)).toFixed(1)+"%" : "Unavailable"]));
  const parent = $("metrics-result");
  element("p","Synthetic executions: " + result.scenario_count + " (" + result.distinct_templates + " distinct templates). Not real-world fraud accuracy.",parent);
  for (const [label,value] of [["Questions per payment",result.questions_per_payment],["Intervention rate",result.intervention_rate],["Evidence reference validity",result.evidence_reference_validity],["Audit reconstruction rate",result.audit_reconstruction_rate],["p50 latency (ms)",result.latency_ms.p50],["p95 latency (ms)",result.latency_ms.p95]]) {
    const metric = element("p",label + ": " + (value === null ? "Unavailable" : value.toFixed(3)),parent); metric.className = "metric";
  }
});
visibility();
