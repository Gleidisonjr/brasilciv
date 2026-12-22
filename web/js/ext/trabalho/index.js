// Painel "Trabalho": mercado de trabalho formal (RAIS 2025) e informalidade (PNAD Contínua) do Brasil e de cada UF.
// Análise só descritiva: médias, medianas e razões de médias, por sexo, cor/raça, subsetor IBGE e escolaridade.
// Dados: data/trabalho.json (pipeline_br/trabalho_br.py). Metodologia: docs/metodologia/trabalho.md.
// Selecionar um estado no mapa troca o recorte do painel para ele.
import { esc } from "../../format.js";

const CSS_HREF = new URL("../../../css/trabalho.css", import.meta.url).href;
const DOC_URL = "https://github.com/Gleidisonjr/brasilciv/blob/main/docs/metodologia/trabalho.md";

function injectCss() {
  if (document.getElementById("trabalho-css")) return;
  const l = document.createElement("link");
  l.id = "trabalho-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

const brl = (v) => (v == null ? "–" : "R$ " + v.toLocaleString("pt-BR", { maximumFractionDigits: 0 }));
const int = (v) => (v == null ? "–" : v.toLocaleString("pt-BR"));
const pct = (v, d = 1) => (v == null ? "–" : (v * 100).toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }) + "%");
const rz = (v) => (v == null ? "–" : v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
const num1 = (v) => (v == null ? "–" : v.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "%");

// cor da razão: abaixo de 1 = grupo comparado ganha menos (mais escuro conforme a distância de 1)
function rzCell(v) {
  if (v == null) return `<td class="num">–</td>`;
  const d = Math.min(1, Math.abs(1 - v) / 0.4);
  const bg = v < 1 ? `rgba(220,120,90,${0.12 + 0.5 * d})` : `rgba(110,170,220,${0.12 + 0.5 * d})`;
  return `<td class="num" style="background:${bg}">${rz(v)}</td>`;
}

function spark(serie) {
  const v = serie.filter((x) => x != null);
  if (v.length < 2) return "";
  const lo = Math.min(...v) - 0.5, hi = Math.max(...v) + 0.5, W = 150, H = 32;
  const pts = serie.map((x, i) => (x == null ? null : `${(i / (serie.length - 1)) * W},${H - ((x - lo) / (hi - lo)) * H}`)).filter(Boolean);
  return `<svg class="tb-spark" viewBox="-2 -2 ${W + 4} ${H + 4}" width="${W}" height="${H}" aria-hidden="true">
    <polyline points="${pts.join(" ")}" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>`;
}

export function install(app) {
  injectCss();
  let open = false, dock = null, data = null, geo = "BR", tab = "resumo";

  app.ui.addTopButton({
    id: "btn-trabalho", icon: "💼", label: "Trabalho",
    title: "Mercado de trabalho: salários por sexo e cor/raça, setores, escolaridade e informalidade (RAIS 2025, PNAD)",
    onClick: () => (open ? close() : start()),
  });

  app.on("select", (ev) => {
    if (!open) return;
    const uf = ev?.kind === "state" ? ev.info?.abbr || ev.state?.abbr : null;
    if (uf && data?.rais?.uf?.[uf]) { geo = uf; render(); }
  });

  app.on("lens", () => { if (open && data && dock) render(); }); // a lente do pacote chega depois do clique

  async function start() {
    open = true;
    dock = app.ui.dock("left", { width: 560, label: "Mercado de trabalho" });
    dock.classList.add("tb-dock");
    dock.innerHTML = `<p class="tb-lead">Carregando…</p>`;
    data = await app.loadData("trabalho");
    if (!open) return;
    if (!data) { dock.innerHTML = `<p class="tb-lead">data/trabalho.json não carregou.</p>`; return; }
    render();
  }

  function close() {
    open = false;
    dock?.classList.remove("tb-dock");
    app.ui.undock("left");
    dock = null;
  }

  function recorte() {
    const r = data.rais || {};
    return geo === "BR" ? r.brasil : r.uf?.[geo];
  }

  function resumo() {
    const r = recorte();
    if (!r) return `<p class="tb-lead">Sem dados da RAIS para este recorte.</p>`;
    const linha = (rot, a, b, raz) => `<tr><th>${rot}</th><td class="num">${brl(a)}</td><td class="num">${brl(b)}</td>${rzCell(raz)}</tr>`;
    const razMed = (a, b) => (a && b ? a / b : null);
    return `
      <div class="tb-kpis">
        <div><b>${int(r.vinculos)}</b><span>vínculos ativos em 31/12</span></div>
        <div><b>${brl(r.media)}</b><span>remuneração média</span></div>
        <div><b>${brl(r.mediana)}</b><span>remuneração mediana</span></div>
        <div><b>${pct(r.part_fem)}</b><span>mulheres nos vínculos</span></div>
      </div>
      <table class="tb-table">
        <thead><tr><th></th><th>Média</th><th>Mediana</th><th>Razão das médias</th></tr></thead>
        <tbody>
          <tr><th>Homens</th><td class="num">${brl(r.media_h)}</td><td class="num">${brl(r.mediana_h)}</td><td class="num">1,00</td></tr>
          ${linha("Mulheres", r.media_m, r.mediana_m, r.razao_mh)}
          <tr class="sep"><th>Brancos</th><td class="num">${brl(r.media_b)}</td><td class="num">${brl(r.mediana_b)}</td><td class="num">1,00</td></tr>
          ${linha("Negros (pretos + pardos)", r.media_n, r.mediana_n, r.razao_nb)}
        </tbody>
      </table>
      <p class="tb-fine">Razão das medianas: mulheres/homens ${rz(razMed(r.mediana_m, r.mediana_h))}, negros/brancos
        ${rz(razMed(r.mediana_n, r.mediana_b))}. Diferença <b>bruta</b>: compara médias de grupos que diferem em setor,
        escolaridade, jornada e ocupação; as abas Setor e Escolaridade mostram a mesma razão dentro de cada grupo.</p>`;
  }

  function tabela(kind) {
    const linhas = data.rais?.[kind] || [];
    const get = (l) => (geo === "BR" ? l.brasil : l.uf?.[geo]);
    const rows = linhas.map((l) => ({ l, r: get(l) })).filter((x) => x.r && x.r.vinculos > 0);
    if (kind === "setor") rows.sort((a, b) => b.r.vinculos - a.r.vinculos);
    return `
      <div class="tb-tablewrap"><table class="tb-table tb-wide">
        <thead><tr><th>${kind === "setor" ? "Subsetor IBGE" : "Escolaridade"}</th><th>Vínculos</th><th>% mulh.</th>
          <th>Média homens</th><th>Média mulheres</th><th>M/H</th><th>N/B</th></tr></thead>
        <tbody>${rows.map(({ l, r }) => `<tr><th>${esc(l.nome)}</th><td class="num">${int(r.vinculos)}</td>
          <td class="num">${pct(r.part_fem, 0)}</td><td class="num">${brl(r.media_h)}</td><td class="num">${brl(r.media_m)}</td>
          ${rzCell(r.razao_mh)}${rzCell(r.razao_nb)}</tr>`).join("")}</tbody>
      </table></div>
      <p class="tb-fine">M/H = média das mulheres ÷ média dos homens; N/B = média de negros ÷ média de brancos, no mesmo
        ${kind === "setor" ? "subsetor" : "nível de escolaridade"}. Células com menos de ${data.min_n} vínculos em algum
        grupo ficam vazias (–). Ainda é comparação de médias: dentro de um setor seguem misturadas ocupações e jornadas.</p>`;
  }

  function informal() {
    const p = data.pnad;
    if (!p) return `<p class="tb-lead">Sem dados da PNAD.</p>`;
    const r = geo === "BR" ? p.brasil : p.uf?.[geo];
    if (!r) return `<p class="tb-lead">Sem dados da PNAD para este recorte.</p>`;
    const cats = (o) => Object.entries(o || {}).map(([k, v]) => `<tr><th>${esc(k)}</th><td class="num">${num1(v)}</td></tr>`).join("");
    return `
      <div class="tb-kpis">
        <div><b>${num1(r.ultimo)}</b><span>taxa de informalidade, ${esc(p.ultimo)}</span></div>
        <div><b>${num1(r.media_2026)}</b><span>média dos trimestres de 2026</span></div>
        <div class="tb-sparkbox">${spark(r.serie)}<span>${esc(p.trimestres[0])} → ${esc(p.ultimo)}</span></div>
      </div>
      <table class="tb-table"><thead><tr><th>${esc(p.ultimo)}</th><th>Informalidade</th></tr></thead>
        <tbody>${cats(r.por_sexo)}<tr class="sep"></tr>${cats(r.por_raca)}</tbody></table>
      ${censo()}
      <p class="tb-fine">Dado oficial do IBGE (PNAD Contínua, tabelas SIDRA 8529, 4093 e 6402): parcela dos ocupados sem
        carteira assinada, sem CNPJ ou trabalhando como auxiliar familiar. É pesquisa amostral: há margem de erro e não
        existe valor por município. A RAIS, ao contrário, só cobre o emprego formal.</p>`;
  }

  function censo() {
    const c = data.censo;
    const r = c && (geo === "BR" ? c.brasil : c.uf?.[geo]);
    if (!r) return "";
    return `<p class="tb-fine"><b>Censo 2022</b> (tabela SIDRA 10264): ${pct(r.pct)} dos ${int(r.ocupados)} ocupados não
      contribuíam para a previdência oficial no trabalho principal. Medida parecida, mas não igual, à informalidade da
      PNAD; tem valor por município (lente "Ocupados sem previdência").</p>`;
  }

  function conferencia() {
    const c = data.conferencia;
    if (!c) return "";
    const nome = { vinculos: "Vínculos ativos", media: "Média", media_h: "Média homens", media_m: "Média mulheres",
      vinc_h: "Vínculos homens", vinc_m: "Vínculos mulheres", mediana: "Mediana", mediana_h: "Mediana homens", mediana_m: "Mediana mulheres" };
    const f = (k, v) => (k.startsWith("vin") ? int(v) : brl(v));
    return `<table class="tb-table"><thead><tr><th>Indicador</th><th>Oficial (MTE)</th><th>Calculado</th><th>Desvio</th></tr></thead>
      <tbody>${c.itens.map((i) => `<tr><th>${nome[i.indicador] || esc(i.indicador)}</th><td class="num">${f(i.indicador, i.oficial)}</td>
        <td class="num">${f(i.indicador, i.calculado)}</td><td class="num">${i.desvio == null ? "–" : (i.desvio * 100).toFixed(2).replace(".", ",") + "%"}</td></tr>`).join("")}</tbody></table>
      <p class="tb-fine">Conferência dos microdados agregados pelo projeto com o <a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.fonte)}</a>
        (Brasil). Diferenças pequenas vêm de vínculos sem município e de arredondamentos.</p>`;
  }

  const TABS = [
    ["resumo", "Resumo", resumo], ["setor", "Setor", () => tabela("setor")], ["escolaridade", "Escolaridade", () => tabela("escolaridade")],
    ["informal", "Informalidade", informal], ["conferencia", "Conferência", conferencia],
  ];
  const LENSES = [["rais_rem_media_2025", "média"], ["rais_rem_mediana_2025", "mediana"], ["rais_razao_mulheres_homens", "mulheres ÷ homens"],
    ["rais_razao_negros_brancos", "negros ÷ brancos"], ["rais_part_feminina", "% mulheres"], ["rais_pct_superior", "% superior"],
    ["pnad_informalidade_uf", "informalidade (UF)"], ["censo_nao_contrib_prev", "sem previdência (Censo)"]];

  function render() {
    if (!dock) return;
    const ufs = Object.keys(data.rais?.uf || data.pnad?.uf || {}).sort();
    const cur = TABS.find((t) => t[0] === tab) || TABS[0];
    dock.innerHTML = `
      <div class="tb-head">
        <h2 class="tb-title"><span aria-hidden="true">💼</span> Mercado de trabalho</h2>
        <button type="button" class="btn btn-icon tb-close" aria-label="Fechar" title="Fechar">✕</button>
      </div>
      <p class="tb-lead">Emprego formal (${esc(data.rais?.edicao || "RAIS")}, microdados do MTE agregados pelo projeto) e
        informalidade (PNAD Contínua, IBGE). Só estatística descritiva. <a href="${DOC_URL}" target="_blank" rel="noopener">Metodologia</a>.</p>
      <div class="tb-row">
        <label for="tb-geo">Recorte</label>
        <select id="tb-geo" class="tb-geo"><option value="BR">Brasil</option>${ufs.map((u) => `<option value="${u}"${u === geo ? " selected" : ""}>${u}</option>`).join("")}</select>
      </div>
      <div class="tb-tabs" role="tablist">${TABS.map(([id, nm]) => `<button type="button" role="tab" class="tb-tab${id === cur[0] ? " on" : ""}" data-tab="${id}" aria-selected="${id === cur[0]}">${nm}</button>`).join("")}</div>
      <div class="tb-body">${cur[2]()}</div>
      <div class="tb-lenses"><span>Ver no mapa:</span>${LENSES.filter(([id]) => app.lensById?.get(id)).map(([id, nm]) =>
        `<button type="button" class="tb-chip${app.state.lens?.id === id ? " on" : ""}" data-lens="${id}">${esc(nm)}</button>`).join("")}</div>`;
    dock.querySelector(".tb-close").onclick = close;
    dock.querySelector(".tb-geo").value = geo;
    dock.querySelector(".tb-geo").onchange = (e) => { geo = e.target.value; render(); };
    dock.querySelectorAll(".tb-tab").forEach((b) => (b.onclick = () => { tab = b.dataset.tab; render(); }));
    dock.querySelectorAll(".tb-chip").forEach((b) => (b.onclick = () => { app.setLens(b.dataset.lens); render(); }));
  }
}
