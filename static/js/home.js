"use strict";
const hh = new Date().getHours();
$("hello").textContent = hh < 12 ? "Good morning" : hh < 18 ? "Good afternoon" : "Good evening";
(async () => {
  const mine = myConds();
  if (!mine.length) { $("mineText").textContent = "Choose your health conditions to get personal verdicts."; $("edit").textContent = "Choose conditions"; return; }
  try {
    const all = await api("/api/conditions"), picked = all.filter((c) => mine.includes(c.key));
    $("mine").replaceChildren(...picked.map((c) => el("span", "tag", c.label)));
    $("mineText").textContent = "Every food is checked against:";
    $("watch").replaceChildren(...picked.map((c) => { const li = el("li"); li.append(el("b", "", c.label + ": "), c.watch); return li; }));
  } catch (e) {}
})();
const hist = store.get("ns_hist", []), n = { good: 0, limit: 0, avoid: 0 };
hist.forEach((h) => { if (n[h.level] !== undefined) n[h.level]++; });
const tot = hist.length, pc = (k) => (tot ? (n[k] / tot) * 100 : 0);
$("donut").style.background = tot ? `conic-gradient(var(--ok) 0 ${pc("good")}%, var(--warn) 0 ${pc("good") + pc("limit")}%, var(--bad) 0)` : "var(--line)";
$("donutN").textContent = tot;
$("legend").replaceChildren(...[["good", "PROCEED"], ["limit", "CAUTION"], ["avoid", "BAD"]].map(([k, w]) => el("span", "pill " + k, `${w}: ${n[k]}`)));
const rec = $("recent");
if (!hist.length) { const e = el("div", "empty"); const ic = el("div", "big"); ic.appendChild(icon("utensils")); e.append(ic, el("p", "", "No checks yet. Scan your first food!")); rec.replaceChildren(e); }
else rec.replaceChildren(...hist.slice(0, 4).map((h) => {
  const it = el("button", "item"); it.type = "button"; const nm = el("div", "nm");
  nm.append(el("b", "", h.food), el("span", "muted small", new Date(h.ts).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })));
  const vi = el("span", "vi " + h.level); vi.appendChild(vsvg(h.level)); it.append(vi, nm, vbadge(h.level));
  it.onclick = () => showFood(h.food, h.conds); return it;
}));
