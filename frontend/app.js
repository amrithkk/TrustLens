"use strict";
// Tokens remain in the password field; no local storage or external services.
const $ = (id) => document.getElementById(id);
let state = null;
let nextIndex = 0;
let busy = false;

async function api(path, method = "GET", body) {
  const headers = {Authorization: `Bearer ${$("token").value}`};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {method, headers, body: body === undefined ? undefined : JSON.stringify(body)});
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${response.status}`);
  return data;
}

const tx = () => encodeURIComponent($("tx").value.trim());
function detail(value) { $("detail").textContent = JSON.stringify(value, null, 2); }
function rows(target, records, format) {
  $(target).replaceChildren();
  for (const record of records) {
    const item = document.createElement("article");
    item.textContent = format(record);
    $(target).append(item);
  }
}
function render(value) {
  state = value;
  $("decision").textContent = value.recommendation ? `${value.recommendation.action} — ${value.recommendation.reason}` : value.status;
  rows("evidence", value.evidence || [], (e) => `${e.id} · ${e.fact} · Sources: ${e.sources.join(", ")}`);
  rows("hypotheses", value.hypotheses || [], (h) => `${h.intent}: support ${h.support}; for: ${h.supporting.join(", ") || "none"}; against: ${h.contradicting.join(", ") || "none"}`);
  const question = value.question;
  $("question").textContent = question ? question.text : "No question available.";
  $("answers").replaceChildren();
  if (question) for (const choice of question.options) {
    const button = document.createElement("button");
    button.textContent = choice;
    button.addEventListener("click", () => run(async () => render(await api(`/transactions/${tx()}/clarification`, "POST", {revision: state.revision, question_id: question.id, answer: choice}))));
    $("answers").append(button);
  }
}
function clear() {
  state = null;
  $("decision").textContent = "No assessment loaded.";
  $("question").textContent = "No question loaded.";
  for (const id of ["evidence", "hypotheses", "answers"]) $(id).replaceChildren();
  $("detail").textContent = "No detail loaded.";
}
async function run(task) {
  if (busy) return;
  busy = true;
  $("token").disabled = true;
  $("tx").disabled = true;
  $("status").textContent = "Working…";
  try { await task(); $("status").textContent = "Completed."; }
  catch (error) { clear(); $("status").textContent = error.message; }
  finally { busy = false; $("token").disabled = false; $("tx").disabled = false; }
}
function bind(id, task) { $(id).addEventListener("click", () => run(task)); }
$("token").addEventListener("input", clear);
$("tx").addEventListener("input", clear);
bind("dataset", async () => detail(await api("/datasets")));
bind("replay", async () => {
  const result = await api("/replay/next", "POST", {index: nextIndex});
  nextIndex = result.next_index;
  if (result.assessment) { $("tx").value = result.assessment.transaction_id; render(result.assessment); }
  detail(result);
});
bind("assess", async () => render(await api(`/payments/${tx()}/assess`, "POST")));
bind("load", async () => render(await api(`/transactions/${tx()}/assessment`)));
bind("queue", async () => detail(await api("/cases")));
for (const action of ["review", "override"]) bind(action, async () => {
  if (!state) throw new Error("Load an assessment first.");
  render(await api(`/cases/${tx()}/${action}`, "POST", {revision: state.revision, action: $("action").value, reason: $("reason").value}));
});
for (const name of ["graph", "timeline", "simulate"]) bind(name, async () => detail(await api(`/transactions/${tx()}/${name}`, name === "simulate" ? "POST" : "GET")));
bind("metrics", async () => detail(await api("/metrics")));
