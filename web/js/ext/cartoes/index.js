// Cartões para compartilhar: imagens prontas ("Município em números", "Estado em números" e "Lente atual") em três
// formatos (LinkedIn 1200×627, quadrado 1080×1080, stories 1080×1920), desenhadas num canvas fora da tela.
// "Baixar PNG" salva a imagem; "Compartilhar" usa a Web Share API com o arquivo quando o aparelho permite e, senão,
// copia o link profundo (o estado do mapa no hash). A página do município também abre este painel.
// URL: #cartao=muni.<geoid>.<formato> | uf.<UF>.<formato> | lente.<formato>
import { criarPainel, injetarCss, esc, nota, erro, controles, escolha, esqueleto, ligar } from "../kit/index.js";
import { muniContent, ufContent, lensContent, SITE } from "./content.js";
import { renderCard, FORMATS } from "./draw.js";

const ABAS = [
  { id: "muni", nome: "Município", municipal: true },
  { id: "uf", nome: "Estado" },
  { id: "lente", nome: "Lente atual" },
];

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { /* abaixo */ }
  try {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.cssText = "position:fixed;left:-9999px;opacity:0";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    ta.remove();
    return ok;
  } catch { return false; }
}

export function install(app) {
  injetarCss(new URL("../../../css/cartoes.css", import.meta.url).href);
  const M = app.municipio;
  const st = { uf: null, fmt: "linkedin" };
  let model = null, current = null;
  const estado = () => ({ kind: p.aba, geoid: M.get(), uf: st.uf, fmt: st.fmt });
  const ensureModel = async () => (model ||= await M.modelo());

  /** Conteúdo e canvas de um cartão: {kind, geoid?, uf?, fmt} → {content, canvas}. Exposto para testes. */
  async function build(o = estado()) {
    const md = await ensureModel().catch(() => null);
    let c = null;
    if (o.kind === "muni") {
      const m = md?.byGeoid.get(String(o.geoid)) || defaultMuni(md);
      if (!m) return null;
      c = muniContent(app, md, m, o.fmt === "linkedin" ? 6 : 8);
    } else if (o.kind === "uf") {
      c = ufContent(app, md, o.uf || defaultUf(), o.fmt === "linkedin" ? 6 : 8);
    } else {
      c = lensContent(app, md, app.state.lens);
    }
    if (!c) return null;
    return { content: c, canvas: renderCard(app, c, o.fmt) };
  }
  function defaultMuni(md) {
    if (!md) return null;
    if (M.get() && md.byGeoid.get(M.get())) return md.byGeoid.get(M.get());
    return md.munis.reduce((a, b) => (b.pop > a.pop ? b : a), md.munis[0]);
  }
  function defaultUf() {
    return M.info()?.uf || "MT";
  }

  // --- painel ------------------------------------------------------------------------------------------------------
  const p = criarPainel(app, {
    id: "cartoes", botao: "btn-cartoes", icone: "share", rotulo: "Cartões", grupo: "ferramentas", largura: 560,
    dica: "Cartões para compartilhar: imagem pronta de um município, estado ou da lente atual (LinkedIn, Instagram, WhatsApp, stories)",
    titulo: "Cartões para compartilhar", abas: ABAS, chave: "cartao",
    lerLink: (aba) => (aba === "muni" ? `muni.${M.get() || ""}.${st.fmt}` : aba === "uf" ? `uf.${st.uf || ""}.${st.fmt}` : `lente.${st.fmt}`),
    abrirLink(v) {
      const [kind, a, b] = v.split(".");
      st.fmt = FORMATS[b] ? b : FORMATS[a] ? a : st.fmt;
      if (kind === "muni" && /^\d{7}$/.test(a)) M.set(a, { origem: "link" });
      if (kind === "uf" && a) st.uf = a.toUpperCase();
      return ABAS.some((x) => x.id === kind) ? kind : "lente";
    },
    carregar: ensureModel,
    aoUf: (uf) => { if (p.aba !== "uf") return false; st.uf = uf; p.redesenhar(); return true; },
    aoFechar: () => { current = null; },
    desenhar,
  });

  async function desenhar(el, aba) {
    st.uf ||= defaultUf();
    const ufs = (app.data.states || []).map((s) => [s.abbr, s.name]).sort((a, b) => a[1].localeCompare(b[1], "pt-BR")), lens = app.state.lens;
    el.innerHTML = `${aba === "uf" ? controles(escolha("uf", "Estado", ufs, st.uf)) : aba === "lente" ? nota(`${lens ? `Lente: <b>${esc(lens.name)}</b>.` : "Sem lente ligada (terreno)."} Troque a lente no mapa e o cartão acompanha.`)
        : M.get() ? "" : nota("Sem município escolhido, o cartão mostra o mais populoso do país.")}
      <div class="ct-fmts" role="group" aria-label="Formato">${Object.entries(FORMATS).map(([id, f]) => `<button type="button" data-f="${id}" aria-pressed="${id === st.fmt}"><b>${f.name}</b><small>${f.hint}</small></button>`).join("")}</div>
      <div class="ct-prev">${esqueleto("Desenhando o cartão…", 4)}</div>
      <div class="k-acoes"><button type="button" class="k-btn forte ct-dl" disabled>Baixar PNG</button><button type="button" class="k-btn ct-share" disabled>Compartilhar</button><button type="button" class="k-btn ct-link" disabled>Copiar link</button></div>
      ${nota("Números oficiais das fontes citadas na imagem; razões calculadas pelo projeto vêm marcadas com *.")}`;
    ligar(app, el, { escolhe: (_, v) => { st.uf = v; p.redesenhar(); app.hash.update(); } });
    el.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => { st.fmt = b.dataset.f; p.redesenhar(); app.hash.update(); }));
    const vez = p.vez, prev = el.querySelector(".ct-prev");
    let c = null;
    try { c = await build(); } catch (err) { console.error("cartoes: falha ao desenhar", err); }
    if (p.vez !== vez || !p.aberto) return;
    current = c;
    if (!c) { prev.innerHTML = erro("Não foi possível montar este cartão."); prev.querySelector("[data-tentar]").onclick = () => p.redesenhar(); return; }
    const img = new Image();
    img.alt = `Prévia do cartão: ${c.content.title}`;
    img.src = c.canvas.toDataURL("image/png");
    prev.replaceChildren(img);
    el.querySelector(".ct-dl").onclick = download;
    el.querySelector(".ct-share").onclick = share;
    el.querySelector(".ct-link").onclick = async () => app.ui.toast?.((await copyText(linkFor())) ? "Link copiado." : "Não foi possível copiar o link.");
    el.querySelectorAll(".k-acoes button").forEach((b) => (b.disabled = false));
  }

  const fileName = () => `${current.content.file}-${st.fmt}.png`;
  const toBlob = (cv) => new Promise((res) => cv.toBlob(res, "image/png"));
  function linkFor() {
    if (!current) return SITE;
    if (current.content.kind === "lens") {
      // Lente: o link leva o estado completo do mapa (lente, seleção, enquadramento) do hash atual.
      app.hash.flush?.();
      const h = location.hash.replace(/(^#|&)cartao=[^&]*/g, "").replace(/^#?&?/, "");
      return SITE + (h ? "#" + h : current.content.link.slice(SITE.length));
    }
    return current.content.link;
  }
  async function download() {
    if (!current) return;
    const blob = await toBlob(current.canvas);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = fileName();
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }
  async function share() {
    if (!current) return;
    const link = linkFor();
    const c = current.content;
    try {
      const blob = await toBlob(current.canvas);
      const file = new File([blob], fileName(), { type: "image/png" });
      if (navigator.canShare?.({ files: [file] })) {
        await navigator.share({ files: [file], title: `${c.title} · brasilciv`, text: `${c.kicker}: ${c.title}. Veja no mapa: ${link}` });
        return;
      }
    } catch (err) {
      if (err?.name === "AbortError") return;
      console.info("cartoes: compartilhamento com arquivo indisponível", err);
    }
    app.ui.toast?.((await copyText(link)) ? "Link copiado (este navegador não compartilha imagens). Use “Baixar PNG” para a imagem." : "Não foi possível copiar o link.");
  }

  app.on("lens", () => { if (p.aberto && p.aba === "lente") p.redesenhar(); });

  app.cartoes = {
    /** o: {kind: "muni" | "uf" | "lente", geoid?, uf?, fmt?} */
    open: (o = {}) => { if (o.geoid) M.set(o.geoid, { origem: "cartao" }); if (o.uf) st.uf = o.uf; if (FORMATS[o.fmt]) st.fmt = o.fmt; return p.abrir(o.kind); },
    close: () => p.fechar(), build, get state() { return estado(); },
  };
}
