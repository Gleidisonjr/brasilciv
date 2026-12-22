// O que a interface diz sobre uma lente: nome sem o ano, ano, fonte curta, temas e origem (ui/origem.js).
// Tudo sai de lenses.json (nome_curto, periodo, destaque, groups) e sources.json; tipo, formula e metodologia são
// opcionais. Sem formula, vale o trecho "Conta: …" da descrição.
const semAcento = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
export { semAcento };

const PAREN_ANO = /\s*\(([^()]*(?:19|20)\d{2}[^()]*)\)\s*$/;
export const nomeLente = (l) => l?.nome_curto || (l?.name || "").replace(PAREN_ANO, "") || l?.name || "";

// Fontes com mais de uma edição num registro só: o ano que vale para cada lente enquanto lenses.json não traz `ano`.
const ANO_DA_LENTE = { density: "2026", agro_share: "2021", industry_share: "2021", services_share: "2021", government_share: "2021", perfil: "2021" };

export function anoLente(l, sources = []) {
  if (!l) return "";
  const dado = l.periodo ?? l.ano;
  if (dado != null && dado !== "") return String(dado);
  const p = (l.name || "").match(PAREN_ANO);
  if (p) return p[1];
  if (ANO_DA_LENTE[l.id]) return ANO_DA_LENTE[l.id];
  const noNome = (l.name || "").match(/\b(?:19|20)\d{2}(?:[–-](?:19|20)\d{2})?\b/);
  if (noNome) return noNome[0];
  const v = String(sources.find((s) => s.id === l.source)?.vintage || "");
  const anos = (t) => [...new Set((t.match(/\b(?:19|20)\d{2}(?!\d)/g) || []).map(Number))].sort();
  const a = anos(v.split(/[;(]/)[0]);
  const lista = a.length ? a : anos(v);
  return lista.length > 1 ? `${lista[0]}–${lista.at(-1)}` : lista.length ? String(lista[0]) : "";
}

// Siglas de sistema ou de departamento → o órgão que as pessoas conhecem.
const ORGAO = { SICONFI: "Tesouro Nacional", PDET: "Ministério do Trabalho", CNUC: "Ministério do Meio Ambiente", CGEET: "Ministério da Previdência",
  SIDRA: "IBGE", LABREN: "INPE", ESMAP: "Global Wind Atlas", UCSB: "CHIRPS (UCSB)", "Beck et al. 2018": "Köppen-Geiger (Beck et al.)",
  "Ministério da Ciência": "Ministério da Ciência e Tecnologia", "Casa Civil da Presidência da República": "Casa Civil", "NASA LP DAAC": "NASA",
  "Ministério do Trabalho e Emprego": "Ministério do Trabalho", "NOAA Climate Prediction Center": "NOAA" };
/** Órgão que publica, sem o caminho de coleta: "IBGE", "Ministério do Trabalho e Emprego". */
export function fonteLente(l, sources = []) {
  const s = sources.find((x) => x.id === l?.source);
  if (!s) return l?.source || "";
  const p = String(s.publisher || s.title || "").replace(/\s*[(,;]?\s*(via\b|coletad|agregad|divulgad|distribu).*$/i, "");
  const sigla = p.match(/\(([A-Z][A-Za-z]{1,9})(?:[/,][^)]*)?\)/);
  const nome = sigla && p.length > 34 ? sigla[1] : p.replace(/\s*\([^)]*\)?\s*$/, "").split(/[,;]/)[0].trim() || s.title;
  return ORGAO[nome] || nome;
}

export const temasDe = (l) => (Array.isArray(l?.groups) && l.groups.length ? l.groups : l?.group ? [l.group] : []);

const contaDe = (l) => l.formula || String(l.description || "").match(/\bConta:\s*(.+?)(?=\s(?:Brasil|Período|Fonte):|$)/)?.[1] || "";
const METODO = "https://github.com/Gleidisonjr/brasilciv/blob/main/docs/METODOLOGIA.md";
export const origemLente = (l, sources) => ({
  fonte: l.source, ano: anoLente(l, sources), tipo: l.tipo || "calculo",
  formula: contaDe(l) || "O valor de cada município é repartido entre os hexágonos que ele cobre, na proporção da área; médias e taxas são ponderadas.",
  metodologia: l.metodologia || METODO,
});
export const primeiraFrase = (t) => { const m = String(t || "").match(/^.{18,}?[.;:](?=\s|$)/); return (m ? m[0] : String(t || "")).replace(/[.;:]$/, ""); };
