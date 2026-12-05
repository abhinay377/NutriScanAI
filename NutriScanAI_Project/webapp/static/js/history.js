"use strict";
let hist = store.get("ns_hist", []), flt = "all";
function draw() {
  const shown = hist.filter((h) => flt === "all" || h.level === flt), box = $("list");
  $("clear").hidden = !hist.length;
  if (!shown.length) { const e = el("div", "empty"); const ic = el("div", "big"); ic.appendChild(icon("history")); e.append(ic, el("p", "", hist.length ? "Nothing in this filter." : "Your checked foods will appear here."));
    if (!hist.length) { const a = el("a", "btn", "Scan a food"); a.href = "/scan"; e.appendChild(a); } box.replaceChildren(e); return; }
  box.replaceChildren(...shown.map((h) => {
    const it = el("div", "item"), nm = el("button", "nm x"); nm.type = "button"; nm.style.textAlign = "left"; nm.style.color = "var(--ink)";
    nm.append(el("b", "", h.food), el("span", "muted small", new Date(h.ts).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) + (h.kcal ? ` · ${h.kcal} kcal` : "")));
    nm.onclick = () => showFood(h.food, h.conds);
    const del = el("button", "x"); del.appendChild(icon("x")); del.type = "button"; del.title = "Remove"; del.setAttribute("aria-label", "Remove " + h.food);
    del.onclick = () => { hist = hist.filter((x) => x !== h); store.set("ns_hist", hist); draw(); };
    const vi = el("span", "vi " + h.level); vi.appendChild(vsvg(h.level)); it.append(vi, nm, vbadge(h.level), del); return it;
  }));
}
[["all", "All"], ["good", "Proceed"], ["limit", "Caution"], ["avoid", "Bad"]].forEach(([k, l]) => {
  const c = el("button", "chip" + (k === "all" ? " on" : ""), l); c.type = "button";
  c.onclick = () => { flt = k; document.querySelectorAll("#filters .chip").forEach((x) => x.classList.toggle("on", x === c)); draw(); }; $("filters").appendChild(c);
});
$("clear").onclick = () => { hist = []; store.set("ns_hist", hist); draw(); };
draw();
