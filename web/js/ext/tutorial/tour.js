// Motor do tour: escurece a tela com um recorte (spotlight) em volta do elemento do passo e mostra um balão com
// título, texto, progresso e os botões Anterior / Próximo / Pular. No celular o balão vira uma faixa na parte de
// baixo da tela (ou de cima, quando o alvo está embaixo).

const isPhone = () => matchMedia("(max-width: 700px)").matches;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function createTour(app, { montar, onFim }) {
  let root = null, hole = null, balao = null, passos = [], idx = -1, ativo = false, token = 0, retorno = null;

  function build() {
    root = document.createElement("div");
    root.className = "tt-root";
    root.innerHTML = `<div class="tt-block"></div><div class="tt-hole" hidden></div>
      <div class="tt-balao panel" role="dialog" aria-modal="true" aria-labelledby="tt-titulo" tabindex="-1">
        <div class="tt-prog"><div class="tt-barra"><i></i></div><span class="tt-cont"></span></div>
        <h2 id="tt-titulo" class="tt-titulo"></h2>
        <div class="tt-texto"></div>
        <div class="tt-acoes">
          <button type="button" class="btn tt-pular">Pular</button>
          <span class="tt-esp"></span>
          <button type="button" class="btn tt-ant">Anterior</button>
          <button type="button" class="btn tt-prox">Próximo</button>
        </div>
      </div>`;
    document.body.appendChild(root);
    hole = root.querySelector(".tt-hole");
    balao = root.querySelector(".tt-balao");
    root.querySelector(".tt-pular").onclick = () => fechar();
    root.querySelector(".tt-ant").onclick = () => ir(idx - 1);
    root.querySelector(".tt-prox").onclick = () => (idx >= passos.length - 1 ? fechar() : ir(idx + 1));
  }

  function onKey(e) {
    if (!ativo) return;
    if (e.key === "Escape") { e.preventDefault(); e.stopImmediatePropagation(); fechar(); }
    else if (e.key === "ArrowRight" || e.key === "Enter" && !(e.target instanceof HTMLButtonElement || e.target instanceof HTMLAnchorElement)) {
      e.preventDefault(); e.stopImmediatePropagation(); idx >= passos.length - 1 ? fechar() : ir(idx + 1);
    } else if (e.key === "ArrowLeft") { e.preventDefault(); e.stopImmediatePropagation(); ir(idx - 1); }
    else if (e.key === "Tab") {
      // mantém o foco dentro do balão
      const f = [...balao.querySelectorAll("button, a[href]")];
      if (!f.length) return;
      const k = f.indexOf(document.activeElement);
      e.preventDefault();
      f[(k + (e.shiftKey ? -1 : 1) + f.length) % f.length].focus();
    } else if (!e.ctrlKey && !e.metaKey && e.key.length === 1) {
      // atalhos do mapa (/, ?, letras) ficam desligados durante o tour
      e.stopImmediatePropagation();
    }
  }
  const onResize = () => ativo && posicionar();

  async function abrir(inicio = 0) {
    if (ativo) return;
    if (!root) build();
    retorno = { lens: app.state.lens?.id ?? null, foco: document.activeElement };
    passos = montar(app);
    ativo = true;
    root.hidden = false;
    document.body.classList.add("tt-on");
    addEventListener("keydown", onKey, true);
    addEventListener("resize", onResize);
    app.emit?.("tour", { aberto: true });
    await ir(Math.max(0, Math.min(passos.length - 1, inicio)));
  }

  function fechar() {
    if (!ativo) return;
    const p = passos[idx];
    try { p?.depois?.(app); } catch (err) { console.error("tour: depois()", err); }
    ativo = false;
    token++;
    root.hidden = true;
    document.body.classList.remove("tt-on");
    removeEventListener("keydown", onKey, true);
    removeEventListener("resize", onResize);
    if ((app.state.lens?.id ?? null) !== retorno.lens) app.setLens(retorno.lens);
    const tb = document.getElementById("topbar");
    if (tb) tb.scrollLeft = 0;
    if (app.state.highlight?._tour) app.setHighlight(null);
    try { retorno.foco?.focus?.(); } catch { /* sem foco anterior */ }
    idx = -1;
    app.emit?.("tour", { aberto: false });
    onFim?.();
  }

  let alvoAtual = null;
  async function ir(i) {
    if (i < 0 || i >= passos.length || !ativo) return;
    const meu = ++token;
    const ant = passos[idx];
    if (ant && i !== idx) { try { ant.depois?.(app); } catch (err) { console.error("tour: depois()", err); } }
    idx = i;
    const p = passos[i];
    try { p.antes?.(app); } catch (err) { console.error("tour: antes()", err); }
    // conteúdo
    balao.querySelector(".tt-titulo").textContent = p.titulo;
    let txt = "";
    try { txt = typeof p.texto === "function" ? p.texto(app) : p.texto; } catch (err) { console.error(err); txt = ""; }
    balao.querySelector(".tt-texto").innerHTML = txt;
    balao.querySelector(".tt-cont").textContent = `${i + 1} de ${passos.length}`;
    balao.querySelector(".tt-barra i").style.width = `${((i + 1) / passos.length) * 100}%`;
    balao.querySelector(".tt-ant").disabled = i === 0;
    balao.querySelector(".tt-prox").textContent = i === passos.length - 1 ? "Concluir" : "Próximo";
    balao.querySelector(".tt-pular").hidden = i === passos.length - 1;
    root.dataset.passo = p.id;
    alvoAtual = null;
    hole.hidden = true;
    balao.classList.add("tt-trocando");
    if (p.espera) await sleep(p.espera);
    else await new Promise((r) => requestAnimationFrame(() => r()));
    if (meu !== token) return;
    alvoAtual = p.alvo || null;
    // um alvo dentro da barra do topo (que rola de lado) precisa estar visível
    const el = resolver(alvoAtual)?.el;
    if (el && el.closest?.("#topbar")) { el.scrollIntoView({ block: "nearest", inline: "center" }); await sleep(60); }
    if (meu !== token) return;
    posicionar();
    balao.classList.remove("tt-trocando");
    balao.querySelector(".tt-prox").focus({ preventScroll: true });
  }

  function resolver(a) {
    if (!a) return null;
    let r = a;
    if (typeof r === "function") { try { r = r(app); } catch { r = null; } }
    if (typeof r === "string") r = document.querySelector(r);
    if (!r) return null;
    if (r instanceof Element) {
      if (r.hidden || r.offsetParent === null && getComputedStyle(r).position !== "fixed") return null;
      const b = r.getBoundingClientRect();
      if (b.width < 2 || b.height < 2) return null;
      return { el: r, rect: b, redondo: false };
    }
    return r.rect ? { el: null, rect: r.rect, redondo: !!r.redondo } : null;
  }

  function posicionar() {
    const alvo = resolver(alvoAtual);
    const W = innerWidth, H = innerHeight, m = 10;
    const fone = isPhone();
    balao.classList.toggle("tt-faixa", fone);
    balao.style.left = balao.style.top = balao.style.right = balao.style.bottom = "";
    balao.classList.remove("tt-cima");
    if (!alvo) {
      hole.hidden = true;
      root.classList.add("tt-sem-alvo");
      if (!fone) {
        balao.style.left = `${Math.max(m, (W - balao.offsetWidth) / 2)}px`;
        balao.style.top = `${Math.max(m, (H - balao.offsetHeight) / 2)}px`;
      }
      return;
    }
    root.classList.remove("tt-sem-alvo");
    const pad = alvo.redondo ? 0 : 6;
    const r = { left: Math.max(2, alvo.rect.left - pad), top: Math.max(2, alvo.rect.top - pad) };
    r.right = Math.min(W - 2, alvo.rect.left + alvo.rect.width + pad);
    r.bottom = Math.min(H - 2, alvo.rect.top + alvo.rect.height + pad);
    Object.assign(hole.style, { left: `${r.left}px`, top: `${r.top}px`, width: `${r.right - r.left}px`, height: `${r.bottom - r.top}px` });
    hole.classList.toggle("tt-redondo", alvo.redondo);
    hole.hidden = false;
    if (fone) {
      // faixa embaixo; se o alvo estiver na metade de baixo, a faixa vai para cima
      if ((r.top + r.bottom) / 2 > H * 0.5) balao.classList.add("tt-cima");
      return;
    }
    const bw = balao.offsetWidth, bh = balao.offsetHeight;
    const cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
    const clampX = (x) => Math.max(m, Math.min(W - bw - m, x));
    const clampY = (y) => Math.max(m, Math.min(H - bh - m, y));
    let x, y;
    if (r.bottom + m + bh <= H - m) { x = clampX(cx - bw / 2); y = r.bottom + m + 4; }
    else if (r.top - m - bh >= m) { x = clampX(cx - bw / 2); y = r.top - m - bh - 4; }
    else if (r.right + m + bw <= W - m) { x = r.right + m + 4; y = clampY(cy - bh / 2); }
    else if (r.left - m - bw >= m) { x = r.left - m - bw - 4; y = clampY(cy - bh / 2); }
    else { x = clampX(cx - bw / 2); y = clampY(H - bh - m); }
    balao.style.left = `${x}px`;
    balao.style.top = `${y}px`;
  }

  return {
    abrir,
    fechar,
    ir: (i) => ir(i),
    get ativo() { return ativo; },
    get passo() { return idx; },
    get passos() { return passos.map((p) => ({ id: p.id, titulo: p.titulo })); },
  };
}
