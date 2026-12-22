// Linha do tempo: o PIB dos Municípios ano a ano (2002–2023, em reais de 2025 pelo IPCA).
// Um botão no topo abre um painel com um controle deslizante de anos. O mapa recebe uma lente montada na hora
// (PIB per capita do ano ou crescimento desde o primeiro ano) e os estandartes das cidades passam a mostrar a
// população, o PIB e os setores daquele ano. Fechar o painel devolve os números originais (2021, nominais).
// Dados: data/timeseries.json (pipeline_br/analysis_br.py). Sem lista fixa de séries: toda matriz [ano][hex] alinhada
// a "cells" vira uma medida do mapa (nível e crescimento), e toda série anual de nation/states/cities aparece no
// gráfico (do Brasil, ou do estado / da cidade selecionada). Rótulos opcionais em timeseries.json "labels".
import { criarPainel, carregarDados, injetarCss, esc, compacto as compact, pct, reais, sinal, cartao, nota, controles, escolha, ligar, noTempo, CORES } from "../kit/index.js";

const RAMP_PC = ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"];
const RAMP_GR = ["#5e1742", "#a83f5f", "#d9836b", "#f2d0a0", "#9fd38a", "#2f9e5b"];
const PREFIX = "tl:";

export function install(app) {
  injetarCss(new URL("../../../css/timeline.css", import.meta.url).href);
  const M = app.municipio;
  let ts = null, yi = null, metric = "pibpc", timer = null, saved = null, uf = null, doMuni = null, pedido = null;

  const p = criarPainel(app, {
    id: "timeline", botao: "btn-timeline", icone: "g-life", rotulo: "Linha do tempo", grupo: "explorar", municipal: true, largura: 460,
    dica: "Linha do tempo: o PIB de cada município de 2002 a 2023, em reais de 2025", titulo: "Linha do tempo do PIB", chave: "tempo",
    lerLink: () => (ts && yi != null ? String(ts.years[yi]) : "1"),
    abrirLink(v) { if (/^\d{4}$/.test(v)) { if (ts) yi = Math.max(0, ts.years.indexOf(+v)); else pedido = +v; } return null; },
    carregar: async () => { ts = await carregarDados(app, "timeseries"); if (pedido) yi = Math.max(0, ts.years.indexOf(pedido)); },
    desenhar,
    aoMunicipio: (m) => { uf = null; serieDoMunicipio(m); },
    aoUf: (u) => { if (!ts?.states?.[u]) return false; uf = u; if (M.get()) M.set(null); else p.redesenhar(); return true; },
    aoFechar() {
      if (timer) clearInterval(timer);
      timer = null;
      restore();
      if (app.state.lens?.id?.startsWith(PREFIX)) app.setLens(null);
      app.invalidate();
    },
    fontes: () => `<p>IBGE, PIB dos Municípios, 2002–2023; corrigido pelo IPCA (SIDRA 1737) para reais de ${ts.price_year}. Setores até ${ts.last_sectors}.</p>`,
  });
  /** Série própria do município (data/relatorio/<UF>.json), em milhões de reais do ano-base, como as da timeseries. */
  async function serieDoMunicipio(m) {
    doMuni = null;
    if (!m || !p.aberto) return;
    try {
      const d = await fetch(`data/relatorio/${m.uf}.json`).then((r) => (r.ok ? r.json() : null)), x = d?.municipios?.[m.geoid];
      if (!x || M.get() !== m.geoid || !p.aberto) return;
      doMuni = { geoid: m.geoid, name: m.nome, row: { pop: x.pop, pib: x.pib.map((v, i) => (v == null ? null : (v * d.deflator[d.years[i]]) / 1000)) } };
      p.redesenhar();
    } catch (e) { console.warn("linha do tempo: série do município", e); }
  }

  // Números originais das cidades, estados e do país (para restaurar ao fechar).
  function snapshot() {
    const keep = (o) => ({ o, population: o.population, gdp: o.gdp, yields: { ...o.yields } });
    return [...(app.data.cities || []).map(keep), ...(app.data.states || []).map(keep)];
  }
  function restore() {
    if (!saved) return;
    for (const s of saved || []) {
      s.o.population = s.population;
      s.o.gdp = s.gdp;
      s.o.yields = s.yields;
    }
    saved = null;
  }
  function setNumbers(o, row, k) {
    if (!o || !row) return;
    const m = (a) => (a?.[k] == null ? null : a[k] * 1e6);
    o.population = row.pop[k];
    o.gdp = m(row.pib);
    o.yields = { food: m(row.agro), production: m(row.ind), gold: m(row.pib), science: m(row.serv), culture: m(row.adm) };
  }

  // --- medidas do mapa (matrizes por hex) e séries anuais (Brasil, estados, cidades) ---------------------------
  const LABELS = { pibpc: "PIB per capita", pib: "PIB", pop: "População", agro: "Agropecuária", ind: "Indústria", serv: "Serviços",
    adm: "Administração pública", impostos: "Impostos" };
  const label = (k) => ts?.labels?.[k] || LABELS[k] || k;
  const isMoney = (k) => k !== "pop" && !/pop|hab|_n$|count|qtd/.test(k) && (ts.units?.[k] || ts.units?.pib || "").includes("reais");
  function cellKeys() {
    const n = ts.cells.length, Y = ts.years.length;
    return Object.keys(ts).filter((k) => Array.isArray(ts[k]) && ts[k].length === Y && Array.isArray(ts[k][0]) && ts[k][0].length === n);
  }
  const domCache = new Map();
  function domainOf(key, growth) {
    const id = `${key}:${growth ? "g" : "v"}`;
    if (key === "pibpc" && ts.domain?.[growth ? "growth" : "pibpc"]) return ts.domain[growth ? "growth" : "pibpc"];
    if (ts.domain?.[growth ? `${key}_growth` : key]) return ts.domain[growth ? `${key}_growth` : key];
    if (domCache.has(id)) return domCache.get(id);
    const all = [];
    const M = ts[key], first = M[0];
    for (let y = 0; y < M.length; y++) for (let j = 0; j < M[y].length; j++) {
      const v = M[y][j];
      if (v == null || !Number.isFinite(v)) continue;
      if (growth) { if (first[j] > 0) all.push(v / first[j] - 1); } else all.push(v);
    }
    all.sort((a, b) => a - b);
    const q = (p) => all[Math.min(all.length - 1, Math.floor(p * (all.length - 1)))];
    const d = all.length ? [q(0.02), q(0.98)] : [0, 1];
    if (!(d[1] > d[0])) d[1] = d[0] + 1;
    domCache.set(id, d);
    return d;
  }

  function lensFor(k) {
    const size = app.w.grid.size;
    const values = new Array(size).fill(null);
    const y = ts.years[k];
    const growth = metric === "growth" || metric.endsWith(":growth");
    const key = metric === "growth" || metric === "pibpc" ? "pibpc" : metric.replace(/:growth$/, "");
    const M = ts[key] || ts.pibpc;
    const cur = M[k], first = M[0];
    ts.cells.forEach((cell, j) => {
      const v = cur[j];
      if (v == null) return;
      if (!growth) values[cell] = v;
      else if (first[j] > 0) values[cell] = v / first[j] - 1;
    });
    const base = {
      id: `${PREFIX}${metric}:${y}`, group: "analysis", source: ts.sources?.[0] || "ibge_pib_serie", values, higher_is: "good",
    };
    if (key === "pibpc" && !growth) {
      return { ...base, name: `PIB per capita real ${y}`, icon: "l-income", emoji: "💵", unit: `R$ de ${ts.price_year} por habitante`,
        format: "usd", scale: "log", domain: ts.domain.pibpc, ramp: RAMP_PC,
        description: `PIB de ${y} dividido pela população, somando os municípios de cada hex, em reais de ${ts.price_year} (IPCA). A escala é a mesma em todos os anos, para comparar.`,
        note: "PIB por habitante não é renda: mede onde a produção acontece." };
    }
    if (growth) {
      return { ...base, name: `${key === "pibpc" ? "Crescimento" : `${label(key)}: variação`} ${ts.years[0]}–${y}`, icon: "l-income", emoji: "📈", unit: `desde ${ts.years[0]}`,
        format: "pct", scale: "linear", domain: domainOf(key, true), ramp: RAMP_GR,
        description: `Variação ${key === "pibpc" ? "real do PIB per capita" : `de ${label(key)}`} entre ${ts.years[0]} e ${y}${key === "pibpc" ? `, em reais de ${ts.price_year} (IPCA)` : ""}.` };
    }
    const d = domainOf(key, false);
    const money = isMoney(key);
    return { ...base, name: `${label(key)} ${y}`, icon: "l-income", emoji: "📊", unit: ts.units?.[key] || "",
      format: money ? "usd" : "float", scale: d[0] > 0 && d[1] / d[0] > 20 ? "log" : "linear", domain: d, ramp: RAMP_PC,
      description: `${label(key)} em ${y}, por hex${ts.units?.[key] ? ` (${ts.units[key]})` : ""}. A escala é a mesma em todos os anos.` };
  }

  // Séries anuais de um registro {pop: [...], pib: [...], ...}: as que têm um valor por ano, mais o PIB per capita.
  function seriesOf(row) {
    if (!row) return [];
    const Y = ts.years.length;
    const keys = Object.keys(row).filter((k) => Array.isArray(row[k]) && row[k].length === Y && row[k].some((v) => v != null));
    const out = keys.map((k) => ({ key: k, name: label(k), values: row[k], money: isMoney(k), scale: isMoney(k) ? 1e6 : 1 }));
    if (row.pib && row.pop) {
      out.unshift({ key: "pibpc", name: `PIB per capita real, em R$ de ${ts.price_year}`, money: true, scale: 1,
        values: row.pib.map((v, i) => (v == null || !row.pop[i] ? null : (v * 1e6) / row.pop[i])) });
    }
    return out;
  }
  // O município atual, o estado escolhido no mapa ou o Brasil.
  function scope() {
    if (doMuni && doMuni.geoid === M.get()) return doMuni;
    if (uf && ts.states?.[uf]) return { name: (app.data.states || []).find((s) => s.abbr === uf)?.name || uf, row: ts.states[uf] };
    return { name: "Brasil", row: ts.nation };
  }
  let seriesKey = "pibpc";

  function metricButtons() {
    const ks = cellKeys();
    const out = [];
    for (const key of ks) {
      if (key === "pibpc") {
        out.push(["pibpc", `PIB per capita real, em R$ de ${ts.price_year}`], ["growth", `Crescimento real desde ${ts.years[0]}`]);
      } else out.push([key, label(key)], [`${key}:growth`, `${label(key)}: variação`]);
    }
    return out;
  }

  // Desenha tudo; ao trocar o ano só a parte de baixo muda, para o controle deslizante não perder o dedo.
  let el = null;
  function desenhar(corpo) {
    el = corpo;
    if (M.get() && doMuni?.geoid !== M.get()) serieDoMunicipio(M.info());
    if (yi == null) yi = ts.years.length - 1;
    saved = saved || snapshot();
    const n = ts.years.length;
    el.innerHTML = `<div class="tl-topo"><button type="button" class="k-btn tl-play"></button><output class="tl-ano" aria-live="off"></output>
        <div class="tl-faixa"><input type="range" min="0" max="${n - 1}" step="1" value="${yi}" aria-label="Ano"><div><span>${ts.years[0]}</span><span>${ts.years[Math.floor((n - 1) / 2)]}</span><span>${ts.years.at(-1)}</span></div></div></div>
      ${controles(escolha("m", "O mapa mostra", metricButtons(), metric))}<div class="tl-din"></div>`;
    el.querySelector(".tl-play").onclick = togglePlay;
    el.querySelector("input[type=range]").oninput = (e) => go(+e.target.value);
    ligar(app, el, { escolhe: (_, v) => { metric = v; go(yi); } });
    if (!app.state.lens?.id?.startsWith(PREFIX)) go(yi); else render();
  }

  function render() {
    if (!el?.isConnected) return;
    const k = yi, y = ts.years[k], n = ts.nation, pcs = n.pib.map((v, i) => (v * 1e6) / n.pop[i]), ch = pcs[k] / pcs[0] - 1;
    const sc = scope(), series = seriesOf(sc.row), cur = series.find((x) => x.key === seriesKey) || series[0];
    if (cur) seriesKey = cur.key;
    const fmt = (s2, v) => (v == null || !Number.isFinite(v) ? "–" : s2.money ? reais(v * s2.scale) : compact(v * s2.scale));
    // Ano sem dado (ex.: os setores depois de last_sectors): mostra o último ano anterior que tem.
    let sk = k;
    while (cur && sk > 0 && cur.values[sk] == null) sk--;
    const sv = cur?.values[sk], s0 = cur?.values.find((v) => v != null), sch = cur && sv != null && s0 ? sv / s0 - 1 : null;
    const var1 = (x) => `<span class="${x >= 0 ? "pos" : "neg"}">${sinal(x * 100, (v) => pct(v / 100))}</span>`;
    el.querySelector(".tl-ano").textContent = y;
    const b = el.querySelector(".tl-play");
    b.textContent = timer ? "Pausar" : "Animar";
    b.setAttribute("aria-label", timer ? "Pausar" : "Animar os anos");
    el.querySelector("input[type=range]").value = String(k);
    const din = el.querySelector(".tl-din");
    din.innerHTML = `<h3 class="k-h3">Brasil em ${y}</h3><div class="k-kpis">${cartao({ rotulo: `PIB real, em R$ de ${ts.price_year}`, valor: reais(n.pib[k] * 1e6) })}${cartao({ rotulo: "Habitantes", valor: compact(n.pop[k]) })}
        ${cartao({ rotulo: `PIB per capita real, em R$ de ${ts.price_year}`, valor: reais(pcs[k]), sub: k ? `${var1(ch)} desde ${ts.years[0]}` : "" })}</div>
      ${cur ? `<h3 class="k-h3">${esc(sc.name)}</h3>${controles(escolha("s", "Série", series.map((x) => [x.key, x.name]), seriesKey))}
        <div class="k-grande">${fmt(cur, sv)} <small>em ${ts.years[sk]}${sch != null && sk ? `; ${var1(sch)} de ${ts.years[cur.values.indexOf(s0)]} a ${ts.years[sk]}` : ""}</small></div><div class="tl-g"></div>` : ""}
      ${nota(`Reais de ${ts.price_year}, corrigidos pelo IPCA (não é crescimento em volume). Os estandartes do mapa mostram a população e o PIB de ${y}${
        y > ts.last_sectors ? `; os setores só existem até ${ts.last_sectors}` : ""}. Escolha um município, ou toque num estado, para ver a série dele.`)}`;
    if (!cur) return;
    noTempo(din.querySelector(".tl-g"), ts.years, [{ nome: cur.name, v: cur.values.map((v) => (v == null ? null : v * cur.scale)), cor: CORES[0] }], { fmt: (v) => (cur.money ? reais(v) : compact(v)), eixo: (v) => compact(v), altura: 150, tabela: true });
    ligar(app, din, { escolhe: (_, v) => { seriesKey = v; render(); } });
  }

  function go(k) {
    yi = Math.max(0, Math.min(ts.years.length - 1, k));
    for (const c of app.data.cities || []) setNumbers(c, ts.cities[c.id], yi);
    for (const s of app.data.states || []) setNumbers(s, ts.states[s.abbr], yi);
    app.setLens(lensFor(yi));
    app.invalidate();
    render();
  }

  function togglePlay() {
    if (timer) {
      clearInterval(timer);
      timer = null;
    } else {
      if (yi >= ts.years.length - 1) yi = -1;
      timer = setInterval(() => {
        if (yi >= ts.years.length - 1) return togglePlay();
        go(yi + 1);
      }, 900);
    }
    render();
  }

  // Outra lente escolhida (ou o terreno): a linha do tempo sai e devolve os números originais.
  app.on("lens", (l) => { if (p.aberto && ts && !(l?.id || "").startsWith(PREFIX)) p.fechar(); });
  app.timeline = { open: () => p.abrir(), close: () => p.fechar(), go: (y) => ts && p.aberto && go(ts.years.indexOf(y)), get year() { return ts?.years[yi]; } };
}
