// Número com origem: um botãozinho "i" ao lado de um número que abre um balão com a fonte, a edição, o link oficial
// e, quando for conta do projeto, a fórmula. As fontes vêm de data/sources.json.
//
//   import { origem } from "../../ui/origem.js";
//   origem({ fonte: "ibge_pib", ano: 2023, tipo: "calculo", formula: "PIB ÷ população", metodologia: "agro" })
//
//   fonte        id de sources.json, uma lista de ids, ou um texto livre (usado como está quando não é um id)
//   ano          ano ou edição do número (opcional; sem ele vale o "vintage" da fonte)
//   tipo         "oficial" (como a fonte publicou) | "calculo" (conta simples feita pelo projeto). Padrão: "oficial"
//   formula      a conta, em uma frase (opcional)
//   metodologia  endereço (https://… ou caminho) ou o nome de um arquivo de docs/metodologia ("agro")
//
// Devolve um <button>. Serve dos dois jeitos: el.append(origem({...})) ou dentro de um template: `${origem({...})}`
// (convertido em texto, vira o próprio HTML). O clique é tratado no documento, então não há nada para ligar.
// origemTexto({...}) devolve só o texto curto ("IBGE, PIB dos Municípios · 2023 · cálculo do projeto"), para lugares
// que não recebem clique, como a dica do mapa.
import { esc } from "../format.js";

const REPO = "https://github.com/gleidisonjr/brasilciv/blob/main/docs/metodologia/";
const TIPOS = {
  oficial: ["Dado oficial", "O número está como a fonte publicou."],
  calculo: ["Cálculo do projeto", "Conta simples feita aqui com dados oficiais."],
};

let fontes = null, buscando = null;
function listaFontes() {
  if (fontes) return fontes;
  const doApp = typeof window !== "undefined" ? window.__app?.data?.sources : null;
  if (Array.isArray(doApp) && doApp.length) fontes = doApp;
  return fontes || [];
}
/** Usado por main.js para entregar as fontes já carregadas (evita baixar sources.json de novo). */
export function usaFontes(lista) { if (Array.isArray(lista) && lista.length) fontes = lista; }
async function garanteFontes() {
  if (listaFontes().length) return fontes;
  buscando ||= fetch("data/sources.json").then((r) => (r.ok ? r.json() : [])).then((l) => (fontes = l)).catch(() => (buscando = null, []));
  return buscando;
}
const acha = (id) => listaFontes().find((s) => s.id === id) || null;
const curto = (s, n = 90) => (s && s.length > n ? s.slice(0, n - 1).replace(/[\s,;(]+\S*$/, "") + "…" : s || "");
/** "Ministério do Trabalho (agregado por x)" → "Ministério do Trabalho" */
const orgao = (s) => String(s?.publisher || "").replace(/\s*[(,;]?\s*(via\b|coletad|agregad|divulgad|distribu).*$/i, "").replace(/\s*\([^)]*$/, "").trim();
const lista = (f) => (Array.isArray(f) ? f : f ? [f] : []);

/** Texto curto de uma linha: órgão, ano e tipo. */
export function origemTexto({ fonte, ano, tipo = "oficial" } = {}) {
  const nomes = lista(fonte).map((id) => { const s = acha(id); return s ? orgao(s) || s.title : String(id); });
  return [[...new Set(nomes)].join("; "), ano, tipo === "calculo" ? "cálculo do projeto" : "dado oficial"].filter(Boolean).join(", ");
}

const GLIFO = `<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false"><circle cx="8" cy="8" r="6.6" fill="none" stroke="currentColor" stroke-width="1.3"/><path d="M8 7.2v4M8 4.7v.1" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>`;

export function origem(o = {}) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "origem";
  b.setAttribute("aria-haspopup", "dialog");
  b.setAttribute("aria-expanded", "false");
  b.setAttribute("aria-label", "De onde vem este número");
  b.title = "De onde vem este número";
  b.dataset.origem = JSON.stringify(o);
  b.innerHTML = GLIFO;
  b.toString = () => b.outerHTML;
  return b;
}

// --- balão --------------------------------------------------------------------------------------------------------
let balao = null, dono = null;

function linkMetodo(m) {
  if (!m) return "";
  if (/^(https?:|\.|\/)/.test(m) || /\.html(#|$)/.test(m)) return m;
  return REPO + String(m).replace(/^docs\/metodologia\//, "").replace(/\.md$/, "") + ".md";
}
const seguro = (u) => (/^https?:\/\//.test(u || "") ? u : "");

function conteudo(o) {
  const [nome, frase] = TIPOS[o.tipo] || TIPOS.oficial;
  const fs = lista(o.fonte).map((id) => {
    const s = acha(id);
    if (!s) return `<li><b>${esc(id)}</b></li>`;
    const link = seguro(s.homepage);
    return `<li><b>${esc(s.title)}</b><span>${esc(orgao(s) || s.publisher || "")}</span>
      ${s.vintage ? `<span>Edição: ${esc(curto(s.vintage, 120))}</span>` : ""}
      ${link ? `<a href="${esc(link)}" target="_blank" rel="noopener">Abrir a fonte oficial</a>` : ""}</li>`;
  }).join("");
  const met = linkMetodo(o.metodologia);
  return `<div class="og-topo"><span class="og-tipo og-${o.tipo === "calculo" ? "calculo" : "oficial"}">${nome}</span>
      ${o.ano ? `<span class="og-ano">${esc(o.ano)}</span>` : ""}
      <button type="button" class="icon-btn og-x" aria-label="Fechar">✕</button></div>
    <p class="og-frase">${frase}</p>
    ${o.formula ? `<p class="og-formula"><span>Como se calcula</span>${esc(o.formula)}</p>` : ""}
    ${fs ? `<ul class="og-fontes">${fs}</ul>` : ""}
    <p class="og-links">${met ? `<a href="${esc(met)}" target="_blank" rel="noopener">Ler a metodologia</a>` : ""}<a href="catalogo.html" target="_blank" rel="noopener">Catálogo de fontes</a></p>`;
}

function posiciona() {
  if (!balao || balao.hidden || !dono) return;
  if (matchMedia("(max-width: 700px)").matches) { balao.style.left = balao.style.top = ""; return; }
  const r = dono.getBoundingClientRect(), w = balao.offsetWidth, h = balao.offsetHeight, m = 8;
  const y = r.bottom + m + h <= innerHeight - m ? r.bottom + m : Math.max(m, r.top - h - m);
  balao.style.left = `${Math.max(m, Math.min(innerWidth - w - m, r.left + r.width / 2 - 40))}px`;
  balao.style.top = `${y}px`;
}

async function abre(btn) {
  let o = {};
  try { o = JSON.parse(btn.dataset.origem || "{}"); } catch { /* atributo estragado: balão só com o tipo */ }
  fechaOrigem(false);
  await garanteFontes();
  if (!document.contains(btn)) return;
  if (!balao) {
    balao = document.createElement("div");
    balao.className = "panel origem-balao";
    balao.setAttribute("role", "dialog");
    balao.setAttribute("aria-label", "De onde vem este número");
    balao.tabIndex = -1;
    document.body.appendChild(balao);
  }
  dono = btn;
  balao.innerHTML = conteudo(o);
  balao.hidden = false;
  btn.setAttribute("aria-expanded", "true");
  posiciona();
  balao.focus({ preventScroll: true });
}

/** Fecha o balão aberto; devolve true se havia um. */
export function fechaOrigem(devolveFoco = true) {
  if (!balao || balao.hidden) return false;
  balao.hidden = true;
  dono?.setAttribute("aria-expanded", "false");
  if (devolveFoco && dono && document.contains(dono)) dono.focus({ preventScroll: true });
  dono = null;
  return true;
}
export const origemAberta = () => !!balao && !balao.hidden;

if (typeof document !== "undefined") {
  // Fase de captura: o botão costuma ficar dentro de um cartão ou linha que também reage ao clique.
  document.addEventListener("click", (e) => {
    const b = e.target.closest?.("button.origem[data-origem]");
    if (b) {
      e.preventDefault();
      e.stopPropagation();
      if (dono === b) fechaOrigem(); else abre(b);
    } else if (e.target.closest?.(".og-x")) fechaOrigem();
  }, true);
  document.addEventListener("pointerdown", (e) => {
    if (origemAberta() && !balao.contains(e.target) && !dono?.contains(e.target)) fechaOrigem(false);
  }, true);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && origemAberta()) { e.preventDefault(); e.stopImmediatePropagation(); fechaOrigem(); }
  }, true);
  addEventListener("resize", posiciona);
}
