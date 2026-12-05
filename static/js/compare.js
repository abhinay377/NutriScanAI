"use strict";
const LOWER = ["kcal", "carbs", "sugar", "fat", "sodium"], HIGHER = ["protein", "fiber"];
(async () => { if (!myConds().length) { location.replace("/"); return; }
  try { $("dishes").replaceChildren(...(await api("/api/dishes")).map((n) => { const o = el("option"); o.value = n; return o; })); } catch (e) {} })();
$("go").onclick = async () => {
  const names = ["a", "b", "c"].map((k) => $(k).value.trim()).filter(Boolean);
  if (names.length < 2) { $("out").replaceChildren(el("p", "note", "Enter at least two foods to compare.")); return; }
  const mine = myConds().join(",");
  const res = await Promise.all(names.map((f) => api("/api/assess?" + new URLSearchParams({ food: f, conditions: mine })))); 
  const score = (r) => Object.values(r.conditions).reduce((a, c) => a + { good: 0, limit: 1, avoid: 3 }[c.level], 0);
  const best = res.reduce((a, r) => (score(r) < score(a) ? r : a), res[0]);
  const t = el("table", "cmp"), head = el("tr"); head.appendChild(el("th"));
  res.forEach((r) => head.appendChild(el("th", "", r.food))); t.appendChild(head);
  const row = (label, cells) => { const tr = el("tr"); tr.appendChild(el("td", "", label)); cells.forEach((c) => tr.appendChild(c)); t.appendChild(tr); };
  row("Overall", res.map((r) => { const td = el("td"); td.appendChild(vbadge(r.overall)); return td; }));
  [...LOWER, ...HIGHER].forEach((k) => {
    const vals = res.map((r) => (r.nutrition ? r.nutrition[k] : null)), ok = vals.filter((v) => v !== null);
    const win = ok.length ? (LOWER.includes(k) ? Math.min(...ok) : Math.max(...ok)) : null;
    row(k === "fiber" ? "fibre g" : k, vals.map((v) => el("td", v !== null && v === win && ok.length > 1 && new Set(ok).size > 1 ? "best" : "", v === null ? "?" : num(v))));
  });
  Object.keys(res[0].conditions).forEach((c) => row(res[0].conditions[c].label, res.map((r) => {
    const td = el("td"); td.appendChild(vbadge(r.conditions[c].level)); return td; })));
  const w = el("div", "verdict " + best.overall); const tro = el("span", "vicon"); tro.appendChild(icon("award")); w.append(tro, el("div", "vword", best.food), el("div", "", "Best choice for your conditions"));
  const wrap = el("div", "tablewrap"); wrap.appendChild(t); $("out").replaceChildren(w, wrap, el("p", "muted small", "Green cells are the best value in that row (lower is better, except protein and fibre)."));
};
