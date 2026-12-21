import { css } from "../color.js";
import { esc } from "../format.js";
import { isCapital } from "../world.js";
import { yieldGrid, amenities, industries, jobsByIndustry, gdpRow, popLine, growthSpan, showPanel, hidePanel } from "./infoPanel.js";

/**
 * ctx: {w, nation, onClose, onPedia, onState(stateIndex)}
 */
export function openCityPanel(city, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const owner = city.cell != null ? w.raw.owner[city.cell] : -1;
  const col = css(w.stateColor[owner] || [190, 190, 190]);

  // The city's states as links to their state panels.
  const states = (city.states || [])
    .map((abbr) => ({ abbr, i: w.raw.states.findIndex((s) => s.abbr === abbr) }))
    .map(({ abbr, i }) => (i >= 0 && ctx.onState
      ? `<button class="chip" data-state="${i}" title="Abrir ${esc(w.raw.states[i].name)}">${esc(abbr)}</button>`
      : `<span class="chip">${esc(abbr)}</span>`))
    .join("");

  const growth = growthSpan(city, n);

  showPanel({
    kind: "city",
    stripe: col,
    title: city.name,
    titleHtml: `${isCapital(city) ? `<span class="cap" title="Capital federal">★</span> ` : city.state_capital ? `<span class="cap" title="Capital estadual">☆</span> ` : ""}${esc(city.name)}`,
    sub: `${esc(city.full || "")}${states ? `<div class="chips">${states}</div>` : ""}`,
    headExtra: popLine(city, growth),
    sections: [
      { title: "Rendimentos", html: `<div class="yield-grid">${yieldGrid(nation, city.yields)}</div>` },
      { title: "Desenvolvimento", html: gdpRow(city) + amenities(city, n) },
      { title: "Empregos formais · onde as pessoas trabalham", html: jobsByIndustry(city, nation, 8) },
      { title: `Economia · valor adicionado por setor${city.gdp_by_industry_year ? ` (${city.gdp_by_industry_year})` : ""}`, html: industries(city, nation) },
    ],
    foot: `Fontes: PIB ${esc(String(city.gdp_year || ""))} e setores ${esc(String(city.gdp_by_industry_year || ""))} (IBGE); empregos: RAIS ${esc(String(city.jobs_year || ""))};
      população: estimativa ${esc(String(city.population_year || ""))}; desocupação, rendimento e ensino superior: Censo 2022; IDHM: Censo 2010.
      ×N em verde = a participação do setor é N vezes a do Brasil.`,
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
    },
  });
}

export const closeCityPanel = hidePanel;
