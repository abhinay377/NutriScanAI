"use strict";
/* Page 1: pick health conditions (list from /api/conditions) + add / edit / delete your own */
let selected = new Set(myConds()), all = [], opts = { tags: {}, limits: {} };
function updateCta() { $("count").textContent = selected.size ? `${selected.size} selected` : "None selected"; $("next").disabled = !selected.size; }
const persist = () => store.set("ns_conds", [...selected]);

function draw() {
  const q = $("filter").value.trim().toLowerCase(), box = $("diseases"); box.replaceChildren();
  all.filter((c) => !q || (c.label + " " + c.about + " " + c.watch).toLowerCase().includes(q)).forEach((c) => {
    const w = el("div", "dwrap"), b = el("button", "dcard"); b.type = "button"; b.setAttribute("aria-pressed", selected.has(c.key));
    const ttl = el("b", "", c.label); if (c.custom) ttl.appendChild(el("span", "badge", "Custom")); b.append(ttl, el("span", "", c.about), el("span", "muted small", "We check: " + c.watch));
    b.onclick = () => { selected.has(c.key) ? selected.delete(c.key) : selected.add(c.key); b.setAttribute("aria-pressed", selected.has(c.key)); persist(); updateCta(); };
    w.appendChild(b);
    if (c.custom) {
      const a = el("div", "dact"), ed = el("button"), del = el("button"); ed.appendChild(icon("edit")); del.appendChild(icon("trash"));
      ed.type = del.type = "button"; ed.title = "Edit"; del.title = "Delete"; ed.setAttribute("aria-label", "Edit " + c.label); del.setAttribute("aria-label", "Delete " + c.label);
      ed.onclick = () => editor(c);
      del.onclick = async () => {
        if (!confirm(`Delete “${c.label}”?`)) return;
        await fetch("/api/conditions/" + c.key, { method: "DELETE" }); selected.delete(c.key); persist(); await load();
      };
      a.append(ed, del); w.appendChild(a);
    }
    box.appendChild(w);
  });
  const add = el("button", "dcard add"); add.type = "button"; const pl = el("b"); pl.append(icon("plus"), "Add your own condition"); add.append(pl, el("span", "muted", "Set your own limits and foods to avoid"));
  add.onclick = () => editor(null); box.appendChild(add);
}

function editor(c) {
  const dlg = $("dlg"), st = {}, f = el("div", "form");
  Object.keys(opts.tags).forEach((t) => { st[t] = c ? (c.avoid.includes(t) ? "avoid" : c.limit.includes(t) ? "limit" : "") : ""; });
  const name = el("input", "full"); name.placeholder = "Condition name, e.g. Low-salt diet"; name.value = c ? c.label : ""; name.maxLength = 60; name.setAttribute("aria-label", "Condition name");
  const about = el("input", "full"); about.placeholder = "One line about it (optional)"; about.value = c ? c.about : ""; about.maxLength = 140; about.setAttribute("aria-label", "Description");
  const lg = el("div", "fgrid"), inputs = {};
  Object.entries(opts.limits).forEach(([k, lab]) => {
    const l = el("label", "small muted", "Max " + lab); const i = el("input", "full"); i.type = "number"; i.min = "0"; i.placeholder = "no limit"; i.value = c && c.limits[k] ? c.limits[k] : "";
    l.appendChild(i); lg.appendChild(l); inputs[k] = i;
  });
  const chips = el("div", "chips");
  Object.entries(opts.tags).forEach(([t, lab]) => {
    const b = el("button", "chip"); b.type = "button";
    const paint = () => { b.textContent = lab + (st[t] ? " · " + st[t] : ""); b.className = "chip" + (st[t] === "avoid" ? " avoid on-avoid" : st[t] === "limit" ? " limit on-limit" : ""); };
    b.onclick = () => { st[t] = { "": "limit", limit: "avoid", avoid: "" }[st[t]]; paint(); }; paint(); chips.appendChild(b);
  });
  const err = el("p", "note"); err.hidden = true;
  const save = el("button", "btn", "Save condition"), cancel = el("button", "btn alt", "Cancel"); save.type = cancel.type = "button";
  cancel.onclick = () => dlg.close();
  save.onclick = async () => {
    const limits = {}; Object.entries(inputs).forEach(([k, i]) => { if (i.value) limits[k] = Number(i.value); });
    const body = { key: c ? c.key : undefined, label: name.value, about: about.value, limits,
                   avoid: Object.keys(st).filter((t) => st[t] === "avoid"), limit: Object.keys(st).filter((t) => st[t] === "limit") };
    const r = await fetch("/api/conditions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const d = await r.json();
    if (!r.ok) { err.textContent = d.detail || "Could not save"; err.hidden = false; return; }
    selected.add(d.key); persist(); dlg.close(); await load();
  };
  const row = el("div", "row"); row.append(save, cancel);
  f.append(el("h2", "", c ? "Edit condition" : "Add your own condition"), name, about,
           el("h3", "", "Limits per serving (leave empty for none)"), lg,
           el("h3", "", "Foods to limit or avoid"), el("p", "muted small", "Tap a food type to cycle: limit, then avoid, then off."), chips, err, row);
  dlg.replaceChildren(f); dlg.showModal();
}

async function load() {
  try {
    [all, opts] = await Promise.all([api("/api/conditions"), api("/api/condition-options")]);
    $("status").textContent = all.length + " conditions available";
    selected = new Set([...selected].filter((k) => all.some((c) => c.key === k))); persist(); draw(); updateCta();
  } catch (e) { $("status").textContent = "Cannot reach the backend. Start it with: uvicorn backend.app:app"; }
}
$("filter").addEventListener("input", draw);
$("next").onclick = () => { persist(); location.href = "/scan"; };
load();
