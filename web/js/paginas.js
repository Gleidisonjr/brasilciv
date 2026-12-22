// Dados das páginas de texto (sobre.html, catalogo.html): os números saem dos mesmos arquivos do mapa, na hora.
//
// No site publicado existem versões leves geradas no deploy (data/pack/ sem os valores das lentes e api/v1/index.json);
// em desenvolvimento elas não existem, e aí se lê data/lenses.json e data/counties.json inteiros. O index.html diz qual é o
// caso (meta "brasilciv-pack"), o que evita pedir arquivo que não existe.
import { decode } from "./app/pack.js";

const pega = async (url) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
};
const tenta = (p) => p.catch(() => null);
const temPacote = fetch("index.html").then((r) => r.text()).then((t) => t.includes('name="brasilciv-pack"')).catch(() => false);

export const dado = (nome) => pega(`data/${nome}.json`);

/** {lentes: [metadados], grupos: Map id → nome} */
export async function lentes() {
  const leve = (await temPacote) && (await tenta(pega("data/pack/lenses.json")));
  const d = leve ? decode(leve.dados) : await dado("lenses");
  return { lentes: d.lenses.map(({ values, ...l }) => l), grupos: new Map(d.groups.map((g) => [g.id, g.name])) };
}

const ESTRUTURA = new Set(["geoid", "name", "state", "cbsa", "cell"]); // identificam o município, não são indicadores
/** {municipios: n, indicadores: [{id, nome, descricao, fonte}]} */
export async function indicadores() {
  const api = (await temPacote) && (await tenta(pega("api/v1/index.json")));
  if (api) return { municipios: api.n_municipios, indicadores: api.indicadores };
  const d = await dado("counties");
  return {
    municipios: d.rows.length,
    indicadores: d.fields.filter((f) => !ESTRUTURA.has(f.key)).map((f) => ({ id: f.key, nome: f.label, descricao: f.description, fonte: f.source })),
  };
}

export const num = (v, casas = 0) => v.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
