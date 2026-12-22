// Moldura única dos painéis laterais. Um painel aberto por vez, sempre à direita (app.ui.dock("right")); no celular é
// uma folha inferior que se arrasta entre meia tela e tela cheia. Cuida do que se repete: cabeçalho, abas, município
// atual, corpo rolável, rodapé de fontes, Esc, foco, aria, botão do topo, link (#chave=valor), carregando e erro.
// Publica a largura em --painel-w (:root; 0px fechado ou no celular). Contrato em docs/ARCHITECTURE.md.
//
//   const p = criarPainel(app, {
//     id, botao: "btn-x", icone: "id de icons.js", rotulo, dica, titulo, largura = 480,
//     abas: [{id, nome, municipal?}],      municipal: a aba usa o município atual (mostra o seletor)
//     carregar: async () => {…},           roda uma vez; se falhar, mostra o erro com "Tentar de novo"
//     desenhar(corpo, aba, p) {…},         enche o corpo (elemento vazio)
//     fontes: (aba) => html,               rodapé
//     chave: "agro", lerLink(aba) → texto | null, abrirLink(valor) → aba   link compartilhável
//     aoMunicipio(info, p), aoUf(sigla, p) → true se o painel trata, aoAbrir(p), aoFechar(p)
//   });
//   p.abrir(aba?), p.fechar(), p.ir(aba), p.redesenhar(), p.aberto, p.aba, p.corpo
import { icon } from "../../ui/icon.js";
import { hasIcon } from "../../icons.js";
import { esc } from "./fmt.js";
import { esqueleto, erro } from "./pecas.js";

const CSS = new URL("../../../css/kit.css", import.meta.url).href;
export function injetarCss(href = CSS) {
  if ([...document.styleSheets].some((s) => s.href === href) || document.querySelector(`link[href="${href}"]`)) return;
  const l = document.createElement("link");
  l.rel = "stylesheet";
  l.href = href;
  document.head.appendChild(l);
}

export const celular = () => matchMedia("(max-width: 700px)").matches;

/**
 * app.loadData guarda também a falha; aqui uma nova tentativa busca o arquivo de novo, para "Tentar de novo" funcionar.
 * Rejeita com uma mensagem legível quando não há dados.
 */
export async function carregarDados(app, nome) {
  const d = app.data[nome] || (await app.loadData(nome));
  if (d) return d;
  const r = await fetch(`data/${nome}.json`).catch(() => null);
  if (!r?.ok) throw new Error(`O arquivo data/${nome}.json não chegou${r ? ` (HTTP ${r.status})` : ". Verifique a conexão"}.`);
  return (app.data[nome] = await r.json());
}

/** Estado compartilhado por todos os painéis (um por app). */
function gerente(app) {
  if (app._paineis) return app._paineis;
  injetarCss();
  const g = { atual: null, el: null, todos: new Map(), deslize: null };
  app._paineis = g;
  const publica = () => {
    const w = g.atual && g.el && !g.el.hidden && !celular() ? Math.round(g.el.getBoundingClientRect().width) : 0;
    document.documentElement.style.setProperty("--painel-w", `${w}px`);
  };
  g.publica = publica;
  publica();
  addEventListener("resize", publica);

  g.solta = (desmonta) => { // devolve a doca: fecha, ou só larga (outro dono, como a tela da região, já a ocupou)
    const el = g.el;
    g.atual = null;
    document.body.classList.remove("painel-aberto", "painel-municipal", "painel-cheio");
    if (el) {
      el.classList.remove("k-painel", "k-cheia", "k-arrasta");
      el.style.transform = "";
      el.style.height = "";
      delete el.dataset.painel;
      if (desmonta) app.ui.undock("right");
    }
    publica();
    app.emit("painel", null);
  };

  app.on("escape", () => {
    if (!g.atual) return false;
    g.atual.fechar();
    return true;
  });
  // Outro modo (a tela da região da cidade) toma a mesma doca: o painel sai sem desmontá-la.
  app.on("mode", (m) => { if (m?.name && g.atual) g.atual._perde(); });
  // Uma seleção no mapa ou na busca abre o quadro da cidade ou do estado: com um painel aberto, vale o painel.
  app.on("select", (sel) => {
    const p = g.atual;
    if (!p || !sel || app.mode) return;
    const uf = sel.kind === "state" ? sel.info?.abbr || sel.state?.abbr : null;
    const fica = sel.kind === "city" ? p.municipal() : p.cfg.aoUf?.(uf, p) === true;
    queueMicrotask(() => { if (fica) app.clearSelection(); else p.fechar(); });
  });
  return g;
}

// --- folha inferior: arrastar pelo cabeçalho -------------------------------------------------------------------------
function ligarArraste(el, p) {
  const topo = el.querySelector(".k-topo");
  let a = null;
  topo.addEventListener("pointerdown", (e) => {
    if (!celular() || e.target.closest("button, a, input, select, .k-abas")) return;
    a = { y: e.clientY, h: el.getBoundingClientRect().height, t: performance.now(), id: e.pointerId };
    topo.setPointerCapture(e.pointerId);
    el.classList.add("k-arrasta");
  });
  topo.addEventListener("pointermove", (e) => {
    if (!a || e.pointerId !== a.id) return;
    a.dy = e.clientY - a.y;
    el.style.height = `${Math.max(90, Math.min(innerHeight - 40, a.h - a.dy))}px`;
  });
  const fim = (e) => {
    if (!a || e.pointerId !== a.id) return;
    const { dy = 0, t } = a, v = dy / Math.max(1, performance.now() - t);
    a = null;
    el.classList.remove("k-arrasta");
    el.style.height = "";
    if (Math.abs(dy) < 8) return;
    const cheia = el.classList.contains("k-cheia");
    if (dy < -40 || v < -0.5) p.expandir(true);
    else if (cheia && dy < innerHeight * 0.55 && dy > 40) p.expandir(false);
    else if (dy > 110 || v > 0.6) p.fechar();
  };
  topo.addEventListener("pointerup", fim);
  topo.addEventListener("pointercancel", fim);
}

// --- foco através de um redesenho --------------------------------------------------------------------------------------
const FOCAVEL = "button, select, input, a[href], summary, [tabindex]";
const lembraFoco = (corpo) => {
  const a = document.activeElement;
  return a && corpo.contains(a) ? { i: [...corpo.querySelectorAll(FOCAVEL)].indexOf(a), tag: a.tagName } : null;
};
const voltaFoco = (corpo, f) => {
  if (!f) return;
  const e = corpo.querySelectorAll(FOCAVEL)[f.i];
  if (e?.tagName === f.tag) e.focus({ preventScroll: true });
};

export function criarPainel(app, cfg) {
  const g = gerente(app);
  const abas = cfg.abas || [];
  let aberto = false, corpo = null, pronto = false, falha = null, carga = null, volta = null, aba = abas[0]?.id ?? null, vez = 0;

  const btn = cfg.botao ? app.ui.addTopButton({
    id: cfg.botao, icon: cfg.icone, label: cfg.rotulo, title: cfg.dica, grupo: cfg.grupo,
    onClick: () => (aberto ? p.fechar() : p.abrir()),
  }) : null;
  btn?.setAttribute("aria-expanded", "false");
  btn?.setAttribute("aria-controls", "painel");

  const daAba = () => abas.find((t) => t.id === aba) || abas[0] || {};
  const municipal = () => !!(cfg.municipal || daAba().municipal);

  const p = {
    cfg, municipal,
    get aberto() { return aberto; },
    get aba() { return aba; },
    get corpo() { return corpo; },
    get botao() { return btn; },
    /** Abre o painel (fechando o que estiver aberto). */
    async abrir(t) {
      if (t != null && abas.some((x) => x.id === t)) aba = t;
      if (app.mode) app.setMode(null);
      const novo = !aberto;
      if (g.atual && g.atual !== p) g.atual.fechar({ troca: true });
      if (novo) volta = document.activeElement;
      g.atual = p;
      aberto = true;
      if (app.state.selectedCity || app.state.selectedState != null) app.clearSelection();
      g.el = app.ui.dock("right", { width: typeof cfg.largura === "function" ? cfg.largura() : cfg.largura || 480, label: cfg.titulo });
      g.el.classList.add("k-painel");
      g.el.id = "painel";
      g.el.dataset.painel = cfg.id;
      if (cfg.cheia) p.expandir(true); else if (novo) g.el.classList.remove("k-cheia");
      document.body.classList.add("painel-aberto");
      btn?.setAttribute("aria-expanded", "true");
      btn?.classList.add("active");
      if (novo || !corpo) moldura(); else marcaAbas();
      cfg.aoAbrir?.(p);
      app.emit("painel", { id: cfg.id });
      p.redesenhar();
      if (novo) g.el.querySelector(".k-titulo")?.focus({ preventScroll: true });
      g.publica();
      app.hash.update();
      if (!pronto) await carrega();
      return p;
    },
    fechar({ troca = false } = {}) {
      if (!aberto) return;
      aberto = false;
      vez++;
      p._limpa();
      if (g.atual === p) g.solta(!troca);
      const f = volta;
      volta = null;
      if (!troca && (document.activeElement === document.body || !document.activeElement)) (f && document.contains(f) && f.offsetParent ? f : btn)?.focus?.({ preventScroll: true });
      app.hash.update();
    },
    _perde() { aberto = false; vez++; p._limpa(); g.solta(false); },
    _limpa() {
      btn?.setAttribute("aria-expanded", "false");
      btn?.classList.remove("active");
      corpo = null;
      cfg.aoFechar?.(p);
    },
    /** Troca de aba. */
    ir(t) {
      if (abas.some((x) => x.id === t)) aba = t;
      if (!aberto) return p.abrir(aba);
      marcaAbas();
      p.redesenhar({ topo: true });
      app.hash.update();
      return p;
    },
    /** Redesenha o corpo, mantendo a rolagem e o foco. */
    redesenhar({ topo = false } = {}) {
      if (!aberto || !corpo) return;
      const el = g.el, y = topo ? 0 : corpo.scrollTop, f = lembraFoco(corpo), minha = ++vez;
      document.body.classList.toggle("painel-municipal", municipal());
      el.querySelector(".k-muni")?.toggleAttribute("hidden", !municipal());
      const pe = p._pe;
      if (falha) {
        corpo.innerHTML = erro("Não foi possível carregar os dados deste painel.", String(falha.message || falha));
        pe.hidden = true;
        corpo.querySelector("[data-tentar]").onclick = () => { falha = null; carga = null; p.redesenhar(); carrega(); };
        return;
      }
      if (!pronto) { corpo.innerHTML = esqueleto(); pe.hidden = true; return; }
      const caixa = document.createElement("div");
      caixa.className = `k-corpo-c p-${cfg.id}`;
      corpo.replaceChildren(caixa);
      try {
        cfg.desenhar(caixa, aba, p);
      } catch (err) {
        console.error(`painel ${cfg.id}: falha ao desenhar`, aba, err);
        caixa.innerHTML = erro("Não foi possível montar esta aba.", String(err.message || err));
        caixa.querySelector("[data-tentar]").onclick = () => p.redesenhar();
      }
      if (minha !== vez && !aberto) return;
      const fontes = cfg.fontes?.(aba) || "";
      pe.hidden = !fontes;
      pe.innerHTML = fontes ? `<details><summary>Fontes e datas dos dados</summary><div class="k-pe-c">${fontes}</div></details>` : "";
      corpo.appendChild(pe);
      corpo.scrollTop = y;
      voltaFoco(corpo, f);
    },
    /** Folha do celular: tela cheia (true) ou meia tela (false). */
    expandir(sim) {
      g.el?.classList.toggle("k-cheia", !!sim);
      document.body.classList.toggle("painel-cheio", !!sim);
      const b = g.el?.querySelector(".k-alca");
      if (b) { b.setAttribute("aria-expanded", String(!!sim)); b.setAttribute("aria-label", sim ? "Reduzir o painel" : "Expandir o painel"); }
    },
    /** A página abre enquanto os dados chegam: `vale(n)` diz se a mesma tela ainda está na frente. */
    get vez() { return vez; },
  };

  async function carrega() {
    carga ||= Promise.resolve().then(() => cfg.carregar?.());
    try {
      await carga;
      pronto = true;
      falha = null;
    } catch (err) {
      console.warn(`painel ${cfg.id}:`, err);
      falha = err;
      carga = null;
    }
    p.redesenhar();
    if (aberto) app.hash.update();
  }

  function marcaAbas() {
    g.el.querySelectorAll(".k-abas [role=tab]").forEach((b) => {
      const on = b.dataset.aba === aba;
      b.setAttribute("aria-selected", String(on));
      b.tabIndex = on ? 0 : -1;
      if (on) b.scrollIntoView({ block: "nearest", inline: "center" });
    });
    corpo?.setAttribute("aria-label", daAba().nome || cfg.titulo);
  }

  function moldura() {
    const el = g.el;
    const ic = hasIcon(cfg.icone) ? icon(cfg.icone, "", { size: 20 }) : `<span class="emoji" aria-hidden="true">${esc(cfg.icone)}</span>`;
    el.innerHTML = `<div class="k-topo">
        <button type="button" class="k-alca" aria-expanded="false" aria-label="Expandir o painel"></button>
        <div class="k-cab"><span class="k-cab-ic">${ic}</span><h2 class="k-titulo" tabindex="-1">${esc(cfg.titulo)}</h2>
          <button type="button" class="k-x" aria-label="Fechar o painel ${esc(cfg.titulo)}" title="Fechar (Esc)">${icon("close", "✕", { size: 13 })}</button></div>
        ${abas.length > 1 ? `<div class="k-abas" role="tablist" aria-label="${esc(cfg.titulo)}">${abas.map((t) => `<button type="button" role="tab" data-aba="${t.id}" aria-controls="k-corpo">${esc(t.nome)}</button>`).join("")}</div>` : ""}
        <div class="k-muni" hidden></div></div>
      <div class="k-corpo" id="k-corpo" ${abas.length > 1 ? 'role="tabpanel"' : ""}><footer class="k-pe" hidden></footer></div>`;
    corpo = el.querySelector(".k-corpo");
    // O rodapé nasce dentro do corpo e é recolocado no fim a cada desenho.
    const pe = el.querySelector(".k-pe");
    p._pe = pe;
    el.querySelector(".k-x").onclick = () => p.fechar();
    el.querySelector(".k-alca").onclick = () => p.expandir(!el.classList.contains("k-cheia"));
    const tl = el.querySelector(".k-abas");
    if (tl) {
      tl.querySelectorAll("button").forEach((b) => (b.onclick = () => p.ir(b.dataset.aba)));
      tl.onkeydown = (e) => {
        const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
        if (!d) return;
        e.preventDefault(); e.stopPropagation();
        const k = abas.findIndex((t) => t.id === aba);
        p.ir(abas[(k + d + abas.length) % abas.length].id);
        tl.querySelector('[aria-selected="true"]').focus();
      };
      marcaAbas();
    }
    app.municipio?.seletor?.(el.querySelector(".k-muni"));
    p.expandir(!!cfg.cheia);
    ligarArraste(el, p);
  }

  app.on("municipio", (m) => {
    cfg.aoMunicipio?.(m, p);
    if (aberto && municipal() && pronto) { p.redesenhar({ topo: true }); app.hash.update(); }
  });

  if (cfg.chave) {
    app.hash.register(cfg.chave, {
      get: () => (aberto ? cfg.lerLink?.(aba) ?? aba ?? "1" : null),
      set: (v) => {
        if (!v) { if (aberto) p.fechar(); return; }
        const t = cfg.abrirLink ? cfg.abrirLink(v, p) : v;
        if (t === false) return;
        if (aberto) p.ir(t ?? aba); else p.abrir(t ?? aba);
      },
    });
  }
  g.todos.set(cfg.id, p);
  return p;
}
