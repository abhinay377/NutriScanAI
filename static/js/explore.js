"use strict";
let rows = [], flt = "all";
function draw() {
  const q = $("q").value.trim().toLowerCase();
  const shown = rows.filter((r) => (flt === "all" || r.overall === flt) && r.food.toLowerCase().includes(q));
  $("count").textContent = shown.length + " dishes";
  $("grid").replaceChildren(...shown.map((r) => {
    const d = el("button", "dish"); d.type = "button";
    d.append(el("b", "", r.food), vbadge(r.overall),
             el("span", "muted small", `${r.kcal ?? "?"} kcal · ${r.carbs ?? "?"} g carbs · ${r.protein ?? "?"} g protein`));
    d.onclick = () => showFood(r.food); return d;
  }));
}
[["all", "All"], ["good", "Proceed"], ["limit", "Caution"], ["avoid", "Bad"]].forEach(([k, l]) => {
  const c = el("button", "chip" + (k === "all" ? " on" : ""), l); c.type = "button";
  c.onclick = () => { flt = k; document.querySelectorAll("#filters .chip").forEach((x) => x.classList.toggle("on", x === c)); draw(); }; $("filters").appendChild(c);
});
$("q").addEventListener("input", draw);
(async () => {
  if (!myConds().length) { location.replace("/"); return; }
  try { rows = await api("/api/assess_all?conditions=" + myConds().join(",")); draw(); }
  catch (e) { $("count").textContent = "Cannot reach the backend."; }
})();
