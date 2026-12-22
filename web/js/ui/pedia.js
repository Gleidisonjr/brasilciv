// The Almanac: what every number means and exactly where it comes from.
import { resolveTables } from "../terrain.js";
import { esc } from "../format.js";
import { parseHex, luminance } from "../color.js";
import { icon, glyph } from "./icon.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
// Glyph colour that reads on a resource medallion (dark on light faces such as nuclear yellow or silver).
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};
const CATEGORY = { energy: "Energia", mineral: "Minerais", agri: "Agropecuária" };

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  let restoreFocus = null;

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;

  const pages = {
    "Sobre o mapa": () => `
      ${h2("pedia", "📖", "Sobre o mapa")}
      <p>O brasilciv mostra o Brasil em dados num mapa interativo. Cada hexágono, cidade e número vem de dados públicos,
      listados em <i>Fontes</i>. O visual parte do <a href="https://karpathy.ai/usaciv/" target="_blank" rel="noopener">usaciv</a>,
      de Andrej Karpathy (código MIT).</p>
      <h4>Como é feito</h4>
      <p>O país é projetado (Albers equivalente do IBGE) e cortado em ${data.world.grid.cols}×${data.world.grid.rows}
      hexágonos de ${data.world.grid.radius * 2} km de ponta a ponta. Cada hex pertence ao estado e ao município da maioria
      dos seus pontos de amostra. O terreno vem da altitude e da cobertura da terra dentro de cada hex.</p>
      <p><b>Cidades</b> são as regiões metropolitanas, RIDEs e aglomerações urbanas do IBGE com 150 mil habitantes ou mais,
      mais os municípios de 80 mil ou mais que ficam fora delas e as capitais. O estandarte fica na sede do município
      principal (a capital, quando a região tem uma); os números cobrem a região inteira.</p>
      <h4>Controles</h4>
      <p>Arraste ou use as setas / WASD para mover · role, +/– ou clique duplo para zoom · clique numa cidade ou estado para abrir ·
      / ou Ctrl K para buscar · L troca de lente · R mostra ou esconde recursos · ? mostra os atalhos · Esc fecha.</p>
      <p>A barra de endereço sempre guarda um link para o que você está vendo (lente, seleção e visão); use <i>Compartilhar</i>
      para copiar o link ou baixar uma imagem.</p>`,
    Indicadores: () => `
      ${h2("y-production", "⚙️", "Indicadores nacionais")}
      <p>A faixa do topo mostra a população, o PIB, o desemprego e os <b>empregos formais</b> em quatro grupos de setores.
      O PIB é do IBGE (PIB dos Municípios ${esc(data.nation.nation?.gdp_year ?? "")}). Os empregos são da RAIS
      ${esc(data.nation.nation?.jobs_year ?? "")}: vínculos ativos em 31 de dezembro, contados onde fica o empregador.</p>
      <table>${data.nation.yields.map((y) => `<tr><td class="ic" style="color:${esc(y.color)}">${glyph(y, 26)}</td><td><b style="color:${esc(y.color)}">${esc(y.label)}</b> ${y.key === "gold" ? "" : `<span class="muted">empregos formais</span>`}<br>${esc(y.description)}</td></tr>`).join("")}</table>
      <p class="muted">A RAIS só vê o emprego com carteira e os servidores. No Brasil, cerca de 4 em cada 10 ocupados são
      informais, e no campo a parcela é bem maior: o número da agropecuária não conta toda a gente que vive dela.</p>
      <h4>Desenvolvimento</h4>
      <p>PIB por habitante = PIB de 2023 ÷ população estimada de 2026 (a estimativa mais recente do IBGE; por isso o valor
      fica um pouco abaixo do que o IBGE publica com a população de 2023). Não é renda: cidades com refinarias, mineração ou
      grandes usinas aparecem muito acima da renda dos moradores. Desocupação, rendimento do trabalho e ensino superior são do
      Censo 2022. O IDHM ainda é o do Censo 2010 (Atlas do Desenvolvimento Humano). A divisão do valor adicionado por setor
      é de 2021, o último ano com setores nas fontes acessíveis daqui.</p>`,
    Estados: () => `
      ${h2("terrain", "🗺️", "Estados")}
      <p>Clique em qualquer hex de terra sem cidade para abrir o seu estado. Os números do estado são a soma de todos os
      seus municípios (${esc(data.nation.vintage)}), não só das cidades do mapa.</p>
      <p><b>Posições</b> ("3º de 27") comparam as 26 unidades da federação e o Distrito Federal; 1 é o maior.</p>
      <p>Regiões que cruzam divisas (a RIDE do Distrito Federal, Petrolina–Juazeiro, Teresina–Timon…) aparecem em
      todos os estados que tocam, com os números da região inteira.</p>`,
    Terreno: () => {
      const t = data.w?.tables || resolveTables(data.world.tables);
      const hasCover = Array.isArray(data.world.cover);
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
        COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      const notes = data.world.tables?.notes || {};
      return `
      ${h2("terrain", "🗺️", "Terreno")}
      <p>Cada hex faz a média das amostras de altitude do ETOPO1 dentro dele. O relevo vem da altitude média e da
      rugosidade (desvio-padrão) dessas amostras; o sombreamento vem da diferença de altitude com os vizinhos, com luz
      vinda do noroeste. ${esc(notes.relief || "")}</p>
      <h4>${icon("l-forest", "🌲", { size: 16 })} Cobertura da terra</h4>
      ${hasCover
        ? `<p>A cor de fundo do hex é o grupo de cobertura dominante entre os pontos de terra dentro dele. Os símbolos
           mostram a mistura: árvores crescem com a parcela de floresta, e campos, juncos, arbustos e tufos marcam lavoura,
           área úmida, caatinga e savana. ${esc(notes.cover || "")}</p>
           <table>${t.cover.filter((x) => x.id > 0 && x.key !== "ice").map(row).join("")}</table>`
        : `<p class="muted">Este build não tem cobertura da terra.</p>`}
      <h4>Relevo</h4>
      <table>${t.relief.map(row).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} Água</h4>
      <table>${t.water.filter((x) => x.id > 0).map(row).join("")}</table>
      <h4>Além das fronteiras</h4>
      <p class="muted">Os países vizinhos aparecem sob uma névoa leve: estão ali para dar contexto e não são mapeados em detalhe.</p>`;
    },
    Lentes: () => `
      ${h2("layers", "▤", "Lentes")}
      <p>As lentes recolorem o mapa por uma medida, a partir dos dados municipais (${esc(data.lenses.vintage)}). Cada hex é
      amostrado num reticulado de pontos a cada 4 km: um município que cobre uma parte desses pontos entra com essa parte
      da sua população e do seu PIB. Municípios pequenos demais para qualquer ponto entram pelo hex da sede. Médias como o
      PIB per capita e o IDHM são ponderadas pela população.</p>
      <p>A legenda mostra quantos hexes caem em cada valor. Passe o mouse ou arraste nela para ver só aquela faixa no mapa.</p>
      ${(data.lenses.groups || [{ id: null, name: "" }]).map((g) => {
        const ls = data.lenses.lenses.filter((l) => !g.id || (Array.isArray(l.groups) && l.groups.length ? l.groups[0] : l.group) === g.id);
        if (!ls.length) return "";
        return `${g.name ? `<h3 class="grp">${icon(`g-${g.id}`, "", { size: 16 })} ${esc(g.name)}</h3>` : ""}${ls.map((l) => `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(l.name)}</h4><p>${esc(l.description)}<br>
          <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
          <span class="muted">Escala: ${l.scale === "log" ? "logarítmica" : "linear"}${l.format === "category" ? "" : `, ${l.domain[0].toLocaleString("pt-BR")}–${l.domain[1].toLocaleString("pt-BR")} ${esc(l.unit)}`}${
            l.higher_is === "good" ? " · maior é melhor" : l.higher_is === "bad" ? " · maior é pior" : ""}${l.source ? " · " + esc(srcName(l.source)) : ""}</span></p></div></div>`).join("")}`;
      }).join("")}`,
    "Análises": () => {
      const a = data.lenses?.analysis;
      if (!a) return `${h2("layers", "📊", "Análises")}<p class="muted">Este build não tem as análises.</p>`;
      const n = (x, d = 3) => (x == null ? "–" : Number(x).toFixed(d).replace(".", ","));
      const p100 = (x, d = 0) => (x == null ? "–" : (x * 100).toFixed(d).replace(".", ",") + "%");
      const lc = a.lisa_counts || {};
      const ls = (data.lenses.lenses || []).filter((l) => l.group === "analysis");
      return `
      ${h2("layers", "📊", "Análises")}
      <p>Análises com o PIB dos Municípios do IBGE de ${a.years[0]} a ${a.years[1]} (o último ano divulgado), em reais de
      ${a.price_year} corrigidos pelo IPCA. O código e os notebooks estão na pasta <code>analysis/</code> do repositório.</p>
      <h4>1. Linha do tempo</h4>
      <p>A <b>Linha do tempo</b>, no menu Explorar, mostra cada ano: o PIB per capita real do Brasil cresceu ${p100(a.pibpc_real_growth)}
      entre ${a.years[0]} e ${a.years[1]} pelo IPCA (o PIB total, ${p100(a.pib_real_growth)}). O IPCA mede o poder de compra do PIB, não o volume
      produzido. Para 2022 e 2023 o IBGE divulgou só o PIB e o PIB per capita, sem os setores.</p>
      ${a.k == null ? `<p class="muted">As análises além do descritivo (agrupamento, autocorrelação espacial e convergência) estão arquivadas por enquanto.</p>` : `
      <h4>2. Tipos de município</h4>
      <p>Um k-means com 10 variáveis padronizadas separa os municípios em ${a.k} tipos (silhueta ${n(a.silhouette, 2)}, a maior entre 4 e 8 grupos).
      Veja a lente <i>Tipos de município</i>.</p>
      <h4>3. Polos e bolsões (autocorrelação espacial)</h4>
      <p>O índice de Moran do PIB per capita é ${n(a.moran_pibpc)} e o do IDHM ${n(a.moran_idhm)} (p = ${n(a.moran_pibpc_p)}): riqueza e
      desenvolvimento se agrupam no território. O LISA encontra ${lc["Polo rico (alto-alto)"] ?? "–"} municípios em polos ricos e
      ${lc["Bolsão de pobreza (baixo-baixo)"] ?? "–"} em bolsões de pobreza.</p>
      <h4>4. Convergência de renda</h4>
      <p>Municípios mais pobres em ${a.years[0]} cresceram mais rápido: β = ${n(a.beta, 4)} por ano (erro-padrão ${n(a.beta_se, 4)};
      ${n(a.beta_uf, 4)} comparando dentro de cada UF). No ritmo atual, metade da distância até a média levaria ${n(a.half_life, 0)} anos.
      A dispersão (σ do log do PIB per capita) caiu de ${n(a.sigma_first)} para ${n(a.sigma_last)}: convergência lenta.</p>`}
      <h4>Lentes desta seção</h4>
      ${ls.map((l) => `<div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div><h4>${esc(l.name)}</h4><p>${esc(l.description)}</p></div></div>`).join("")}`;
    },
    "Dados recentes": () => {
      const ls = (data.lenses.lenses || []).filter((l) => l.group === "recent");
      return `
      ${h2("layers", "▤", "Dados recentes (2023–2026)")}
      <p>Lentes com as edições mais novas que encontramos de cada base pública, todas por município e espalhadas pelos
      hexes como as outras lentes (a lente é a razão das somas, então é uma média ponderada correta). Também viram colunas
      da tabela de municípios na tela da cidade.</p>
      <table>
        <tr><td><b>IDEB 2023</b></td><td>INEP, anos iniciais da rede municipal, ponderado pelas matrículas do 5º ano. O IDEB 2025 ainda não tinha saído por município.</td></tr>
        <tr><td><b>Coleta de lixo e coleta seletiva</b></td><td>SINISA 2025, ano de referência 2024 (Ministério das Cidades). Só municípios que responderam.</td></tr>
        <tr><td><b>Veículos e idade da frota</b></td><td>SENATRAN, outubro de 2026: 136 milhões de veículos registrados.</td></tr>
        <tr><td><b>Empregos formais 2025</b></td><td>RAIS 2025, vínculos ativos em 31/12/2025, contados onde fica o estabelecimento.</td></tr>
        <tr><td><b>Idosos 65+</b></td><td>População por idade de 2025 (IBGE).</td></tr>
        <tr><td><b>Fecundidade</b></td><td>Nascidos vivos de 2024 (SINASC/DATASUS) ÷ mulheres de 15 a 49 anos (IBGE).</td></tr>
        <tr><td><b>Eleitores</b></td><td>TSE, junho de 2026: só a contagem por município, na tabela da cidade. Nada sobre votos.</td></tr>
      </table>
      ${ls.map((l) => `<div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div><h4>${esc(l.name)}</h4><p>${esc(l.description)}${
        l.note ? `<br><span class="muted">${esc(l.note)}</span>` : ""}</p></div></div>`).join("")}`;
    },
    Recursos: () => {
      const r = data.resources;
      if (!r?.types?.length) return `${h2("resources", "⛏️", "Recursos")}<p class="muted">Este build não tem a camada de recursos.</p>`;
      const count = new Map();
      for (const it of r.items || []) count.set(it.type, (count.get(it.type) || 0) + 1);
      const cats = [...new Set(r.types.map((t) => t.category || "other"))];
      return `
      ${h2("resources", "⛏️", "Recursos")}
      <p>Os recursos marcam as maiores usinas de energia, plataformas de petróleo, refinarias, usinas de etanol e as
      regiões com mais área plantada de soja, milho, cana, café e algodão. Só aparecem os locais relevantes:
      o limite de cada tipo está na descrição. Com o mapa afastado, cada hex mostra o seu recurso mais importante;
      aproxime para ver mais. Aperte <b>R</b> para mostrar ou esconder.</p>
      <p class="muted">Minas (ANM) e a produção dos campos de petróleo e gás em terra ainda não estão no mapa: faltam fontes abertas acessíveis daqui.</p>
      ${cats.map((c) => `<h4>${esc(CATEGORY[c] || c)}</h4><table class="res-table">
        <tr><th></th><th>Tipo</th><th>O que conta</th><th>Locais</th></tr>
        ${r.types.filter((t) => (t.category || "other") === c).map((t) => `<tr>
          <td class="ic"><span class="res-ic" style="background:${esc(t.color || "#24384f")};color:${inkOn(t.color)}">${glyph(t, 20)}</span></td>
          <td class="nm"><b>${esc(t.name)}</b>${t.unit ? `<br><span class="muted">valor em ${esc(t.unit)}</span>` : ""}</td>
          <td>${esc(t.description || "")}<br><span class="muted">Fonte: ${esc(srcName(t.source))}</span></td>
          <td class="num">${count.get(t.id) || 0}</td></tr>`).join("")}</table>`).join("")}`;
    },
    Fontes: () => `
      ${h2("pedia", "📖", "Fontes")}
      ${data.sources.map((s) => `
        <h4>${esc(s.title)}</h4>
        <p>${esc(s.description)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">página</a></span></p>
        <table>${(s.files || []).map((f) => `<tr><td><code>${esc(f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${((f.bytes || 0) / 1e6).toFixed(1).replace(".", ",")} MB</td></tr>`).join("")}</table>`).join("")}
      <h4>Código</h4><p>Baseado no usaciv de Andrej Karpathy (licença MIT). Ícones, arte do terreno e interface são dele;
      os dados, o pipeline do Brasil e a tradução são deste fork.</p>`,
  };

  const show = (name) => {
    const ALIAS = { Yields: "Indicadores", Rendimentos: "Indicadores", Sources: "Fontes", Terrain: "Terreno", Lenses: "Lentes", Resources: "Recursos", States: "Estados" };
    name = ALIAS[name] || name;
    if (!pages[name]) name = "Sobre o mapa";
    body.innerHTML = pages[name]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  nav.innerHTML = `<div class="hd">Almanaque</div>` + Object.keys(pages).map((p) => `<button data-page="${esc(p)}">${esc(p)}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Keep Tab inside the dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "Sobre o mapa") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
