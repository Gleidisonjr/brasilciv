// Ficha completa do município: todas as colunas de counties.json, por tema, com a posição no Brasil e no estado.
import { esc, fmtValue, unitOf } from "./model.js";
import { muniPicker, track } from "./ui.js";
import { icon } from "../../ui/icon.js";
import { int } from "../../format.js";

const ord = (n) => `${int(n)}º`;

export function renderFicha(el, ctx) {
  const { model, app } = ctx;
  const m = ctx.ficha;
  el.innerHTML = `<div class="dd-pick"></div>
    <p class="dd-hint">${app.isMobile() ? "Toque" : "Clique"} num hex do mapa ou busque pelo nome para abrir a ficha.</p>
    <div class="dd-ficha"></div>`;
  muniPicker(el.querySelector(".dd-pick"), model, (x) => ctx.openFicha(x, { fly: true }), { placeholder: "Buscar município" });
  const box = el.querySelector(".dd-ficha");
  if (!m) {
    box.innerHTML = `<div class="dd-empty-state">${icon("search", "🔎", { size: 28 })}<p>Nenhum município escolhido.</p>
      <p class="muted">A ficha mostra as ${model.numeric.length + model.texts.length} colunas dos ${int(model.munis.length)} municípios, agrupadas por tema, com a posição de cada número no Brasil e no estado.</p></div>`;
    return;
  }
  const city = m.city ? app.cityById.get(m.city) : null;
  const stName = (app.data.states || []).find((s) => s.abbr === m.uf)?.name || m.uf;
  const here = m.cell != null ? model.atCell(m.cell).filter((o) => o !== m) : [];
  const texts = model.texts.map((f) => ({ f, v: model.value(m, f.key) })).filter((x) => x.v != null && x.v !== "");
  const rows = (fields) => fields.map((f) => {
    const v = model.value(m, f.key);
    const r = model.rank(m, f);
    const u = unitOf(f);
    const good = f.higher_is === "good" ? "good" : f.higher_is === "bad" ? "bad" : "";
    const cls = r && good ? (r.pct >= 0.5 ? (good === "good" ? "good" : "bad") : (good === "good" ? "bad" : "good")) : "";
    const med = model.median(f);
    return `<div class="dd-row" title="${esc(f.description || f.label)}">
      <span class="dd-lbl">${esc(f.label)}</span>
      <span class="dd-val">${esc(fmtValue(f, v))}${u && v != null ? ` <small class="muted">${esc(u)}</small>` : ""}</span>
      ${r ? `${track(r.pct, cls)}
      <span class="dd-rank">${ord(r.nat)} de ${int(r.natN)} no Brasil · ${ord(r.uf)} de ${int(r.ufN)} em ${esc(m.uf)}${med != null ? ` · mediana ${esc(fmtValue(f, med))}` : ""}</span>` : `<span class="dd-rank muted">sem dado</span>`}
    </div>`;
  }).join("");
  const sections = model.grouped().map((g) => `<section class="cp-section dd-sec">
      <h3>${icon(g.theme.icon, "", { size: 14 })}${esc(g.theme.name)}</h3>${rows(g.fields)}</section>`).join("");

  box.innerHTML = `
    <div class="cp-head dd-head-muni"><span class="stripe" style="background:#c9a45c"></span>
      <div class="cp-kind">Município · ${esc(stName)}</div>
      <h2 class="cp-name">${esc(m.name)}</h2>
      <div class="cp-full">Código IBGE ${esc(m.geoid)}${city ? ` · na região de <a href="#" class="dd-city" data-city="${esc(city.id)}">${esc(city.name)}</a>` : ""}</div>
      ${texts.map((x) => `<div class="cp-full">${esc(x.f.label)}: <b>${esc(fmtValue(x.f, x.v))}</b></div>`).join("")}
      <div class="dd-actions">
        <button class="btn dd-fly">${icon("map", "🗺️", { size: 13 })}<span>Ver no mapa</span></button>
        <button class="btn dd-cmp" ${ctx.compare.includes(m) || ctx.compare.length >= 4 ? "disabled" : ""}>${icon("layers", "⇆", { size: 13 })}<span>${ctx.compare.includes(m) ? "Na comparação" : "Comparar"}</span></button>
      </div>
    </div>
    ${here.length ? `<div class="dd-here"><span class="muted">Também neste hex:</span> ${here.slice(0, 8).map((o) =>
      `<button class="dd-chip" data-geoid="${esc(o.geoid)}">${esc(o.name)}</button>`).join("")}</div>` : ""}
    ${sections}
    <div class="cp-foot">Fonte: ${esc(model.vintage)}. Posição: 1º = maior valor entre os municípios com dado. A barra mostra onde o município fica entre todos os do Brasil.</div>`;
  box.querySelector(".dd-fly").onclick = () => ctx.flyToMuni(m);
  app.emit?.("dados:ficha", { el: box.querySelector(".dd-actions"), geoid: m.geoid }); // gancho: ext/relatorio
  box.querySelector(".dd-cmp").onclick = () => { ctx.addCompare(m); ctx.setTab("comparar"); };
  box.querySelector(".dd-city")?.addEventListener("click", (e) => { e.preventDefault(); app.selectCity(city.id); });
  box.querySelectorAll(".dd-chip").forEach((b) => (b.onclick = () => ctx.openFicha(model.byGeoid.get(b.dataset.geoid))));
}
