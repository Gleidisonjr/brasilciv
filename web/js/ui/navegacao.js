// Navegação: os cinco menus do topo e, no celular, a barra inferior com a folha de painéis.
//
// Os módulos continuam chamando app.ui.addTopButton({id, icon, label, title, onClick}); aqui se decide em que menu o
// botão mora (GRUPO_DE), com que ícone e com que frase. Um id desconhecido vai para Ferramentas, ou para a opção
// `grupo` se o módulo a informar. Os botões existem no DOM o tempo todo (menu fechado = display:none), então
// document.getElementById("btn-agro").click() abre o painel com o menu fechado.
//
// No computador cada menu é um botão com aria-expanded e uma lista (padrão "disclosure navigation"): Enter/Espaço/↓
// abrem, ↑ ↓ Home End andam, ← → trocam de menu, Esc fecha. No celular o mesmo <nav> vira uma folha.
import { esc } from "../format.js";
import { ico, temIcone } from "./icones.js";

export const MENUS = [
  { id: "explorar", nome: "Explorar", itens: ["btn-municipio", "btn-historias", "btn-tour", "btn-timeline", "btn-pergunte"] },
  { id: "economia", nome: "Economia", itens: ["btn-conjuntura", "btn-regional", "btn-trabalho", "btn-agro", "btn-comex", "btn-receitas", "btn-gasto"] },
  { id: "social", nome: "Social", itens: ["btn-demografia", "btn-moradia", "tema:social", "tema:saude", "tema:educacao"] },
  { id: "territorio", nome: "Território", itens: ["tema:ambiente", "tema:clima", "tema:energia", "tema:territorio", "camadas"] },
  { id: "ferramentas", nome: "Ferramentas", itens: ["btn-dados", "btn-cartoes", "btn-relatorio", "btn-share", "btn-pedia", "link:catalogo", "link:sobre", "btn-help"] },
];
const GRUPO_DE = new Map(MENUS.flatMap((m) => m.itens.map((i) => [i, m.id])));

// id → [ícone, nome no menu, o que mostra]. O título completo do módulo continua no atributo title do botão.
const TEXTO = {
  "btn-municipio": ["municipio", "Município", "Os números de um município e a posição dele no estado e no país"],
  "btn-historias": ["historias", "Histórias guiadas", "Oito roteiros curtos que explicam os dados no mapa"],
  "btn-tour": ["tour", "Tour rápido", "Seis passos para aprender a usar o mapa"],
  "btn-timeline": ["tempo", "Linha do tempo", "O PIB de cada município, ano a ano, de 2002 a 2023"],
  "btn-pergunte": ["pergunta", "Pergunte ao mapa", "Perguntas prontas sobre os municípios, ou a sua em SQL"],
  "btn-conjuntura": ["conjuntura", "Conjuntura", "Juros, inflação, câmbio, atividade e emprego, mês a mês"],
  "btn-regional": ["regional", "Economia regional", "Em que cada lugar se especializa e a desigualdade entre municípios"],
  "btn-trabalho": ["trabalho", "Trabalho", "Salários, setores, escolaridade e informalidade"],
  "btn-agro": ["agro", "Agro", "Produção do campo, crédito rural, seguro e preços"],
  "btn-comex": ["comex", "Comércio exterior", "O que cada município vende e compra, e de quem"],
  "btn-receitas": ["receitas", "Receitas das prefeituras", "De onde vem o dinheiro de cada prefeitura"],
  "btn-gasto": ["gasto", "Gasto das prefeituras", "Educação e saúde, ao lado de cidades do mesmo porte"],
  "btn-demografia": ["demografia", "População", "Idades, crescimento, migração e benefícios do INSS"],
  "btn-moradia": ["moradia", "Moradia", "Déficit habitacional, preços, aluguel e Minha Casa, Minha Vida"],
  "btn-dados": ["dados", "Tabela de dados", "Comparar municípios, cruzar duas lentes e baixar em CSV"],
  "btn-cartoes": ["cartoes", "Cartões", "Uma imagem pronta para postar, de um lugar ou da lente atual"],
  "btn-relatorio": ["relatorio", "Relatório em PDF", "Um município ou estado em formato ABNT, com fontes"],
  "btn-share": ["share", "Compartilhar", "Copiar o link desta visão ou baixar o mapa em imagem"],
  "btn-pedia": ["pedia", "Almanaque", "O que cada número significa e de onde vem"],
  "btn-help": ["help", "Atalhos e controles", "Teclado, mouse e toque"],
  "link:catalogo": ["catalogo", "Catálogo de fontes", "Todas as bases usadas, com edição e link oficial", "catalogo.html"],
  "link:sobre": ["sobre", "Sobre o projeto", "O que é, quem fez e como os dados são tratados", "sobre.html"],
  "tema:social": ["social", "Proteção social", "Lentes de Bolsa Família, Cadastro Único e benefícios"],
  "tema:saude": ["saude", "Saúde", "Lentes de leitos, nascimentos, óbitos e doenças"],
  "tema:educacao": ["educacao", "Educação", "Lentes de escolaridade e desempenho das escolas"],
  "tema:ambiente": ["ambiente", "Meio ambiente", "Lentes de vegetação, desmatamento, queimadas e áreas protegidas"],
  "tema:clima": ["clima", "Clima e desastres", "Lentes de chuva, calor, secas, enchentes e risco"],
  "tema:energia": ["energia", "Energia", "Lentes de energia solar, tarifa, consumo e vento"],
  "tema:territorio": ["territorio", "Infraestrutura e território", "Lentes de distâncias, veículos e ocupação do solo"],
  camadas: ["camadas", "Camadas do mapa", "Rodovias, ferrovias, portos, usinas e terras indígenas"],
};
const chaveIcone = (id) => String(id || "").replace(/^(btn-|tema:|link:)/, "");
const fone = () => matchMedia("(max-width: 700px)").matches;

/** O miolo de um item de menu. */
function miolo(id, { label, title, icon } = {}) {
  const t = TEXTO[id];
  const nome = t?.[1] || label || title || id;
  // Sem frase própria, usa o title do módulo (sem repetir o nome no começo).
  const frase = t?.[2] || String(title || "").replace(new RegExp(`^${String(nome).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*[:–-]\\s*`, "i"), "");
  const k = t?.[0] || (temIcone(chaveIcone(id)) ? chaveIcone(id) : null);
  const g = k ? ico(k, 20) : icon && !/^[a-z]/.test(icon) ? `<span class="emoji">${esc(icon)}</span>` : ico("geral", 20);
  return `<span class="mn-ic" aria-hidden="true">${g}</span><span class="mn-tx"><span class="lbl">${esc(nome)}</span>${frase ? `<small>${esc(frase)}</small>` : ""}</span>`;
}

export function createNavegacao() {
  const nav = document.getElementById("menus");
  const barra = document.getElementById("nav-celular");
  const fundo = document.getElementById("folha-fundo");
  const acoes = { tema: () => {}, camadas: () => {}, lentes: () => {}, mapa: () => {}, municipio: () => {}, temTema: () => true };
  let aberto = null; // menu aberto no computador
  let folha = null; // "paineis" | "mais" no celular

  // --- montagem ---------------------------------------------------------------------------------------------------
  const guardados = new Map([...nav.querySelectorAll("button[id]")].map((b) => [b.id, b])); // share, help, pedia do HTML
  nav.innerHTML = `<div class="folha-topo"><h2 id="folha-titulo"></h2><button type="button" class="icon-btn folha-x" aria-label="Fechar">${ico("fechar", 18)}</button></div>`
    + MENUS.map((m) => `<div class="mn" data-menu="${m.id}">
      <button type="button" class="mn-cab" id="menu-${m.id}" aria-expanded="false" aria-controls="mn-${m.id}">${m.nome}${ico("seta", 16)}</button>
      <h3 class="mn-tit">${m.nome}</h3><ul class="mn-lista panel" id="mn-${m.id}" aria-label="${m.nome}"></ul></div>`).join("");
  const caixa = (g) => nav.querySelector(`.mn[data-menu="${g}"]`) || nav.querySelector('.mn[data-menu="ferramentas"]');
  const cab = (g) => caixa(g).querySelector(".mn-cab");
  const ordem = (id) => { const m = MENUS.find((x) => x.itens.includes(id)); return m ? m.itens.indexOf(id) : 99; };

  function coloca(el, id, grupo) {
    const ul = caixa(GRUPO_DE.get(id) || grupo || "ferramentas").querySelector(".mn-lista");
    const li = document.createElement("li");
    li.dataset.item = id;
    li.appendChild(el);
    const k = ordem(id);
    const depois = [...ul.children].find((x) => ordem(x.dataset.item) > k);
    ul.insertBefore(li, depois || null);
  }
  for (const [id, b] of guardados) {
    b.className = "mn-item";
    b.innerHTML = miolo(id);
    coloca(b, id);
  }
  for (const [id, t] of Object.entries(TEXTO)) {
    if (id.startsWith("link:")) {
      const a = document.createElement("a");
      a.className = "mn-item";
      a.href = t[3];
      a.innerHTML = miolo(id);
      coloca(a, id);
    } else if (id.startsWith("tema:") || id === "camadas") {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "mn-item mn-atalho";
      b.dataset.atalho = id;
      b.innerHTML = miolo(id);
      coloca(b, id);
    }
  }

  /** app.ui.addTopButton (ver app/api.js). */
  function botao({ id, icon, label = "", title = "", grupo, onClick }) {
    if (id) document.getElementById(id)?.closest("li")?.remove();
    const b = document.createElement("button");
    if (id) b.id = id;
    b.type = "button";
    b.className = "mn-item btn-ext";
    if (title) b.title = title;
    b.setAttribute("aria-label", TEXTO[id]?.[1] || label || title || id || "Painel");
    b.innerHTML = miolo(id, { label, title, icon });
    if (onClick) b.addEventListener("click", (e) => onClick(e, b));
    coloca(b, id || `x${nav.querySelectorAll("li").length}`, MENUS.some((m) => m.id === grupo) ? grupo : null);
    return b;
  }

  // --- estado dos painéis -------------------------------------------------------------------------------------------
  // Uns módulos marcam o botão com aria-expanded, outros só com a classe active: aqui os dois passam a concordar, e o
  // menu que contém um painel aberto fica marcado.
  const estaAberto = (b) => b.classList.contains("active") || b.getAttribute("aria-expanded") === "true" || b.getAttribute("aria-pressed") === "true";
  const ouvintes = new Set();
  const antes = new WeakMap();
  function sincroniza() {
    for (const b of nav.querySelectorAll("button.mn-item[id]")) {
      if (b.classList.contains("active") && b.getAttribute("aria-expanded") !== "true" && !b.hasAttribute("aria-pressed")) { b.dataset.exp = "1"; b.setAttribute("aria-expanded", "true"); }
      else if (!b.classList.contains("active") && b.dataset.exp) { delete b.dataset.exp; b.setAttribute("aria-expanded", "false"); }
      const agora = estaAberto(b);
      b.classList.toggle("aberto", agora);
      if ((antes.get(b) || false) !== agora) { antes.set(b, agora); for (const f of ouvintes) f(b, agora); }
    }
    for (const m of MENUS) cab(m.id).classList.toggle("tem-aberto", !!caixa(m.id).querySelector(".mn-item.aberto"));
    marcaBarra();
  }
  new MutationObserver(sincroniza).observe(nav, { subtree: true, attributes: true, attributeFilter: ["class", "aria-expanded", "aria-pressed"], childList: true });

  // --- computador: abrir e fechar ------------------------------------------------------------------------------------
  const itensDe = (g) => [...caixa(g).querySelectorAll(".mn-item")].filter((x) => !x.closest("[hidden]"));
  function abre(g, foco = false) {
    if (fone()) return;
    if (aberto && aberto !== g) fecha(false);
    aberto = g;
    atualizaTemas();
    caixa(g).classList.add("on");
    cab(g).setAttribute("aria-expanded", "true");
    const ul = caixa(g).querySelector(".mn-lista");
    ul.style.left = "";
    const r = ul.getBoundingClientRect(); // não deixa a lista sair pela direita
    if (r.right > innerWidth - 8) ul.style.left = `${innerWidth - 8 - r.right}px`;
    if (foco) itensDe(g)[foco === "fim" ? itensDe(g).length - 1 : 0]?.focus();
  }
  function fecha(devolve = true) {
    if (!aberto) return false;
    const g = aberto;
    aberto = null;
    const dentro = caixa(g).querySelector(".mn-lista").contains(document.activeElement);
    if (dentro && devolve) cab(g).focus({ preventScroll: true });
    caixa(g).classList.remove("on");
    cab(g).setAttribute("aria-expanded", "false");
    return true;
  }
  function atualizaTemas() {
    for (const b of nav.querySelectorAll("[data-atalho^='tema:']")) b.closest("li").hidden = !acoes.temTema(b.dataset.atalho.slice(5));
  }

  // --- celular: folha -------------------------------------------------------------------------------------------------
  let volta = null;
  function abreFolha(qual) {
    if (folha === qual) return fechaFolha();
    if (!folha) volta = document.activeElement;
    folha = qual;
    atualizaTemas();
    nav.dataset.folha = qual;
    document.body.classList.add("folha-aberta");
    document.getElementById("folha-titulo").textContent = qual === "mais" ? "Mais" : "Painéis";
    nav.setAttribute("role", "dialog");
    nav.setAttribute("aria-modal", "true");
    nav.scrollTop = 0;
    fundo.hidden = false;
    nav.querySelector(".folha-x").focus({ preventScroll: true });
    marcaBarra();
  }
  function fechaFolha(devolve = true) {
    if (!folha) return false;
    folha = null;
    delete nav.dataset.folha;
    document.body.classList.remove("folha-aberta");
    nav.removeAttribute("role");
    nav.removeAttribute("aria-modal");
    fundo.hidden = true;
    if (devolve && volta && document.contains(volta)) volta.focus({ preventScroll: true });
    marcaBarra();
    return true;
  }
  fundo.addEventListener("click", () => fechaFolha());

  const BARRA = [["mapa", "Mapa"], ["lentes", "Lentes"], ["municipio", "Município"], ["paineis", "Painéis"], ["mais", "Mais"]];
  barra.innerHTML = BARRA.map(([id, n]) => `<button type="button" data-nav="${id}" id="nav-${id}"${id === "paineis" || id === "mais" ? ' aria-haspopup="dialog" aria-expanded="false"' : ""}>${ico(id, 22)}<span>${n}</span></button>`).join("");
  barra.addEventListener("click", (e) => {
    const b = e.target.closest("[data-nav]");
    if (!b) return;
    const k = b.dataset.nav;
    if (k === "paineis" || k === "mais") return abreFolha(k);
    fechaFolha(false);
    acoes[k]?.();
    marcaBarra();
  });
  let lentesAberto = false;
  function marcaBarra() {
    const painel = !!nav.querySelector(".mn-item.aberto:not(#btn-municipio):not(#btn-share)");
    const mun = !!document.getElementById("btn-municipio")?.classList.contains("aberto");
    const qual = folha || (lentesAberto ? "lentes" : mun ? "municipio" : painel ? "paineis" : "mapa");
    for (const b of barra.children) {
      const on = b.dataset.nav === qual;
      b.classList.toggle("on", on);
      if (b.hasAttribute("aria-haspopup")) b.setAttribute("aria-expanded", String(folha === b.dataset.nav));
      if (on) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
    }
  }

  // Antes de o painel abrir, o foco vai para o título do menu: é para lá que ele volta quando o painel fechar.
  nav.addEventListener("click", (e) => {
    if (!e.target.closest(".mn-item") || !nav.contains(document.activeElement)) return;
    if (aberto) cab(aberto).focus({ preventScroll: true });
    else if (folha) document.getElementById(`nav-${folha}`)?.focus({ preventScroll: true });
  }, true);

  // --- eventos ---------------------------------------------------------------------------------------------------------
  nav.addEventListener("click", (e) => {
    const c = e.target.closest(".mn-cab");
    if (c) { const g = c.closest(".mn").dataset.menu; aberto === g ? fecha() : abre(g); return; }
    if (e.target.closest(".folha-x")) return fechaFolha();
    const it = e.target.closest(".mn-item");
    if (!it) return;
    const at = it.dataset.atalho;
    fecha();
    fechaFolha(false);
    if (at === "camadas") acoes.camadas();
    else if (at) acoes.tema(at.slice(5));
  });
  nav.addEventListener("keydown", (e) => {
    const k = e.key;
    if (k === "Escape" && (aberto || folha)) { e.preventDefault(); e.stopPropagation(); fecha() || fechaFolha(); return; }
    if (folha) {
      if (k === "Tab") { // o foco fica na folha
        const f = [...nav.querySelectorAll("button, a")].filter((x) => x.getClientRects().length);
        const i = f.indexOf(document.activeElement);
        if ((e.shiftKey && i <= 0) || (!e.shiftKey && i === f.length - 1)) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus(); }
      }
      return;
    }
    const caixaAtual = e.target.closest(".mn");
    if (!caixaAtual) return;
    const g = caixaAtual.dataset.menu, i = MENUS.findIndex((m) => m.id === g);
    if (k === "ArrowLeft" || k === "ArrowRight") {
      const n = MENUS[(i + (k === "ArrowRight" ? 1 : -1) + MENUS.length) % MENUS.length].id;
      e.preventDefault();
      const estava = !!aberto;
      cab(n).focus();
      if (estava) abre(n);
      return;
    }
    if (e.target.classList.contains("mn-cab")) {
      if (k === "ArrowDown" || k === "ArrowUp") { e.preventDefault(); abre(g, k === "ArrowUp" ? "fim" : true); }
      return;
    }
    const l = itensDe(g), j = l.indexOf(e.target.closest(".mn-item"));
    const n = { ArrowDown: (j + 1) % l.length, ArrowUp: (j - 1 + l.length) % l.length, Home: 0, End: l.length - 1 }[k];
    if (n != null && j >= 0) { e.preventDefault(); l[n].focus(); }
  });
  nav.addEventListener("focusout", (e) => { if (aberto && e.relatedTarget && !caixa(aberto).contains(e.relatedTarget)) fecha(false); });
  document.addEventListener("pointerdown", (e) => { if (aberto && !caixa(aberto).contains(e.target)) fecha(false); });
  // Com um menu aberto, passar o mouse pelos outros troca de menu, como num menu de programa.
  nav.addEventListener("pointerover", (e) => {
    const c = e.pointerType === "mouse" && aberto && e.target.closest(".mn-cab");
    if (c && c.closest(".mn").dataset.menu !== aberto) abre(c.closest(".mn").dataset.menu);
  });
  matchMedia("(max-width: 700px)").addEventListener?.("change", () => { fecha(false); fechaFolha(false); });
  marcaBarra();

  return {
    botao,
    /** acoes: {tema(id), camadas(), lentes(), mapa(), municipio(), temTema(id)} */
    ligar(a) { Object.assign(acoes, a); atualizaTemas(); },
    abre, fecha, abreFolha, fechaFolha,
    /** O botão sempre visível que representa um item: o título do menu, ou o da barra do celular. */
    ancora(id) {
      if (fone()) return document.getElementById(id === "btn-municipio" ? "nav-municipio" : GRUPO_DE.get(id) === "ferramentas" ? "nav-mais" : "nav-paineis");
      return cab(document.getElementById(id)?.closest(".mn")?.dataset.menu || GRUPO_DE.get(id) || "ferramentas");
    },
    nomeDe: (id) => TEXTO[id]?.[1] || document.getElementById(id)?.querySelector(".lbl")?.textContent || id,
    aoMudar(f) { ouvintes.add(f); return () => ouvintes.delete(f); },
    seletor(on) { lentesAberto = on; marcaBarra(); },
    get isOpen() { return !!(aberto || folha); },
    close() { return fecha() || fechaFolha(); },
  };
}
