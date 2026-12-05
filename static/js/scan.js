"use strict";
/* Page 2: upload / search a food -> "Can you eat this?" verdict for the conditions chosen on page 1 */
const selected = myConds();
let last = null, timer = null;
const conds = () => selected.join(",");
const servings = () => $("servings").value;

function setStatus(ok) { $("status").className = "pill " + (ok ? "good" : ""); $("status").textContent = ok ? "Photo scan ready" : "Search mode: add the .pth file for photo scan"; }
async function init() {
  if (!selected.length) { location.replace("/"); return; }      // no conditions chosen yet -> back to page 1
  try {
    const h = await (await fetch("/api/health")).json();
    setStatus(h.model_file);
    const labels = Object.fromEntries((await (await fetch("/api/conditions")).json()).map((c) => [c.key, c.label]));
    $("mine").replaceChildren(...selected.filter((k) => labels[k]).map((k) => el("span", "tag", labels[k])));
    const names = await (await fetch("/api/dishes")).json();
    $("dishes").replaceChildren(...names.map((n) => { const o = el("option"); o.value = n; return o; }));
  } catch (e) { $("status").textContent = "Backend offline - run: uvicorn backend.app:app"; }
}

function macros(n) {
  const parts = [["Carbs", n.carbs * 4, "var(--c1)"], ["Protein", n.protein * 4, "var(--c2)"], ["Fat", n.fat * 9, "var(--c3)"]];
  const tot = parts.reduce((a, p) => a + p[1], 0) || 1;
  $("macro").replaceChildren(...parts.map((p) => { const s = el("span"); s.style.width = (100 * p[1] / tot) + "%"; s.style.background = p[2]; return s; }));
  $("legend").replaceChildren(...parts.map((p) => {
    const d = el("span"), dot = el("i", "dot"); dot.style.background = p[2];
    d.append(dot, `${p[0]} ${Math.round(100 * p[1] / tot)}%`); return d;
  }));
}

function render(r, preds, unsure, img) {
  last = { food: r.food, preds, unsure, img };
  $("result").hidden = false;
  $("verdict").className = "verdict " + r.overall;
  $("vIcon").replaceChildren(vsvg(r.overall));
  $("vWord").textContent = WORD[r.overall] || r.verdict;
  $("vText").textContent = r.headline.replace(/^[A-Z]+ - /, "");
  $("unsure").hidden = !unsure;
  const pv = $("preview"); pv.hidden = !img; if (img) pv.src = img;
  const alts = $("alts"); alts.replaceChildren();
  (preds || []).forEach((p) => {
    const b = el("button", "bar-row"); b.type = "button"; b.title = "Use this dish";
    const bar = el("i"), fill = el("b"); fill.style.width = Math.round(p.prob * 100) + "%"; bar.appendChild(fill);
    b.append(el("span", "", p.name), el("span", "muted small", Math.round(p.prob * 100) + "%"), bar);
    b.onclick = () => assess(p.name, preds, false, img); alts.appendChild(b);
  });
  $("dishName").textContent = r.food + (r.servings !== 1 ? ` · ${num(r.servings)}× portion` : "");
  const g = $("nutrition"); g.replaceChildren();
  if (r.nutrition) {
    macros(r.nutrition);
    NUT.forEach(([k, lab]) => { const s = el("div", "stat"); s.append(el("b", "", num(r.nutrition[k])), el("span", "muted small", lab)); g.appendChild(s); });
    if (r.estimated) $("legend").append(el("span", "", "· estimated from dish type"));
  } else { $("macro").replaceChildren(); $("legend").replaceChildren(); }
  const pc = $("perCondition"); pc.replaceChildren();
  Object.values(r.conditions).forEach((c) => {
    const d = el("details", "cond " + c.level); d.open = c.level !== "good";
    d.appendChild(vsummary(c));
    const ul = el("ul"); c.reasons.forEach((x) => ul.appendChild(el("li", "", x))); d.appendChild(ul);
    d.appendChild(el("div", "muted small", "Tip: " + c.tips.join(" "))); pc.appendChild(d);
  });
  const sw = $("swapChips"); sw.replaceChildren();
  (r.alternatives || []).forEach((a) => { const c = el("button", "chip good", a); c.type = "button"; c.onclick = () => assess(a, [], false, null); sw.appendChild(c); });
  $("swaps").hidden = !(r.alternatives || []).length;
  $("disclaimer").textContent = r.disclaimer;
  if (r.overall) logCheck(r);
  $("result").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
}

async function assess(food, preds, unsure, img) {
  try {
    const q = new URLSearchParams({ food, conditions: conds(), servings: servings() });
    render(await (await fetch("/api/assess?" + q)).json(), preds, unsure, img);
  } catch (e) { $("status").textContent = "Error: " + e.message; }
}
async function scan(file) {
  if (!file) return;
  $("status").textContent = "Analysing…";
  const fd = new FormData(); fd.append("file", file); fd.append("conditions", conds()); fd.append("servings", servings());
  try {
    const res = await fetch("/api/predict", { method: "POST", body: fd });
    if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
    const d = await res.json(); setStatus(true);
    render(d.assessment, d.predictions, d.unsure, URL.createObjectURL(file));
  } catch (err) { $("status").textContent = "Error: " + err.message; }
}
["photo", "camera"].forEach((id) => { $(id).onchange = (e) => { scan(e.target.files[0]); e.target.value = ""; }; });
const drop = $("drop");
["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", (e) => { const f = e.dataTransfer.files[0]; if (f && f.type.startsWith("image/")) scan(f); });
$("go").onclick = () => { const f = $("search").value.trim(); if (f) assess(f, [], false, null); };
$("search").addEventListener("keydown", (e) => { if (e.key === "Enter") $("go").click(); });
$("servings").addEventListener("input", () => {
  $("servingsOut").textContent = num(servings()) + "×";
  clearTimeout(timer); if (last) timer = setTimeout(() => assess(last.food, last.preds, last.unsure, last.img), 250);
});
$("share").onclick = async () => {
  if (!last) return;
  const text = `${last.food}: ${$("vWord").textContent} - ${$("vText").textContent} (NutriScan AI)`;
  try { navigator.share ? await navigator.share({ text }) : await navigator.clipboard.writeText(text); $("shareMsg").textContent = navigator.share ? "" : "Copied!"; }
  catch (e) { $("shareMsg").textContent = "Couldn’t share"; }
};
init();
