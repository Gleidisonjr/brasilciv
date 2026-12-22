// Modelo dos dados municipais para o painel "Dados" (ficha, comparação, cruzamento de lentes, downloads).
// Tudo é lido de data/counties.json ("fields" descreve cada coluna) e data/lenses.json sem listas fixas de colunas:
// colunas e lentes novas entram sozinhas. Os temas são deduzidos do nome, do rótulo e da fonte de cada coluna.
import { compact, esc } from "../../format.js";

export const norm = (s) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const dec = (s) => String(s).replace(".", ",");

// Colunas de identificação: vão no cabeçalho da ficha, não nos temas.
const ID_KEYS = new Set(["geoid", "name", "state", "cbsa", "cell"]);

// Temas na ordem em que aparecem. O primeiro padrão que casar com "chave rótulo fonte" decide o tema.
export const THEMES = [
  { id: "clima", name: "Clima e desastres", icon: "g-hazards", re: /desastr|risco|cemaden|suscetiv|adapta|chuva anomal|temp anomal|anomalia/ },
  { id: "pessoas", name: "Pessoas", icon: "g-people", re: /popul|\bpop|densi|idos|fecund|eleitor|nascid|mortalid|habitant|demogra|migra|domicil/ },
  { id: "economia", name: "Economia e renda", icon: "g-prosperity", re: /\bgdp|\bpib|income|renda|share|perfil|unemploy|desocup|\bbf\b|bolsa|emprego|vinculo|formal|salari|\brais\b|empresa|receita|arrecad|despesa|\bfpm\b|transfer|caged|cnpj|\bmei\b|export|import|credito|\bidh|pobreza|gini/ },
  { id: "educacao", name: "Educação", icon: "g-knowledge", re: /ideb|bachelor|escol|educa|alfabet|matric|\benem\b|inep|superior|creche|professor|saeb/ },
  { id: "saude", name: "Saúde", icon: "i-health", re: /leito|\buti\b|saude|cnes|medic|vacin|\bsus\b|hospit|obito|dengue|sinasc|\baps\b|\besf\b|mortal/ },
  { id: "infra", name: "Infraestrutura e serviços", icon: "g-life", re: /broadband|internet|sewer|esgoto|agua|coleta|lixo|residu|veicul|frota|energia|anatel|telefon|\b[45]g\b|cobertura|estrada|saneam|sinisa|senatran|transporte|aeroporto|onibus/ },
  { id: "terra", name: "Terra, agro e ambiente", icon: "g-land", re: /forest|crop|pasture|developed|bovin|suin|galin|aquic|silvic|extrativ|desmat|queimad|florest|lavoura|pasto|\bagro|safra|\bppm\b|pevs|\bpam\b|mapbiomas|clima|chuva|\bland|\barea|veget|soja|milho|\bcana|\bcafe\b|rebanho|incend|prodes|deter\b|urbana/ },
];
export const OTHER_THEME = { id: "outros", name: "Outros dados", icon: "layers" };

// Primeiro pela chave e pelo rótulo; só sem tema, pela fonte.
export function themeOf(f) {
  const s = norm(`${f.key} ${f.label || ""}`);
  for (const t of THEMES) if (t.re.test(s)) return t;
  const src = norm(f.source || "");
  for (const t of THEMES) if (src && t.re.test(src)) return t;
  return OTHER_THEME;
}

// --- formatação -----------------------------------------------------------------------------------------------
const num = (v, d) => dec(Number(v).toFixed(d));
function smart(v) {
  const a = Math.abs(v);
  if (a >= 1e5) return compact(v);
  if (a >= 1000) return Math.round(v).toLocaleString("pt-BR");
  if (a >= 100) return num(v, 0);
  if (a >= 10) return num(v, 1);
  if (a >= 1) return num(v, 2);
  if (a === 0) return "0";
  return dec(String(+v.toPrecision(3)));
}

/** Valor de uma coluna formatado para leitura (sem a unidade; ver unitOf). */
export function fmtValue(f, v) {
  if (v == null || v === "" || (typeof v === "number" && !Number.isFinite(v))) return "–";
  if (typeof v !== "number") return String(v);
  switch (f.format) {
    case "int": return Math.abs(v) >= 1e6 ? compact(v) : Math.round(v).toLocaleString("pt-BR");
    case "km2": return Math.round(v).toLocaleString("pt-BR") + " km²";
    case "usd": case "money": case "brl": return "R$\u00a0" + (Math.abs(v) >= 1e5 ? compact(v) : Math.round(v).toLocaleString("pt-BR"));
    case "pct": return dec((v * 100).toFixed(Math.abs(v) < 0.1 ? 1 : Math.abs(v) >= 1 ? 0 : 1)) + "%";
    case "years": return num(v, 1) + " anos";
    case "minutes": return Math.round(v) + " min";
    default: return smart(v);
  }
}

/** A unidade que ainda vale escrever ao lado do valor ("" quando o formato já a diz). */
export function unitOf(f) {
  const u = String(f.unit || "").trim();
  if (!u || u === "R$" || u === "km²" || u === "índice" || u === "anos") return "";
  if ((f.format === "usd" || f.format === "money") && u.startsWith("R$")) return u.replace(/^R\$\s*/, "");
  return u;
}

/** Valor para CSV: número com vírgula decimal (Excel em português), texto entre aspas quando preciso. */
export function csvCell(v) {
  if (v == null || (typeof v === "number" && !Number.isFinite(v))) return "";
  if (typeof v === "number") return String(v).replace(".", ",");
  const s = String(v);
  return /[;"\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export function downloadCsv(filename, header, rows) {
  const lines = [header.map(csvCell).join(";"), ...rows.map((r) => r.map(csvCell).join(";"))];
  const blob = new Blob(["\ufeff" + lines.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}

export const slug = (s) => norm(s).replace(/ /g, "-").slice(0, 60) || "dados";

// --- modelo ---------------------------------------------------------------------------------------------------
/**
 * counties.json → {fields, rows, numeric fields, busca, ranking, hex → município}.
 * w: o mundo preparado (grade hexagonal, dono de cada hex).
 */
export function createModel(file, w) {
  const columns = file.columns || [];
  const idx = Object.fromEntries(columns.map((k, i) => [k, i]));
  const fieldByKey = new Map((file.fields || []).map((f) => [f.key, f]));
  // Uma coluna sem descrição em "fields" ainda aparece, com a chave como rótulo.
  const fields = columns.map((k) => ({ key: k, label: k, format: "float", unit: "", higher_is: "neutral", ...(fieldByKey.get(k) || {}) }));
  const rows = file.rows || [];
  const get = (r, k) => (idx[k] == null ? null : r[idx[k]]);
  const isNum = (f) => {
    if (ID_KEYS.has(f.key) || f.format === "text" || f.format === "category") return false;
    // Formato desconhecido: numérica se a maioria dos valores for número.
    let n = 0, t = 0;
    for (let i = 0; i < rows.length && t < 200; i += 7) {
      const v = rows[i][idx[f.key]];
      if (v == null) continue;
      t++;
      if (typeof v === "number") n++;
    }
    return t > 0 && n / t > 0.8;
  };
  const numeric = fields.filter(isNum);
  const texts = fields.filter((f) => !ID_KEYS.has(f.key) && !numeric.includes(f));
  const munis = rows.map((r, i) => ({
    i, row: r, geoid: String(get(r, "geoid") ?? i), name: String(get(r, "name") ?? "?"), uf: String(get(r, "state") ?? ""),
    cell: get(r, "cell"), city: get(r, "cbsa"), pop: +(get(r, "population") ?? get(r, "pop_censo2022") ?? 0) || 0,
  }));
  for (const m of munis) m.n = norm(m.name);
  const byGeoid = new Map(munis.map((m) => [m.geoid, m]));

  // hex → municípios (o mais populoso primeiro)
  const byCell = new Map();
  for (const m of munis) {
    if (m.cell == null) continue;
    if (!byCell.has(m.cell)) byCell.set(m.cell, []);
    byCell.get(m.cell).push(m);
  }
  for (const list of byCell.values()) list.sort((a, b) => b.pop - a.pop);

  /** Municípios cujo centro cai no hex `cell`; sem nenhum, os do hex mais próximo (busca em anel, mesmo estado primeiro). */
  function atCell(cell) {
    if (cell == null || cell < 0 || !(w.raw.owner[cell] >= 0)) return []; // mar e países vizinhos: nenhum
    // world.json diz qual município ocupa a maior parte de cada hex; os outros com centro no hex vêm depois.
    const ci = w.raw.county?.[cell];
    const main = ci >= 0 ? byGeoid.get(String(w.raw.counties?.[ci]?.geoid)) : null;
    if (main) return [main, ...(byCell.get(cell) || []).filter((m) => m !== main)];
    if (byCell.has(cell)) return byCell.get(cell);
    const g = w.grid, owner = w.raw.owner[cell];
    const seen = new Set([cell]);
    let ring = [cell];
    for (let step = 0; step < 12 && ring.length; step++) {
      const next = [];
      let other = null;
      for (const i of ring) {
        for (let d = 0; d < 6; d++) {
          const j = g.neighbour(i, d);
          if (j < 0 || seen.has(j)) continue;
          seen.add(j);
          next.push(j);
          const list = byCell.get(j);
          if (!list) continue;
          if (owner < 0 || w.raw.owner[j] === owner) return list;
          other = other || list;
        }
      }
      if (other && step > 3) return other;
      ring = next;
    }
    return [];
  }

  function search(q, max = 8) {
    q = norm(q);
    if (!q) return [];
    const out = [];
    const [qName, qUf] = q.split(/ (?=[a-z]{2}$)/);
    for (const m of munis) {
      let s = -1;
      if (m.n === q) s = 0;
      else if (m.n.startsWith(q)) s = 1;
      else if ((" " + m.n).includes(" " + q)) s = 2;
      else if (qUf && m.uf.toLowerCase() === qUf && m.n.startsWith(qName)) s = 1;
      else if (m.n.includes(q)) s = 3;
      else if (m.geoid.startsWith(q.replace(/ /g, ""))) s = 3;
      if (s >= 0) out.push([s, m]);
    }
    out.sort((a, b) => a[0] - b[0] || b[1].pop - a[1].pop);
    return out.slice(0, max).map((x) => x[1]);
  }

  /** Posição de m na coluna f: {nat, natN, uf, ufN, pct} (1 = maior valor), ou null sem valor. */
  function rank(m, f) {
    const j = idx[f.key];
    const v = m.row[j];
    if (typeof v !== "number" || !Number.isFinite(v)) return null;
    let gt = 0, n = 0, gtUf = 0, nUf = 0, le = 0;
    for (const o of munis) {
      const x = o.row[j];
      if (typeof x !== "number" || !Number.isFinite(x)) continue;
      n++;
      if (x > v) gt++;
      else le++;
      if (o.uf === m.uf) {
        nUf++;
        if (x > v) gtUf++;
      }
    }
    return { nat: gt + 1, natN: n, uf: gtUf + 1, ufN: nUf, pct: n > 1 ? (le - 1) / (n - 1) : 1 };
  }

  /** Mediana nacional de uma coluna (cache). */
  const medians = new Map();
  function median(f) {
    if (medians.has(f.key)) return medians.get(f.key);
    const j = idx[f.key];
    const a = munis.map((m) => m.row[j]).filter((x) => typeof x === "number" && Number.isFinite(x)).sort((p, q) => p - q);
    const med = a.length ? (a.length % 2 ? a[(a.length - 1) / 2] : (a[a.length / 2 - 1] + a[a.length / 2]) / 2) : null;
    medians.set(f.key, med);
    return med;
  }

  function grouped(list = numeric) {
    const out = new Map();
    for (const f of list) {
      const t = themeOf(f);
      if (!out.has(t.id)) out.set(t.id, { theme: t, fields: [] });
      out.get(t.id).fields.push(f);
    }
    const order = [...THEMES.map((t) => t.id), OTHER_THEME.id];
    return [...out.values()].sort((a, b) => order.indexOf(a.theme.id) - order.indexOf(b.theme.id));
  }

  return {
    vintage: file.vintage || "", columns, fields, numeric, texts, munis, byGeoid, idx, get, atCell, search, rank, median, grouped,
    value: (m, key) => get(m.row, key),
  };
}

// --- lentes ---------------------------------------------------------------------------------------------------
export const numericLenses = (lensFile) => (lensFile?.lenses || []).filter((l) => l.format !== "category" && Array.isArray(l.values) && l.domain);

/** Valor da lente para um município: a coluna de mesmo id em counties.json, se houver; senão, o valor do hex do município. */
export function lensValueForMuni(model, lens, m) {
  if (model.idx[lens.id] != null) {
    const v = m.row[model.idx[lens.id]];
    if (typeof v === "number" && Number.isFinite(v)) return { v, from: "município" };
    if (lens.format === "category" && v != null) return { v, from: "município" };
  }
  const v = m.cell != null ? lens.values?.[m.cell] : null;
  return v == null || (typeof v === "number" && !Number.isFinite(v)) ? { v: null, from: "" } : { v, from: "hex" };
}

// --- estatística ----------------------------------------------------------------------------------------------
export function pearson(xs, ys) {
  const n = xs.length;
  if (n < 3) return null;
  let sx = 0, sy = 0;
  for (let i = 0; i < n; i++) { sx += xs[i]; sy += ys[i]; }
  const mx = sx / n, my = sy / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) {
    const a = xs[i] - mx, b = ys[i] - my;
    sxy += a * b; sxx += a * a; syy += b * b;
  }
  return sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : null;
}

function ranks(a) {
  const o = a.map((v, i) => [v, i]).sort((p, q) => p[0] - q[0]);
  const r = new Float64Array(a.length);
  for (let i = 0; i < o.length;) {
    let j = i;
    while (j + 1 < o.length && o[j + 1][0] === o[i][0]) j++;
    const avg = (i + j) / 2 + 1;
    for (let k = i; k <= j; k++) r[o[k][1]] = avg;
    i = j + 1;
  }
  return r;
}
export const spearman = (xs, ys) => pearson(ranks(xs), ranks(ys));

export function describeR(r) {
  if (r == null) return "sem dados suficientes";
  const a = Math.abs(r);
  const s = a < 0.1 ? "praticamente nula" : a < 0.3 ? "fraca" : a < 0.5 ? "moderada" : a < 0.8 ? "forte" : "muito forte";
  return a < 0.1 ? `correlação ${s}` : `correlação ${s} ${r > 0 ? "positiva" : "negativa"}`;
}

/** Quantis (tercis por padrão) de uma lista de números. */
export function quantileBreaks(values, k = 3) {
  const a = Float64Array.from(values).sort();
  const out = [];
  for (let q = 1; q < k; q++) out.push(a[Math.min(a.length - 1, Math.floor((q / k) * a.length))]);
  return out;
}

export { esc };
