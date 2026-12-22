// Cartões para compartilhar: imagens prontas ("Município em números", "Estado em números" e "Lente atual") em três
// formatos (LinkedIn 1200×627, quadrado 1080×1080, stories 1080×1920), desenhadas num canvas fora da tela.
// "Baixar PNG" salva a imagem; "Compartilhar" usa a Web Share API com o arquivo quando o aparelho permite e, senão,
// copia o link profundo (o estado do mapa no hash). Também há um botão "Cartão" na ficha do painel Dados.
// URL: #cartao=muni.<geoid>.<formato> | uf.<UF>.<formato> | lente.<formato>
import { createModel } from "../dados/model.js";
import { muniPicker } from "../dados/ui.js";
import { esc } from "../../format.js";
import { muniContent, ufContent, lensContent, SITE } from "./content.js";
import { renderCard, FORMATS } from "./draw.js";

const CSS_HREF = new URL("../../../css/cartoes.css", import.meta.url).href;
const KINDS = [
  { id: "muni", name: "Município" },
  { id: "uf", name: "Estado" },
  { id: "lente", name: "Lente atual" },
];

function injectCss() {
  if (document.getElementById("cartoes-css")) return;
  const l = document.createElement("link");
  l.id = "cartoes-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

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
  injectCss();
  const st = { open: false, kind: "muni", geoid: null, uf: null, fmt: "linkedin" };
  let model = null, loading = null, el = null, current = null;

  const ensureModel = () => {
    if (model) return Promise.resolve(model);
    if (app.dados?.model) return Promise.resolve((model = app.dados.model));
    loading = loading || app.loadCounties().then((file) => (model = createModel(file, app.w)));
    return loading;
  };

  /** Conteúdo e canvas de um cartão: {kind, geoid?, uf?, fmt} → {content, canvas}. Exposto para testes. */
  async function build(o = st) {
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
    const f = app.dados?.ctx?.ficha;
    if (f) return f;
    const city = app.state.selectedCity;
    if (city) {
      const list = md.munis.filter((m) => m.city === city.id);
      const m = list.find((x) => x.name === city.name) || list.sort((p, q) => q.pop - p.pop)[0];
      if (m) return m;
    }
    return md.munis.reduce((a, b) => (b.pop > a.pop ? b : a), md.munis[0]);
  }
  function defaultUf() {
    const i = app.state.selectedState;
    const ws = app.w.raw.states || [];
    if (i != null && ws[i]) return ws[i].abbr;
    const m = model && st.geoid ? model.byGeoid.get(st.geoid) : null;
    return m?.uf || "MT";
  }

  // --- janela ------------------------------------------------------------------------------------------------------
  const btn = app.ui.addTopButton({
    id: "btn-cartoes", icon: "🖼️", label: "Cartões",
    title: "Cartões para compartilhar: imagem pronta de um município, estado ou da lente atual (LinkedIn, Instagram, WhatsApp, stories)",
    onClick: () => (st.open ? close() : show()),
  });

  async function show(o = {}) {
    Object.assign(st, o, { open: true });
    if (!el) {
      el = document.createElement("div");
      el.className = "ct-modal";
      el.setAttribute("role", "dialog");
      el.setAttribute("aria-modal", "true");
      el.setAttribute("aria-label", "Cartões para compartilhar");
      el.addEventListener("click", (e) => { if (e.target === el) close(); });
      document.body.appendChild(el);
    }
    el.hidden = false;
    btn?.classList.add("active");
    await ensureModel().catch(() => null);
    if (st.kind === "muni" && !st.geoid) st.geoid = defaultMuni(model)?.geoid || null;
    if (st.kind === "uf" && !st.uf) st.uf = defaultUf();
    await render();
    app.hash.update();
  }
  function close() {
    if (!st.open) return;
    st.open = false;
    if (el) el.hidden = true;
    btn?.classList.remove("active");
    app.hash.update();
  }

  async function render() {
    if (!st.open || !el) return;
    const ufs = (app.data.states || []).map((s) => s.abbr).sort();
    const lens = app.state.lens;
    const m = model?.byGeoid.get(String(st.geoid));
    el.innerHTML = `<div class="ct-box panel">
      <div class="ct-top"><b>Cartões para compartilhar</b><button class="icon-btn ct-close" aria-label="Fechar" title="Fechar (Esc)">✕</button></div>
      <div class="yr-tabs ct-tabs" role="tablist">${KINDS.map((k) => `<button role="tab" data-k="${k.id}" aria-selected="${k.id === st.kind}">${k.name}</button>`).join("")}</div>
      <div class="ct-pickrow">${st.kind === "muni"
        ? `<div class="ct-pick"></div><span class="ct-cur">${m ? `${esc(m.name)} · ${esc(m.uf)}` : ""}</span>`
        : st.kind === "uf"
          ? `<label>Estado <select class="ct-uf">${ufs.map((u) => `<option ${u === st.uf ? "selected" : ""}>${u}</option>`).join("")}</select></label>`
          : `<span class="ct-cur">${lens ? `Lente: <b>${esc(lens.name)}</b>` : "Sem lente ligada (terreno)"} · troque a lente no mapa e o cartão acompanha.</span>`}</div>
      <div class="ct-fmts" role="radiogroup" aria-label="Formato">${Object.entries(FORMATS).map(([id, f]) =>
        `<button role="radio" data-f="${id}" aria-checked="${id === st.fmt}"><b>${f.name}</b><small>${f.hint}</small></button>`).join("")}</div>
      <div class="ct-prev ct-${st.fmt}"><p class="muted">Desenhando…</p></div>
      <div class="ct-actions">
        <button class="btn ct-dl">⬇ <span>Baixar PNG</span></button>
        <button class="btn ct-share">🔗 <span>Compartilhar</span></button>
        <button class="btn ct-link"><span>Copiar link</span></button>
      </div>
      <p class="ct-foot muted">Números oficiais das fontes citadas na imagem; razões calculadas pelo projeto vêm marcadas com *.</p>
    </div>`;
    el.querySelector(".ct-close").onclick = close;
    el.querySelectorAll("[data-k]").forEach((b) => (b.onclick = () => { st.kind = b.dataset.k; show(); }));
    el.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => { st.fmt = b.dataset.f; render(); app.hash.update(); }));
    el.querySelector(".ct-uf")?.addEventListener("change", (e) => { st.uf = e.target.value; render(); app.hash.update(); });
    const pick = el.querySelector(".ct-pick");
    if (pick && model) muniPicker(pick, model, (x) => { st.geoid = x.geoid; render(); app.hash.update(); }, { placeholder: "Buscar município" });
    el.querySelector(".ct-dl").onclick = download;
    el.querySelector(".ct-share").onclick = share;
    el.querySelector(".ct-link").onclick = async () => app.ui.toast?.((await copyText(linkFor())) ? "Link copiado." : "Não foi possível copiar o link.");
    try {
      current = await build(st);
    } catch (err) {
      console.error("cartoes: falha ao desenhar", err);
      current = null;
    }
    const prev = el.querySelector(".ct-prev");
    if (!current) { prev.innerHTML = `<p class="muted">Não foi possível montar este cartão.</p>`; return; }
    const img = new Image();
    img.alt = `Prévia do cartão: ${current.content.title}`;
    img.src = current.canvas.toDataURL("image/png");
    prev.replaceChildren(img);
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

  // --- gancho na ficha do painel Dados ----------------------------------------------------------------------------------
  const hook = () => {
    const box = document.querySelector(".dd-head-muni .dd-actions");
    if (!box || box.querySelector(".ct-ficha")) return;
    const b = document.createElement("button");
    b.className = "btn ct-ficha";
    b.type = "button";
    b.title = "Imagem pronta deste município para LinkedIn, Instagram, WhatsApp ou stories";
    b.innerHTML = `<span aria-hidden="true">🖼️</span><span>Cartão</span>`;
    b.onclick = () => { const f = app.dados?.ctx?.ficha; show({ kind: "muni", geoid: f?.geoid || st.geoid }); };
    box.appendChild(b);
  };
  let hookQueued = false;
  new MutationObserver(() => {
    if (hookQueued) return;
    hookQueued = true;
    requestAnimationFrame(() => { hookQueued = false; hook(); });
  }).observe(document.body, { childList: true, subtree: true });

  app.on("lens", () => { if (st.open && st.kind === "lente") render(); });
  app.on("escape", () => { if (!st.open) return false; close(); return true; });

  app.hash.register("cartao", {
    get() {
      if (!st.open) return null;
      if (st.kind === "muni") return `muni.${st.geoid || ""}.${st.fmt}`;
      if (st.kind === "uf") return `uf.${st.uf || ""}.${st.fmt}`;
      return `lente.${st.fmt}`;
    },
    set(v) {
      if (!v) { close(); return; }
      const [kind, a, b] = v.split(".");
      const fmt = FORMATS[b] ? b : FORMATS[a] ? a : st.fmt;
      if (kind === "muni") show({ kind, geoid: a || null, fmt });
      else if (kind === "uf") show({ kind, uf: (a || "").toUpperCase() || null, fmt });
      else show({ kind: "lente", fmt });
    },
  });

  app.cartoes = { open: show, close, build, state: st };
}
