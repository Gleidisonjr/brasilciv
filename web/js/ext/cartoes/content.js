// Conteúdo dos cartões: escolhe indicadores, posições no ranking, destaques da lente e fontes, sempre lendo
// counties.json, states.json, lenses.json e sources.json dinamicamente (colunas e lentes novas entram sozinhas).
import { fmtValue, unitOf } from "../dados/model.js";
import { formatLensValue } from "../../ui/lenses.js";
import { int } from "../../format.js";

export const SITE = "https://gleidisonjr.github.io/brasilciv/";
export const SITE_LABEL = "gleidisonjr.github.io/brasilciv";

// Ordem de preferência dos indicadores do município; os que faltarem (ou sem valor) são pulados.
// Previsões e estimativas de modelo nunca entram no cartão de números (só dado oficial ou razão simples dele).
const MUNI_PREF = [
  "population", "income", "idhm", "work_income", "bachelors", "sewer", "ideb_2023", "unemployment", "broadband",
  "coleta_lixo_2024", "mortalidade_infantil_2025", "dependencia_transferencias", "land_km2",
];
// Correções de rótulo/fonte para colunas antigas cujo "source" em counties.json é genérico.
const FIX = { population: { label: "População (estimativa 2026)", source: "ibge_censo2022" } };
const isModel = (f, src) => /previs|estimativa \(modelo|prev_/i.test(`${f.key} ${f.label} ${src || ""}`);
// Razão calculada pelo projeto a partir de dados oficiais (marcada com * no cartão).
const isCalc = (f) => /÷|dividid|per capita|densidade/i.test(`${f.label || ""} ${f.description || ""}`);

/** Lente e coluna de mesmo id medem a mesma coisa? (homicidios_2025 é taxa na lente e contagem na coluna.) */
export function sameMeasure(field, lens) {
  if (!field || !lens) return false;
  const lu = String(lens.unit || ""), fu = String(field.unit || "");
  if (field.format === "int" && lens.format !== "int") return false;
  if (lens.format === "pct" && field.format !== "pct") return false;
  if (/por (1\.000|100|mil|10 mil)\b/.test(lu) && !/por/.test(fu)) return false;
  if (lens.format === "category" || field.format === "text") return false;
  return true;
}

// --- fontes ------------------------------------------------------------------------------------------------------
const SHORT = { ipea_idhm: "PNUD/Ipea/FJP", rais: "MTE (RAIS)", rais_2025: "MTE (RAIS)", mte_caged: "MTE (Novo CAGED)" };
const ED = { ibge_censo2022: "Censo 2022 e estimativa 2026" };
export function sourceShort(app, id) {
  const s = (app.data.sources || []).find((x) => x.id === id);
  if (!s) return id ? { org: id, ed: "", id } : null;
  let org = SHORT[id];
  if (!org) {
    const pub = String(s.publisher || "").split(/\s\(|,\s*via|\svia\s/)[0];
    const acr = String(s.publisher || "").split(/\(via|\(agreg|\(colet|, via| via /)[0].match(/\b[A-Z][A-Z]{2,}[A-Za-z]*\b/);
    org = acr ? acr[0] : pub.length <= 28 ? pub : s.title;
  }
  let ed = ED[id] || String(s.vintage || "").split(/[;(]/)[0].trim();
  if (ed.length > 34) ed = ed.slice(0, 33) + "…";
  return { org, ed, id };
}
export function sourcesLine(app, ids) {
  const seen = new Map();
  for (const id of ids) {
    const s = sourceShort(app, id);
    if (!s) continue;
    const k = s.org;
    if (!seen.has(k)) seen.set(k, new Set());
    if (s.ed) seen.get(k).add(s.ed);
  }
  return [...seen].map(([org, eds]) => (eds.size ? `${org} (${[...eds].join("; ")})` : org)).join(" · ");
}

// --- município --------------------------------------------------------------------------------------------------
export function muniContent(app, model, m, n = 8) {
  const lensById = app.lensById;
  const srcOf = (f) => FIX[f.key]?.source || (lensById.get(f.key) && sameMeasure(f, lensById.get(f.key)) ? lensById.get(f.key).source : f.source);
  const byKey = new Map(model.numeric.map((f) => [f.key, f]));
  const pick = [];
  const push = (f) => {
    if (!f || pick.includes(f) || isModel(f, srcOf(f))) return;
    const v = model.value(m, f.key);
    if (typeof v !== "number" || !Number.isFinite(v)) return;
    pick.push(f);
  };
  MUNI_PREF.forEach((k) => push(byKey.get(k)));
  // Faltando indicadores (colunas renomeadas), completa com outras colunas numéricas de taxa ou nota.
  for (const f of model.numeric) if (pick.length < n && f.format !== "int" && f.format !== "money") push(f);
  const items = pick.slice(0, n).map((f) => {
    const v = model.value(m, f.key);
    const r = model.rank(m, f);
    return {
      key: f.key, label: FIX[f.key]?.label || f.label, value: fmtValue(f, v), unit: unitOf(f), calc: isCalc(f), source: srcOf(f),
      rank: r && { nat: r.nat, natN: r.natN, sub: r.uf, subN: r.ufN, subName: m.uf, pct: r.pct },
    };
  });
  const st = (app.data.states || []).find((s) => s.abbr === m.uf);
  return {
    kind: "muni", kicker: "Município em números", title: m.name,
    sub: `${st?.name || m.uf} · código IBGE ${m.geoid}`,
    items, sources: sourcesLine(app, items.map((x) => x.source)),
    note: "Posição: 1º = maior valor entre os municípios com dado." + (items.some((x) => x.calc) ? " * razão calculada pelo brasilciv a partir dos dados oficiais." : ""),
    link: `${SITE}#dados=ficha.${m.geoid}`,
    highlight: { geoid: m.geoid, uf: m.uf, cell: m.cell },
    file: `brasilciv-${slug(m.name)}-${m.uf.toLowerCase()}`,
  };
}

// --- UF -----------------------------------------------------------------------------------------------------------
// states.json tem um contrato fixo; cada campo diz de onde vem. "calc" = razão feita pelo projeto.
const UF_FIELDS = [
  { key: "population", label: "População (estimativa 2026)", format: "int", source: "ibge_censo2022" },
  { key: "gdp", label: "PIB 2023", format: "money", source: "ibge_pib" },
  { key: "_gdppc", label: "PIB per capita", format: "money", source: "ibge_pib", calc: true, get: (s) => (s.gdp && s.population ? s.gdp / s.population : null) },
  { key: "idhm", label: "IDHM 2010", format: "float", source: "ipea_idhm" },
  { key: "work_income", label: "Rendimento do trabalho 2022", format: "money", unit: "R$ por mês", source: "ibge_censo2022" },
  { key: "bachelors", label: "Ensino superior 2022", format: "pct", source: "ibge_censo2022" },
  { key: "unemployment", label: "Desocupação 2022", format: "pct", source: "ibge_censo2022" },
  { key: "formal_jobs", label: "Empregos formais 2024", format: "int", unit: "vínculos", source: "rais" },
];
export function ufContent(app, model, abbr, n = 8) {
  const states = app.data.states || [];
  const s = states.find((x) => x.abbr === abbr);
  if (!s) return null;
  const val = (f, x) => { const v = f.get ? f.get(x) : x[f.key]; return typeof v === "number" && Number.isFinite(v) ? v : null; };
  const items = [];
  for (const f of UF_FIELDS) {
    const v = val(f, s);
    if (v == null) continue;
    const all = states.map((x) => val(f, x)).filter((x) => x != null);
    const gt = all.filter((x) => x > v).length, le = all.length - gt;
    items.push({
      key: f.key, label: FIX[f.key]?.label || f.label, value: fmtValue(f, v), unit: f.unit && f.format !== "money" ? f.unit : f.format === "money" && f.unit ? f.unit.replace(/^R\$\s*/, "") : "",
      calc: !!f.calc, source: f.source, rank: { nat: gt + 1, natN: all.length, pct: all.length > 1 ? (le - 1) / (all.length - 1) : 1 },
    });
    if (items.length >= n) break;
  }
  const nMuni = model ? model.munis.filter((m) => m.uf === abbr).length : 0;
  return {
    kind: "uf", kicker: "Estado em números", title: s.name,
    sub: `${abbr}${nMuni ? ` · ${int(nMuni)} municípios` : ""} · código IBGE ${s.fips}`,
    items, sources: sourcesLine(app, items.map((x) => x.source)),
    note: "Posição: 1º = maior valor entre as 27 UFs." + (items.some((x) => x.calc) ? " * PIB 2023 ÷ população estimada de 2026 (cálculo do brasilciv)." : ""),
    link: `${SITE}#state=${s.fips}`,
    highlight: { uf: abbr },
    file: `brasilciv-${abbr.toLowerCase()}`,
  };
}

// --- lente ----------------------------------------------------------------------------------------------------------
export function lensContent(app, model, lens, n = 5) {
  const group = (app.data.lenses?.groups || []).find((g) => g.id === lens?.group)?.name;
  if (!lens) {
    return { kind: "lens", lens: null, kicker: "Mapa", title: "Terreno do Brasil", sub: "Relevo, biomas e rios na grade hexagonal",
      top: [], sources: sourcesLine(app, ["etopo", "modis_igbp", "natural_earth"]), link: SITE, file: "brasilciv-terreno", note: "" };
  }
  let top = [], topNote = "";
  const field = model?.fields.find((f) => f.key === lens.id);
  if (lens.format === "category") {
    topNote = "";
  } else if (field && model && sameMeasure(field, lens)) {
    const j = model.idx[lens.id];
    const rows = model.munis.filter((m) => typeof m.row[j] === "number" && Number.isFinite(m.row[j]));
    rows.sort((a, b) => b.row[j] - a.row[j]);
    top = rows.slice(0, n).map((m, k) => ({ k: k + 1, name: m.name, uf: m.uf, value: fmtValue(field, m.row[j]), cell: m.cell, geoid: m.geoid }));
    topNote = `Maiores valores entre ${int(rows.length)} municípios com dado`;
  } else {
    topNote = "Valores por hex: esta lente não tem coluna equivalente por município, então não há ranking de municípios.";
  }
  const model_ = /previs|brasilciv/.test(lens.source || "") && /previs/i.test(`${lens.id} ${lens.name}`);
  return {
    kind: "lens", lens, kicker: `Lente${group ? " · " + group : ""}`, title: lens.name, sub: "",
    description: lens.description || "", top, topNote,
    warn: model_ ? "Estimativa de modelo do brasilciv, não é dado oficial." : "",
    sources: sourcesLine(app, [lens.source].filter(Boolean)),
    link: `${SITE}#lens=${encodeURIComponent(lens.id)}`,
    file: `brasilciv-lente-${slug(lens.id)}`,
    fmt: (v) => formatLensValue(lens, v),
  };
}

export const slug = (s) => String(s).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
