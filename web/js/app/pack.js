// Leitura do pacote de dados (web/data/pack/, gerado por pipeline_br/empacota_br.py).
//
// Quando o index.html traz <meta name="brasilciv-pack">, os dados vêm de data/pack/: arquivos em formato colunar
// (menores com o gzip do GitHub Pages) que aqui voltam a ser exatamente os mesmos objetos de web/data/*.json, e as
// lentes chegam sem os valores (só metadados), que são baixados por grupo quando uma lente é escolhida
// (ensureLensValues). Sem a meta (pacote não gerado, desenvolvimento local), tudo sai de data/<nome>.json como antes.

const META = typeof document !== "undefined" ? document.querySelector('meta[name="brasilciv-pack"]') : null;
const BASE = "data/pack/";
export const packEnabled = !!META;

/** Inverso de codifica() em pipeline_br/empacota_br.py: colunas → linhas, sem mudar nenhum valor. */
export function decode(o) {
  if (Array.isArray(o)) return o.map(decode);
  if (o === null || typeof o !== "object") return o;
  if (o.__col__) {
    const cols = o.__col__.map(decode);
    const n = cols[0]?.length ?? 0, m = cols.length;
    const rows = new Array(n);
    for (let i = 0; i < n; i++) {
      const r = new Array(m);
      for (let j = 0; j < m; j++) r[j] = cols[j][i];
      rows[i] = r;
    }
    return rows;
  }
  if (o.__reg__) {
    const ks = o.__reg__, cols = o.c.map(decode);
    const n = cols[0]?.length ?? 0;
    const rows = new Array(n);
    for (let i = 0; i < n; i++) {
      const r = {};
      for (let j = 0; j < ks.length; j++) r[ks[j]] = cols[j][i];
      rows[i] = r;
    }
    return rows;
  }
  if (o.__dcol__) {
    const ks = o.__dcol__, cols = o.c.map(decode);
    const out = {};
    for (let i = 0; i < ks.length; i++) {
      const r = new Array(cols.length);
      for (let j = 0; j < cols.length; j++) r[j] = cols[j][i];
      out[ks[i]] = r;
    }
    return out;
  }
  const out = {};
  for (const k in o) out[k] = decode(o[k]);
  return out;
}

let manifestP = null;
/** data/pack/manifest.json (pré-carregado pelo index.html) ou null sem pacote. */
export function manifest() {
  if (!packEnabled) return Promise.resolve(null);
  manifestP ||= fetch(BASE + "manifest.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
  return manifestP;
}

async function fetchPacked(file) {
  const r = await fetch(BASE + file);
  if (!r.ok) throw new Error(`${BASE}${file}: HTTP ${r.status}`);
  const doc = await r.json();
  return doc && doc.formato ? decode(doc.dados) : doc;
}

/** O arquivo `name` do pacote, decodificado; undefined se o pacote não o tem (quem chama lê data/<name>.json). */
export async function loadPacked(name) {
  const m = await manifest();
  const file = m?.arquivos?.[name];
  if (!file) return undefined;
  return fetchPacked(file);
}

const groupLoads = new Map(); // grupo → Promise
const groupOf = new Map(); // id da lente → grupo do pacote

/**
 * Tira de lenses.json (versão do pacote) as marcas do empacotador ("_pack" no arquivo e em cada lente), guardando o
 * grupo de cada lente aqui. Depois disso o objeto é igual ao lenses.json original, só que sem os "values".
 */
export function adoptLenses(lensFile) {
  if (!lensFile || !lensFile._pack) return lensFile;
  delete lensFile._pack;
  for (const l of lensFile.lenses || []) {
    if (l._pack) groupOf.set(l.id, l._pack);
    delete l._pack;
  }
  return lensFile;
}
/**
 * Garante `values` nas lentes pedidas (todas, sem `lenses`). Os valores de cada grupo vêm de um arquivo só e são
 * gravados em lens.values (o mesmo array de lenses.json). Lentes que já têm values resolvem na hora.
 * @param {object[]} lenses objetos de lente (app.data.lenses.lenses)
 * @returns {Promise<void>}
 */
export function ensureLensValues(lenses, lensById) {
  const need = lenses.filter((l) => l && !Array.isArray(l.values) && groupOf.has(l.id));
  if (!need.length) return Promise.resolve();
  const groups = [...new Set(need.map((l) => groupOf.get(l.id)))];
  return Promise.all(groups.map((g) => {
    if (!groupLoads.has(g)) {
      const p = manifest().then((m) => {
        const file = m?.lentes?.[g];
        if (!file) throw new Error(`pacote sem o grupo de lentes "${g}"`);
        return fetchPacked(file);
      }).then((doc) => {
        doc.ids.forEach((id, k) => {
          const l = lensById.get(id);
          if (l) l.values = doc.values[k];
        });
      });
      p.catch(() => groupLoads.delete(g)); // uma falha de rede pode ser tentada de novo
      groupLoads.set(g, p);
    }
    return groupLoads.get(g);
  })).then(() => {});
}

/** true se a lente ainda espera os valores do pacote. */
export const lensPending = (l) => !!l && !Array.isArray(l.values) && groupOf.has(l.id);

/** Lista dos arquivos atuais do pacote, para o Service Worker apagar versões velhas do cache. */
export async function currentFiles() {
  const m = await manifest();
  if (!m) return [];
  return [...Object.values(m.arquivos || {}), ...Object.values(m.lentes || {})].map((f) => BASE + f);
}
