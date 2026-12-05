"use strict";
const $ = (id) => document.getElementById(id);
const store = {
  get(k, d) { try { const v = JSON.parse(localStorage.getItem(k)); return v === null ? d : v; } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} },
};
const VI = { good: "check", limit: "alert", avoid: "ban" };      // verdict -> icon name
const WORD = { good: "PROCEED", limit: "CAUTION", avoid: "BAD" };
const NUT = [["kcal", "kcal"], ["protein", "protein g"], ["carbs", "carbs g"], ["sugar", "sugar g"],
             ["fat", "fat g"], ["fiber", "fibre g"], ["sodium", "sodium mg"]];
const num = (v) => (Math.round(v * 10) / 10).toString();
const myConds = () => store.get("ns_conds", []);
function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}
async function api(path) { const r = await fetch(path); if (!r.ok) throw new Error((await r.json()).detail || r.statusText); return r.json(); }

/* ---------- icons + app shell (sidebar on desktop, tab bar on phones) ---------- */
const PATHS = {
  home: "M3 11l9-8 9 8v9a2 2 0 0 1-2 2h-4v-6H9v6H5a2 2 0 0 1-2-2z",
  scan: "M4 8h3l2-3h6l2 3h3v11H4zM12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  explore: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
  compare: "M6 20V10M12 20V4M18 20v-7",
  history: "M12 7v5l3 2M3 12a9 9 0 1 0 3-6.7M3 4v5h5",
  heart: "M12 21s-7-4.5-9.5-9A5.5 5.5 0 0 1 12 6a5.5 5.5 0 0 1 9.5 6c-2.5 4.5-9.5 9-9.5 9z",
  check: "M22 11.1V12a10 10 0 1 1-5.9-9.1M22 4L12 14l-3-3",
  alert: "M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01",
  ban: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM15 9l-6 6M9 9l6 6",
  leaf: "M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.500-4.800 10-10 10zM2 21c0-3 1.900-5.400 5.100-6C9.500 14.500 12 13 13 12",
  contrast: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 2v20",
  plus: "M12 5v14M5 12h14", edit: "M12 20h9M16.500 3.500a2.100 2.100 0 0 1 3 3L7 19l-4 1 1-4z",
  trash: "M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6",
  x: "M18 6L6 18M6 6l12 12", arrow: "M5 12h14M12 5l7 7-7 7",
  award: "M12 15a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM8.200 13.900L7 23l5-3 5 3-1.200-9.100",
  upload: "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12",
  share: "M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M16 6l-4-4-4 4M12 2v13",
  utensils: "M3 2v7a3 3 0 0 0 3 3v10M9 2v7a3 3 0 0 1-3 3M19 22V2c-3 2-4 5-4 9 0 2 1 3 4 3",
  scale: "M12 3v18M5 7h14M5 7l-3 7a3 3 0 0 0 6 0zM19 7l-3 7a3 3 0 0 0 6 0z",
};
const vsvg = (level) => icon(VI[level] || "alert");
function vbadge(level) { const b = el("span", "pill " + level); b.append(vsvg(level), WORD[level]); return b; }
function vglyph(level) { const s = el("span", "vicon"); s.appendChild(vsvg(level)); return s; }
function vsummary(c) { const s = el("summary"); s.append(vsvg(c.level), `${c.verdict} - ${c.label}`); return s; }
function icon(name) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "i");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", PATHS[name]); s.appendChild(p); return s;
}
const NAV = [["home", "/home", "Home"], ["scan", "/scan", "Scan food"], ["explore", "/explore", "Explore"],
             ["compare", "/compare", "Compare"], ["history", "/history", "History"], ["heart", "/", "My conditions"]];
function shell() {
  const page = document.body.dataset.page, main = document.querySelector("main");
  const app = el("div", "app"), side = el("nav", "side"), content = el("div", "content"), tabs = el("nav", "tabs");
  const brand = el("a", "brand"); brand.href = "/home"; const lg = el("span", "logo"); lg.appendChild(icon("leaf")); brand.append(lg, el("b", "", "NutriScan AI"));
  side.append(brand);
  NAV.forEach(([ic, href, label], i) => {
    const a = el("a", "nav" + (ic === page || (page === "profile" && ic === "heart") ? " on" : "")); a.href = href; a.append(icon(ic), el("span", "", label)); side.appendChild(a);
    if (i < 5) { const t = el("a", ic === page ? "on" : ""); t.href = href; t.append(icon(ic), el("span", "", label.replace(" food", ""))); tabs.appendChild(t); }
  });
  side.append(el("div", "grow"), el("small", "", "General guidance only, not medical advice. Follow your doctor’s plan."));
  const top = el("header", "top"), t = el("div"), th = el("button", "icon");
  t.append(el("h1", "", document.body.dataset.title), el("p", "", document.body.dataset.sub || ""));
  th.appendChild(icon("contrast")); th.id = "theme"; th.type = "button"; th.setAttribute("aria-label", "Toggle dark mode");
  top.append(t, th); content.append(top, main); app.append(side, content); document.body.append(app, tabs);
  const dlg = el("dialog"); dlg.id = "dlg"; document.body.appendChild(dlg);
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
  th.onclick = () => {
    const cur = document.documentElement.dataset.theme, dark = cur ? cur === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    const v = dark ? "light" : "dark"; document.documentElement.dataset.theme = v; store.set("ns_theme", v);
  };
}
if (store.get("ns_theme", null)) document.documentElement.dataset.theme = store.get("ns_theme", null);
shell();

/* ---------- shared result renderer (used in pop-ups on Explore / History) ---------- */
function detail(r) {
  const d = el("div"), v = el("div", "verdict " + r.overall), w = el("div");
  w.append(el("div", "vword", WORD[r.overall] || r.verdict), el("div", "", r.headline.replace(/^[A-Z]+ - /, "")));
  v.append(vglyph(r.overall), w);
  d.append(v, el("h3", "", r.food + (r.servings !== 1 ? ` · ${num(r.servings)}× portion` : "")));
  if (r.nutrition) {
    const g = el("div", "grid");
    NUT.forEach(([k, lab]) => { const s = el("div", "stat"); s.append(el("b", "", num(r.nutrition[k])), el("span", "muted small", lab)); g.appendChild(s); });
    d.appendChild(g);
  }
  Object.values(r.conditions).forEach((c) => {
    const x = el("details", "cond " + c.level); x.open = c.level !== "good"; x.appendChild(vsummary(c));
    const ul = el("ul"); c.reasons.forEach((t) => ul.appendChild(el("li", "", t))); x.append(ul, el("div", "muted small", "Tip: " + c.tips.join(" "))); d.appendChild(x);
  });
  return d;
}
async function showFood(food, conds, servings) {
  const dlg = $("dlg"), close = el("button", "btn alt", "Close"); close.type = "button"; close.onclick = () => dlg.close();
  const q = new URLSearchParams({ food, conditions: (conds || myConds()).join(","), servings: servings || 1 });
  dlg.replaceChildren(detail(await api("/api/assess?" + q)), el("div", "row")); dlg.lastChild.appendChild(close); dlg.showModal();
}
function logCheck(r) {          // every verdict is saved for History + Home
  const h = store.get("ns_hist", []);
  h.unshift({ food: r.food, level: r.overall, ts: Date.now(), conds: myConds(), kcal: r.nutrition ? r.nutrition.kcal : null });
  store.set("ns_hist", h.slice(0, 60));
}

document.querySelectorAll("[data-i]").forEach((n) => n.prepend(icon(n.dataset.i)));
