// Cartão de boas-vindas da primeira visita. Não bloqueia o mapa (dá para arrastar e clicar por trás dele), não aparece
// quando o link já leva a algum lugar (#…) nem depois de dispensado (localStorage; sem ele, vale só nesta visita).
// Começar a usar o site (abrir um painel, um lugar, uma lente, o tour ou uma história) também dispensa.
import { esc, compact, int, money } from "../format.js";
import { ico } from "../ui/icones.js";

const CHAVE = "brasilciv.abertura.v1";
const vista = () => { try { return localStorage.getItem(CHAVE) != null; } catch { return false; } };
const marca = () => { try { localStorage.setItem(CHAVE, "vista"); } catch { /* modo privado */ } };

export function initAbertura(app, { nation, nMunicipios, nLentes, buscar }) {
  let el = null;
  const n = nation?.nation || {};
  const ano = (s) => String(s || "").match(/\b20\d{2}\b/)?.[0] || "";

  function fechar() {
    if (!el) return;
    marca();
    const tinhaFoco = el.contains(document.activeElement);
    el.remove();
    el = null;
    document.body.classList.remove("com-abertura");
    if (tinhaFoco) document.getElementById("menu-explorar")?.focus({ preventScroll: true });
  }
  function abrir() {
    if (el) return;
    const nums = [
      nMunicipios ? [int(nMunicipios), "municípios no mapa"] : null,
      n.population ? [compact(n.population), `habitantes em ${ano(nation.population_vintage)}`] : null,
      n.gdp ? [money(n.gdp), `de PIB em ${n.gdp_year}`] : null,
      nLentes ? [int(nLentes), "lentes para o mapa"] : null,
    ].filter(Boolean);
    el = document.createElement("section");
    el.id = "abertura";
    el.className = "panel abertura";
    el.setAttribute("aria-labelledby", "ab-titulo");
    el.innerHTML = `
      <button type="button" class="icon-btn ab-x" aria-label="Fechar as boas-vindas">${ico("fechar", 18)}</button>
      <h1 id="ab-titulo">O Brasil em dados, num mapa interativo</h1>
      <p>Escolha um lugar ou um assunto e compare. Todo número mostra a fonte e o ano.</p>
      <dl>${nums.map(([v, t]) => `<div><dt>${esc(t)}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>
      <div class="ab-acoes">
        <button type="button" class="btn btn-forte" data-ab="tour">${ico("tour", 18)}Tour rápido</button>
        <button type="button" class="btn" data-ab="historias">${ico("historias", 18)}Ver histórias</button>
        <button type="button" class="btn" data-ab="municipio">${ico("municipio", 18)}Escolher meu município</button>
        <button type="button" class="btn" data-ab="mapa">${ico("mapa", 18)}Explorar o mapa</button>
      </div>`;
    document.body.appendChild(el);
    document.body.classList.add("com-abertura");
    el.addEventListener("click", async (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      const k = b.dataset.ab;
      fechar();
      if (k === "municipio") return buscar();
      if (k === "tour" || k === "historias") {
        // O módulo do tutorial pode ainda estar chegando.
        if (!app.tutorial) await new Promise((r) => { const off = app.on("extensions", () => { off(); r(); }); });
        k === "tour" ? app.tutorial?.tour.abrir(0) : app.tutorial?.historias.abrirMenu();
      }
    });
  }

  for (const ev of ["select", "municipio", "mode", "tour"]) app.on(ev, (x) => { if (x && el) fechar(); });
  app.on("lens", (l) => { if (l && el) fechar(); });
  app.nav?.aoMudar((_b, on) => { if (on && el) fechar(); });

  const temHash = location.hash.replace(/^#/, "").length > 0;
  if (!temHash && !vista()) abrir();
  return { abrir, fechar, get aberta() { return !!el; }, esquecer() { try { localStorage.removeItem(CHAVE); } catch { /* nada */ } } };
}
