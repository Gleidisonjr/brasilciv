// Comparar de 2 a 4 municípios lado a lado: uma barra por município em cada coluna numérica, por tema.
import { esc, fmtValue, unitOf } from "./model.js";
import { muniPicker, COMPARE_COLORS } from "./ui.js";
import { icon } from "../../ui/icon.js";

export function renderCompare(el, ctx) {
  const { model } = ctx;
  const list = ctx.compare;
  const full = list.length >= 4;
  el.innerHTML = `
    <div class="dd-chips">${list.map((m, k) => `<span class="dd-mchip" style="--c:${COMPARE_COLORS[k]}">
        <i></i><button class="dd-open" data-k="${k}" title="Abrir a ficha">${esc(m.name)} <span class="muted">${esc(m.uf)}</span></button>
        <button class="dd-x" data-k="${k}" aria-label="Tirar ${esc(m.name)} da comparação">✕</button></span>`).join("")}</div>
    <div class="dd-pick"></div>
    <p class="dd-hint">${full ? "Máximo de 4 municípios: tire um para trocar." : `Escolha de 2 a 4 municípios (${list.length} de 4).`}</p>
    <div class="dd-cmp-body"></div>`;
  muniPicker(el.querySelector(".dd-pick"), model, (m) => ctx.addCompare(m), { placeholder: "Adicionar município", disabled: full });
  el.querySelectorAll(".dd-x").forEach((b) => (b.onclick = () => ctx.removeCompare(+b.dataset.k)));
  el.querySelectorAll(".dd-open").forEach((b) => (b.onclick = () => { ctx.openFicha(list[+b.dataset.k], { fly: true }); ctx.setTab("ficha"); }));
  const body = el.querySelector(".dd-cmp-body");
  if (list.length < 2) {
    body.innerHTML = `<div class="dd-empty-state">${icon("layers", "⇆", { size: 28 })}<p>Adicione ${list.length ? "mais um município" : "dois municípios"} para comparar.</p>
      <p class="muted">Também dá para usar o botão “Comparar” da ficha de um município.</p></div>`;
    return;
  }
  const block = (f) => {
    const vals = list.map((m) => model.value(m, f.key));
    const nums = vals.filter((v) => typeof v === "number" && Number.isFinite(v));
    if (!nums.length) return "";
    const lo = Math.min(0, ...nums), hi = Math.max(0, ...nums);
    const span = hi - lo || 1;
    const u = unitOf(f);
    const best = Math.max(...nums);
    return `<div class="dd-cmp-row" title="${esc(f.description || f.label)}">
      <div class="dd-lbl">${esc(f.label)}${u ? ` <small class="muted">${esc(u)}</small>` : ""}</div>
      ${vals.map((v, k) => {
        const ok = typeof v === "number" && Number.isFinite(v);
        const left = ((Math.min(0, ok ? v : 0) - lo) / span) * 100, width = ok ? (Math.abs(v) / span) * 100 : 0;
        return `<div class="dd-cbar" style="--c:${COMPARE_COLORS[k]}">
          <span class="dd-ctrack"><i style="left:${left.toFixed(1)}%;width:${Math.max(ok ? 0.8 : 0, width).toFixed(1)}%"></i></span>
          <span class="dd-cval ${ok && v === best && nums.length > 1 ? "top" : ""}">${esc(fmtValue(f, v))}</span></div>`;
      }).join("")}
    </div>`;
  };
  const texts = model.texts.map((f) => `<div class="dd-cmp-row"><div class="dd-lbl">${esc(f.label)}</div>
    ${list.map((m, k) => `<div class="dd-cbar txt" style="--c:${COMPARE_COLORS[k]}"><i class="dot"></i><span>${esc(fmtValue(f, model.value(m, f.key)))}</span></div>`).join("")}</div>`).join("");
  body.innerHTML = (texts ? `<section class="cp-section dd-sec"><h3>${icon("pedia", "", { size: 14 })}Perfil</h3>${texts}</section>` : "")
    + model.grouped().map((g) => {
      const inner = g.fields.map(block).join("");
      return inner ? `<section class="cp-section dd-sec"><h3>${icon(g.theme.icon, "", { size: 14 })}${esc(g.theme.name)}</h3>${inner}</section>` : "";
    }).join("")
    + `<div class="cp-foot">Barras na mesma escala dentro de cada linha; o maior valor fica em destaque. Fonte: ${esc(model.vintage)}.</div>`;
}
