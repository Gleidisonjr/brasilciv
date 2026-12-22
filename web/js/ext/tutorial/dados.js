// Contexto de dados das Histórias guiadas: funções descritivas simples (soma, mediana, razão, ranking) sobre a
// tabela de municípios que o app já carrega (app.loadCounties()). Nenhum número é escrito à mão nas histórias:
// cada texto pede um valor a este contexto e recebe-o já formatado em português.
//
// Só usa APIs do app (loadCounties, data.states, w.raw), nunca nomes de arquivo, para continuar funcionando se o
// formato em disco mudar.
import { compact, int as fmtInt } from "../../format.js";

export const REGIOES = {
  N: { nome: "Norte", ufs: ["AC", "AM", "AP", "PA", "RO", "RR", "TO"] },
  NE: { nome: "Nordeste", ufs: ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"] },
  SE: { nome: "Sudeste", ufs: ["ES", "MG", "RJ", "SP"] },
  S: { nome: "Sul", ufs: ["PR", "RS", "SC"] },
  CO: { nome: "Centro-Oeste", ufs: ["DF", "GO", "MS", "MT"] },
};
const UF_REGIAO = Object.fromEntries(Object.entries(REGIOES).flatMap(([r, x]) => x.ufs.map((u) => [u, r])));

const dec = (v, d = 1) => (v == null || !Number.isFinite(v) ? "–" : v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }));

/** Formatadores (todos devolvem texto; valor ausente → "–"). */
export const F = {
  int: (v) => (v == null || !Number.isFinite(v) ? "–" : fmtInt(v)),
  compacto: (v) => (v == null || !Number.isFinite(v) ? "–" : compact(v)),
  reais: (v) => (v == null || !Number.isFinite(v) ? "–" : "R$ " + compact(v)),
  reaisInt: (v) => (v == null || !Number.isFinite(v) ? "–" : "R$ " + fmtInt(v)),
  dolares: (v) => (v == null || !Number.isFinite(v) ? "–" : "US$ " + compact(v)),
  pct: (v, d = 1) => (v == null || !Number.isFinite(v) ? "–" : dec(v * 100, d) + "%"), // fração → %
  dec,
  km2: (v) => (v == null || !Number.isFinite(v) ? "–" : fmtInt(v) + " km²"),
  vezes: (v) => (v == null || !Number.isFinite(v) ? "–" : dec(v, 1).replace(/,0$/, "") + " vezes"),
};

/**
 * Monta o contexto D a partir da tabela de municípios. Aceita {columns, rows} (linhas em lista) ou uma lista de
 * objetos. Filtros aceitos em todas as funções: null (Brasil), "MT" (uma UF), ["MT","GO"] (várias UFs),
 * {regiao: "CO"}, {ufs: [...]}, ou uma função (linha) → bool.
 */
export function createContext(app, file) {
  let cols, rows;
  if (Array.isArray(file?.rows) && Array.isArray(file?.columns)) {
    cols = file.columns;
    rows = file.rows;
  } else if (Array.isArray(file) && file.length && typeof file[0] === "object") {
    cols = Object.keys(file[0]);
    rows = file.map((o) => cols.map((k) => o[k]));
  } else throw new Error("tabela de municípios indisponível");
  const ci = Object.fromEntries(cols.map((k, i) => [k, i]));
  const ufCol = ci.state ?? ci.uf;
  const fields = Object.fromEntries((file.fields || []).map((f) => [f.key, f]));

  const num = (v) => (typeof v === "number" && Number.isFinite(v) ? v : null);
  const get = (r, k) => {
    if (typeof k === "function") return k(r, getRaw);
    return num(r[ci[k]]);
  };
  const getRaw = (r, k) => r[ci[k]];
  const has = (k) => typeof k === "function" || ci[k] != null;

  function pred(f) {
    if (f == null) return () => true;
    if (typeof f === "function") return (r) => f(r, getRaw);
    if (typeof f === "string") return (r) => r[ufCol] === f;
    if (Array.isArray(f)) { const s = new Set(f); return (r) => s.has(r[ufCol]); }
    if (f.regiao) { const s = new Set(REGIOES[f.regiao].ufs); return (r) => s.has(r[ufCol]); }
    if (f.ufs) { const s = new Set(f.ufs); return (r) => s.has(r[ufCol]); }
    return () => true;
  }
  const linhas = (f) => rows.filter(pred(f));
  const valores = (k, f) => {
    if (!has(k)) return [];
    const out = [];
    for (const r of linhas(f)) { const v = get(r, k); if (v != null) out.push(v); }
    return out;
  };

  function soma(k, f) {
    const v = valores(k, f);
    return v.length ? v.reduce((a, b) => a + b, 0) : null;
  }
  function mediana(k, f) {
    const v = valores(k, f).sort((a, b) => a - b);
    if (!v.length) return null;
    const m = v.length >> 1;
    return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
  }
  /** Σ numerador ÷ Σ denominador, só nas linhas que têm os dois. */
  function razao(kn, kd, f, mult = 1) {
    let a = 0, b = 0, n = 0;
    for (const r of linhas(f)) {
      const x = get(r, kn), y = get(r, kd);
      if (x == null || y == null) continue;
      a += x; b += y; n++;
    }
    return n && b ? (a / b) * mult : null;
  }
  /** Média de k ponderada por w (ex.: parcela para a China ponderada pelo valor exportado). */
  function mediaPonderada(k, kw, f) {
    let a = 0, b = 0;
    for (const r of linhas(f)) {
      const x = get(r, k), y = get(r, kw);
      if (x == null || y == null) continue;
      a += x * y; b += y;
    }
    return b ? a / b : null;
  }
  const parcela = (k, f, base = null) => {
    const a = soma(k, f), b = soma(k, base);
    return a != null && b ? a / b : null;
  };
  /** Os n maiores (ou menores, com asc) municípios em k: [{geoid, nome, uf, valor, linha}]. */
  function top(k, f = null, n = 5, { asc = false, min = null } = {}) {
    const out = [];
    for (const r of linhas(f)) {
      const v = get(r, k);
      if (v == null) continue;
      if (min && !(get(r, min[0]) >= min[1])) continue;
      out.push({ geoid: String(r[ci.geoid]), nome: r[ci.name], uf: r[ufCol], valor: v, linha: r });
    }
    out.sort((a, b) => (asc ? a.valor - b.valor : b.valor - a.valor));
    return out.slice(0, n);
  }
  const contar = (f, cond) => linhas(f).filter((r) => cond((k) => get(r, k), (k) => getRaw(r, k))).length;
  /** {N: valor, NE: …} para uma função de filtro → número. */
  const porRegiao = (fn) => Object.fromEntries(Object.keys(REGIOES).map((r) => [r, fn({ regiao: r })]));
  /** Região com o maior / menor valor de um objeto {N: v, …}: {id, nome, valor}. */
  function extremo(obj, maior = true) {
    let best = null;
    for (const [id, v] of Object.entries(obj)) {
      if (v == null) continue;
      if (!best || (maior ? v > best.valor : v < best.valor)) best = { id, nome: REGIOES[id]?.nome || id, valor: v };
    }
    return best;
  }
  const muni = (geoid) => {
    const r = rows.find((x) => String(x[ci.geoid]) === String(geoid));
    return r ? { geoid: String(r[ci.geoid]), nome: r[ci.name], uf: r[ufCol], linha: r, v: (k) => get(r, k), raw: (k) => getRaw(r, k) } : null;
  };
  const nomeUf = (uf) => (app.data.states || []).find((s) => s.abbr === uf)?.name || uf;

  return {
    F, REGIOES, UF_REGIAO, fields, has,
    n: rows.length, linhas, valores, soma, mediana, razao, mediaPonderada, parcela, top, contar, porRegiao, extremo, muni, nomeUf,
    nacao: app.data.nation?.nation || null,
    estados: app.data.states || [],
  };
}
