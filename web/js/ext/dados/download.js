// Baixar dados em CSV (ponto e vírgula, vírgula decimal, UTF-8 com BOM: abre direto no Excel em português).
import { esc, downloadCsv, lensValueForMuni, slug } from "./model.js";
import { icon } from "../../ui/icon.js";
import { int } from "../../format.js";

export function lensCsv(ctx, lens) {
  const { model } = ctx;
  const cat = lens.format === "category";
  const unit = lens.unit ? ` (${lens.unit})` : "";
  const header = ["codigo_ibge", "municipio", "uf", `${lens.name}${unit}`, "origem_do_valor"];
  if (cat) header.splice(4, 0, "classe");
  const rows = model.munis.map((m) => {
    const { v, from } = lensValueForMuni(model, lens, m);
    // Lente de categorias: o valor pode vir como índice (hex) ou como o nome da categoria (coluna do município).
    const k = !cat || v == null ? null : typeof v === "number" ? Math.round(v) : lens.categories?.findIndex((c) => c.name === v);
    const r = [m.geoid, m.name, m.uf, cat ? (v == null ? "" : lens.categories?.[k]?.name ?? v) : v, from === "hex" ? "hex do município" : from];
    if (cat) r.splice(4, 0, k == null || k < 0 ? "" : k);
    return r;
  });
  return { header, rows, filename: `brasilciv-lente-${slug(lens.id.replace(/[:+]/g, "-"))}.csv` };
}

export function tableCsv(ctx) {
  const { model } = ctx;
  return { header: model.columns, rows: model.munis.map((m) => m.row), filename: "brasilciv-municipios.csv" };
}

export function dictCsv(ctx) {
  const { model, app } = ctx;
  const src = new Map((app.data.sources || []).map((s) => [s.id, s]));
  return {
    header: ["coluna", "rotulo", "unidade", "formato", "fonte", "descricao"],
    rows: model.fields.map((f) => [f.key, f.label, f.unit || "", f.format || "", src.get(f.source)?.title || f.source || "", f.description || ""]),
    filename: "brasilciv-municipios-dicionario.csv",
  };
}

export function renderDownload(el, ctx) {
  const { app, model } = ctx;
  const lens = app.state.lens;
  const hasLens = !!(lens && Array.isArray(lens.values));
  el.innerHTML = `
    <section class="cp-section dd-sec">
      <h3>${icon("layers", "", { size: 14 })}Lente atual por município</h3>
      ${hasLens ? `<p class="dd-p">${icon(lens.icon || "layers", lens.emoji || "", { size: 14 })} <b>${esc(lens.name)}</b> para os ${int(model.munis.length)} municípios
        (código IBGE, nome, UF, valor). Quando a lente tem uma coluna de mesmo nome na tabela, o valor é o do município; senão, o do hex onde fica o município.</p>`
        : `<p class="dd-p muted">Nenhuma lente ligada: escolha uma lente no mapa (botão “Lentes”) para baixar os valores dela.</p>`}
      <button class="btn dd-dl-lens" ${hasLens ? "" : "disabled"}><span aria-hidden="true">⬇</span><span>Baixar CSV da lente</span></button>
    </section>
    <section class="cp-section dd-sec">
      <h3>${icon("pedia", "", { size: 14 })}Tabela dos municípios</h3>
      <p class="dd-p">Todas as ${model.columns.length} colunas de counties.json para os ${int(model.munis.length)} municípios (${esc(model.vintage)}). O dicionário traz o rótulo, a unidade e a fonte de cada coluna.</p>
      <div class="dd-actions">
        <button class="btn dd-dl-table"><span aria-hidden="true">⬇</span><span>Baixar tabela (CSV)</span></button>
        <button class="btn dd-dl-dict"><span aria-hidden="true">⬇</span><span>Dicionário das colunas</span></button>
      </div>
    </section>
    <p class="cp-foot">Arquivos CSV separados por ponto e vírgula, com vírgula decimal e acentos em UTF-8: abrem direto no Excel ou no LibreOffice em português. Percentuais vêm como fração (0,25 = 25%).</p>`;
  const go = (f) => () => { const c = f(); downloadCsv(c.filename, c.header, c.rows); app.ui.toast?.(`Baixando ${c.filename}`); };
  if (hasLens) el.querySelector(".dd-dl-lens").onclick = go(() => lensCsv(ctx, lens));
  el.querySelector(".dd-dl-table").onclick = go(() => tableCsv(ctx));
  el.querySelector(".dd-dl-dict").onclick = go(() => dictCsv(ctx));
}
