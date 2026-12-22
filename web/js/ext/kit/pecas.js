// Peças de conteúdo dos painéis. Todas devolvem HTML (texto) e escapam o que vem dos dados, menos os parâmetros
// marcados como "html". A aparência fica em css/kit.css (prefixo k-).
import { icon } from "../../ui/icon.js";
import { esc } from "./fmt.js";

// ui/origem.js é da casca (botão "i" com um balão). Sem ele, o kit mostra a mesma informação ao abrir a etiqueta.
let origemCasca = null;
export const origemPronta = import("../../ui/origem.js").then((m) => { origemCasca = m.origem || m.default || null; }, () => {});

const TIPO = {
  of: ["oficial", "Número publicado pela fonte, sem alteração"],
  ca: ["cálculo", "Conta simples feita aqui com números oficiais"],
};
/** Etiqueta "oficial" ou "cálculo". tipo: "of" | "ca". */
export function etiqueta(tipo = "of", dica = "") {
  const [txt, d] = TIPO[tipo] || TIPO.of;
  return `<span class="k-tag ${tipo}" title="${esc(dica || d)}">${txt}</span>`;
}
export const OFICIAL = etiqueta("of");
export const CALCULO = etiqueta("ca");

const fontePorId = (id) => (globalThis.__app?.data?.sources || []).find((s) => s.id === id) || null;
/**
 * De onde vem um número: a etiqueta (oficial ou cálculo) e um botão que mostra fonte, ano, conta e metodologia.
 * o: {fonte: id de sources.json ou texto, ano, tipo: "oficial" | "calculo", formula, metodologia: nome ou endereço}
 */
export function origem(o = {}) {
  const ca = o.tipo === "calculo" || o.tipo === "ca", tag = etiqueta(ca ? "ca" : "of");
  if (origemCasca) {
    try { return `${tag}${origemCasca({ ...o, tipo: ca ? "calculo" : "oficial" })}`; } catch (err) { console.warn("kit: origem()", err); }
  }
  const s = fontePorId(o.fonte), nome = s ? `${s.publisher}: ${s.title}` : o.fonte;
  const met = o.metodologia && !/^http/.test(o.metodologia) ? `https://github.com/Gleidisonjr/brasilciv/blob/main/docs/metodologia/${o.metodologia}.md` : o.metodologia;
  return `<details class="k-origem"><summary aria-label="${ca ? "Cálculo" : "Oficial"}: ver de onde vem este número">${tag}</summary><div class="k-origem-c">
    ${nome ? `<p><b>Fonte:</b> ${s?.homepage ? `<a href="${esc(s.homepage)}" target="_blank" rel="noopener">${esc(nome)}</a>` : esc(nome)}${o.ano ? ` (${esc(o.ano)})` : ""}</p>` : ""}
    ${o.formula ? `<p>${ca ? "<b>Conta:</b> " : ""}${esc(o.formula)}</p>` : ""}${met ? `<p><a href="${esc(met)}" target="_blank" rel="noopener">Metodologia</a></p>` : ""}</div></details>`;
}

/** Cartão de número. {rotulo, valor, sub, tipo, html: sub já é HTML, destaque} */
export function cartao({ rotulo, valor, sub = "", tipo = "", destaque = false }) {
  return `<div class="k-kpi${destaque ? " forte" : ""}"><span class="k-kpi-r">${rotulo}${tipo ? ` ${etiqueta(tipo)}` : ""}</span>
    <b>${valor}</b>${sub ? `<small>${sub}</small>` : ""}</div>`;
}
export const cartoes = (lista) => `<div class="k-kpis">${lista.filter(Boolean).map((c) => (typeof c === "string" ? c : cartao(c))).join("")}</div>`;

/** Seção com título. */
export const secao = (titulo, html, { ic = "", extra = "", cls = "" } = {}) =>
  `<section class="k-sec ${cls}"><h3>${ic ? icon(ic, "", { size: 16 }) : ""}<span>${titulo}</span>${extra}</h3>${html}</section>`;

/**
 * Tabela. colunas: [{t: título, n: número?, ordena: chave, dica}]; linhas: [[células html], {cls, attrs}] ou [células].
 * opções: ordem (chave atual), desc, alta (rola dentro de uma caixa), legenda, pe (html de rodapé).
 */
export function tabela(colunas, linhas, { ordem = "", desc = true, alta = false, legenda = "" } = {}) {
  const th = colunas.map((c) => {
    const o = typeof c === "string" ? { t: c } : c;
    const n = o.n ? " n" : "";
    const dica = o.dica ? ` title="${esc(o.dica)}"` : "";
    if (!o.ordena) return `<th scope="col" class="${n.trim()}"${dica}>${o.t}</th>`;
    const on = o.ordena === ordem;
    return `<th scope="col" class="${n.trim()}${on ? " on" : ""}" aria-sort="${on ? (desc ? "descending" : "ascending") : "none"}"${dica}><button type="button" data-ordena="${esc(o.ordena)}">${o.t}<i aria-hidden="true">${on ? (desc ? "▾" : "▴") : "↕"}</i></button></th>`;
  }).join("");
  const tr = linhas.map((l) => {
    const [cel, op] = Array.isArray(l[0]) ? l : [l, {}];
    return `<tr class="${op?.cls || ""}" ${op?.attrs || ""}>${cel.map((v, i) => {
      const c = typeof colunas[i] === "string" ? {} : colunas[i] || {};
      return i === 0 ? `<th scope="row">${v}</th>` : `<td class="${c.n ? "n" : ""}">${v}</td>`;
    }).join("")}</tr>`;
  }).join("");
  // No celular, tabela larga com nome comprido na 1ª coluna: o nome ocupa uma linha e os números ficam embaixo.
  const longo = Math.max(0, ...linhas.map((l) => String(Array.isArray(l[0]) ? l[0][0] : l[0]).replace(/<[^>]*>/g, "").length)) > 14;
  const emp = colunas.length >= 5 && longo && !alta;
  return `<div class="k-tabw${alta ? " alta" : ""}" tabindex="0" role="group" aria-label="${esc(legenda.replace(/<[^>]*>/g, "") || "Tabela")}"><table class="k-tab${emp ? " emp" : ""}" style="--c:${colunas.length - 1}">${legenda ? `<caption>${legenda}</caption>` : ""}
    <thead><tr>${th}</tr></thead><tbody>${tr}</tbody></table></div>`;
}

export const botaoLente = (app, id, txt) => {
  if (!app.lensById?.get(id)) id = app.data.lenses?.aliases?.[id] || id; // lente que mudou de nome
  if (!app.lensById?.get(id)) return "";
  const on = app.state.lens?.id === id;
  return `<button type="button" class="k-chip k-lente" data-lente="${esc(id)}" aria-pressed="${on}" title="Pintar o mapa com esta lente">${icon("layers", "", { size: 14 })}${esc(txt)}</button>`;
};
/** Linha "Ver no mapa": [[idDaLente, texto], …]. */
export function lentes(app, lista) {
  const b = lista.map(([id, t]) => botaoLente(app, id, t)).filter(Boolean);
  return b.length ? `<div class="k-chips"><span class="k-chips-t">Ver no mapa</span>${b.join("")}</div>` : "";
}

/** Botões exclusivos (período, fluxo…). opcoes: [[valor, texto]] */
export const segmentos = (nome, opcoes, atual, rotulo = "") =>
  `<div class="k-seg" role="group" aria-label="${esc(rotulo || nome)}" data-seg="${esc(nome)}">${opcoes.map(([v, t]) =>
    `<button type="button" data-v="${esc(v)}" aria-pressed="${v === atual}">${esc(t)}</button>`).join("")}</div>`;

/** <label> + <select>. opcoes: [[valor, texto]] ou [{grupo, itens}] */
export function escolha(nome, rotulo, opcoes, atual) {
  const op = ([v, t]) => `<option value="${esc(v)}"${String(v) === String(atual) ? " selected" : ""}>${esc(t)}</option>`;
  return `<label class="k-esc"><span>${esc(rotulo)}</span><select data-escolha="${esc(nome)}">${opcoes.map((o) =>
    (Array.isArray(o) ? op(o) : `<optgroup label="${esc(o.grupo)}">${o.itens.map(op).join("")}</optgroup>`)).join("")}</select></label>`;
}
export const controles = (...html) => `<div class="k-ctl">${html.join("")}</div>`;

export const nota = (html) => `<p class="k-nota">${html}</p>`;
export const paragrafo = (html) => `<p class="k-p">${html}</p>`;
export const detalhes = (titulo, html, aberto = false) => `<details class="k-det"${aberto ? " open" : ""}><summary>${titulo}</summary>${html}</details>`;

/** Nada para mostrar: diz por quê e o que fazer. */
export const vazio = (titulo, texto = "", { ic = "search", acao = "" } = {}) =>
  `<div class="k-vazio">${icon(ic, "", { size: 26 })}<p><b>${titulo}</b></p>${texto ? `<p>${texto}</p>` : ""}${acao}</div>`;

/** Esqueleto enquanto os dados chegam. */
export const esqueleto = (texto = "Carregando os dados…", linhas = 5) =>
  `<div class="k-esq" role="status"><span class="sr-only">${esc(texto)}</span><i class="g"></i>${"<i></i>".repeat(linhas)}</div>`;

/** Erro com "Tentar de novo" (o painel liga o botão [data-tentar]). */
export const erro = (msg, detalhe = "") =>
  `<div class="k-erro" role="alert"><p><b>${esc(msg)}</b></p>${detalhe ? `<p>${esc(detalhe)}</p>` : ""}<button type="button" class="k-btn" data-tentar>Tentar de novo</button></div>`;

/** Liga os controles comuns de um bloco: lentes, ordenação, seletores e segmentos. */
export function ligar(app, el, { ordena, escolhe, segmento } = {}) {
  el.querySelectorAll("[data-lente]").forEach((b) => (b.onclick = () => app.setLens(b.dataset.lente)));
  if (ordena) el.querySelectorAll("[data-ordena]").forEach((b) => (b.onclick = () => ordena(b.dataset.ordena)));
  if (escolhe) el.querySelectorAll("[data-escolha]").forEach((s) => (s.onchange = () => escolhe(s.dataset.escolha, s.value)));
  if (segmento) el.querySelectorAll("[data-seg]").forEach((s) => s.querySelectorAll("button").forEach((b) => (b.onclick = () => segmento(s.dataset.seg, b.dataset.v))));
}

/** Linha clicável por mouse e teclado. */
export function clicavel(el, sel, fn) {
  el.querySelectorAll(sel).forEach((tr) => {
    if (!/^(BUTTON|A)$/.test(tr.tagName)) { tr.tabIndex = 0; if (tr.tagName !== "TR") tr.setAttribute("role", "button"); }
    tr.onclick = (e) => { if (!e.target.closest("a, summary, button") || e.target.closest(sel) === e.target) fn(tr, e); };
    tr.onkeydown = (e) => { if (e.target === tr && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); fn(tr, e); } };
  });
}
