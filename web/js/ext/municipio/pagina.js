// Página do município: um lugar só com tudo o que o site sabe de um município, em seções roláveis com índice. Cada
// número traz ano, unidade, mediana da UF e do Brasil, posição, se é oficial ou cálculo e a fonte; o que falta diz por
// quê. As tabelas pesadas (agro, comércio, receitas…) só são baixadas quando a seção delas chega à tela.
import { icon } from "../../ui/icon.js";
import { fmtValue, unitOf, downloadCsv, slug } from "../dados/model.js";
import { criarPainel, celular, esc, int, num, ate, pct, pctv, reais, brl, usd, ord, sinal, mediana, origem, etiqueta, cartoes, secao, vazio, esqueleto, erro, nota, detalhes,
  composicao, barras, piramide, noTempo, tabela, CORES, NEUTRA } from "../kit/index.js";
import { SECOES, camposDa, nomeEAno, tipoDe, porque, frases } from "./indicadores.js";
import { SEGS, rowOf } from "../receitas/muni.js";

const ACHADOS = ["3550308", "3304557", "5300108", "2927408", "1302603", "4106902", "5103403", "4314902"]; // atalhos de quem ainda não escolheu

export function instalarPagina(app) {
  let model = null, visto = null, irPara = null, vigia = null;
  const M = app.municipio;
  const fontes = new Map((app.data.sources || []).map((s) => [s.id, s]));
  const atual = () => (M.get() ? model.byGeoid.get(M.get()) : null);

  const p = criarPainel(app, {
    id: "municipio", botao: "btn-municipio", icone: "w-landmark", rotulo: "Município", grupo: "explorar",
    dica: "Município: todos os números de um município num lugar só, com a posição dele no estado e no país",
    titulo: "Município", municipal: true, cheia: true,
    largura: () => Math.round(Math.max(520, Math.min(900, innerWidth * (innerWidth > 1500 ? 0.46 : 0.54)))),
    carregar: async () => { model = await M.modelo(); },
    desenhar,
    aoFechar: () => { vigia?.disconnect(); vigia = null; visto = null; },
  });

  // Medianas da UF (a do Brasil o modelo já guarda).
  const medUf = new Map();
  function medianaUf(f, uf) {
    const k = `${f.key}|${uf}`;
    if (!medUf.has(k)) medUf.set(k, mediana(model.munis.filter((m) => m.uf === uf).map((m) => model.value(m, f.key))));
    return medUf.get(k);
  }
  const nomeDaUf = (uf) => (app.data.states || []).find((s) => s.abbr === uf)?.name || uf;

  // --- um indicador ---------------------------------------------------------------------------------------------------
  function dadosDe(m, f) {
    const v = model.value(m, f.key), r = typeof v === "number" ? model.rank(m, f) : null, fonte = fontes.get(f.source);
    const [nome, ano] = nomeEAno(f, fonte);
    return { f, v, r, nome, ano, unidade: unitOf(f), daUf: /^consumo_uf_/.test(f.key), mu: r ? medianaUf(f, m.uf) : null, mb: r ? model.median(f) : null, tipo: tipoDe(f) };
  }
  const posicao = (r, uf) => (!r ? "" : `${r.ufN > 1 ? `<b>${ord(r.uf)}</b> de ${int(r.ufN)} em ${esc(uf)}` : `único município de ${esc(uf)}`}, <b>${ord(r.nat)}</b> de ${int(r.natN)} no Brasil`);
  function indicador(m, d, sec) {
    const { f, v, r, nome, ano, unidade } = d;
    const metodo = sec.metodologia && d.tipo === "calculo" ? sec.metodologia : undefined;
    const texto = typeof v !== "number";
    return `<div class="mu-ind${texto ? " txt" : ""}">
      <div class="mu-ind-n"><span class="mu-nome">${esc(nome)}</span><span class="mu-ano">${esc(ano)}</span></div>
      <div class="mu-ind-v"><b>${esc(fmtValue(f, v))}</b>${unidade ? ` <small>${esc(unidade)}</small>` : ""}</div>
      ${r && !d.daUf ? `<div class="mu-regua" role="img" aria-label="Maior que ${Math.floor(r.pct * 100)}% dos municípios do Brasil" title="Posição entre os municípios do Brasil: à esquerda os menores valores, à direita os maiores. O traço é o meio da lista."><i style="left:${(r.pct * 100).toFixed(1)}%"></i></div>
      <dl class="mu-ref"><div><dt>Mediana ${esc(m.uf)}</dt><dd>${esc(fmtValue(f, d.mu))}</dd></div><div><dt>Mediana Brasil</dt><dd>${esc(fmtValue(f, d.mb))}</dd></div>
      <div class="pos"><dt>Posição (1º = maior)</dt><dd>${posicao(r, m.uf)}</dd></div></dl>` : d.daUf ? `<p class="mu-obs">Valor do estado inteiro (${esc(nomeDaUf(m.uf))}): a fonte não publica por município.</p>` : ""}
      <div class="mu-orig">${origem({ fonte: f.source, ano, tipo: d.tipo, formula: f.description && f.description !== f.label ? f.description : undefined, metodologia: metodo })}</div></div>`;
  }

  function corpoDaSecao(m, sec) {
    const { principais, outras } = camposDa(sec, model);
    const tem = (d) => d.v != null && d.v !== "";
    const P = principais.map((f) => dadosDe(m, f)), O = outras.map((f) => dadosDe(m, f));
    const falta = [...P, ...O].filter((d) => !tem(d)), ps = P.filter(tem), os = O.filter(tem);
    const faltaHtml = falta.length ? detalhes(`Sem dado para este município: ${falta.length} ${falta.length === 1 ? "número" : "números"}`,
      `<ul class="k-lista">${falta.map((d) => `<li><b>${esc(d.nome)}</b>${d.ano ? ` (${esc(d.ano)})` : ""}: ${porque(d.f)}.</li>`).join("")}</ul>`) : "";
    if (!ps.length && !os.length) return vazio("Sem dados desta seção para o município", falta.length ? `Motivo: ${porque(falta[0].f)}.` : "", { ic: "help" }) + faltaHtml;
    return `<div class="mu-inds">${ps.map((d) => indicador(m, d, sec)).join("")}</div>
      ${os.length ? detalhes(`Mais ${os.length} indicadores`, `<div class="mu-inds">${os.map((d) => indicador(m, d, sec)).join("")}</div>`) : ""}${faltaHtml}`;
  }

  // --- resumo -----------------------------------------------------------------------------------------------------------
  const EMPREGO = ["vinculos_rais_2025", "emprego_rais_2025_microdados", "formal_jobs"];
  const campo = (k) => model.fields.find((f) => f.key === k);
  function resumo(m) {
    const chaves = ["population", "gdp", "income", "idhm", EMPREGO.find((k) => model.idx[k] != null)].filter(Boolean);
    const ds = chaves.map(campo).filter(Boolean).map((f) => dadosDe(m, f));
    const pop = ds.find((d) => d.f.key === "population"), nasc = model.value(m, "perfil");
    const setores = [["services_share", "serviços"], ["industry_share", "indústria"], ["government_share", "setor público"], ["agro_share", "agropecuária"]]
      .map(([k, n]) => [model.value(m, k), n]).filter(([v]) => v != null).sort((a, b) => b[0] - a[0]);
    const f1 = pop?.r ? `${esc(m.name)} tem <b>${esc(int(pop.v))}</b> habitantes, ${pop.r.ufN > 1 ? `${ord(pop.r.uf)} município mais populoso ${esc(m.uf === "DF" ? "do" : "de")} ${esc(nomeDaUf(m.uf))} e ` : ""}${ord(pop.r.nat)} do Brasil.${
      setores.length ? ` O maior setor da economia é ${setores[0][1]}, com ${pct(setores[0][0], 0)} do valor adicionado (2021).` : nasc ? ` Perfil econômico: ${esc(nasc)}.` : ""}` : "";
    const fs = [f1, ...frases(m, model, (f, v) => esc(fmtValue(f, v)))].filter(Boolean);
    return `<div class="mu-frases">${fs.map((t) => `<p>${t}</p>`).join("")}</div>
      <div class="mu-cards">${ds.map((d) => `<div class="mu-card"><span class="mu-nome">${esc(d.nome)}</span><span class="mu-ano">${esc(d.ano)}</span><b>${esc(d.f.key === "population" || EMPREGO.includes(d.f.key) ? int(d.v) : fmtValue(d.f, d.v))}</b>
        ${d.r ? `<span class="mu-pos">${posicao(d.r, m.uf)}</span><span class="mu-med">Mediana: ${esc(m.uf)} ${esc(fmtValue(d.f, d.mu))}, Brasil ${esc(fmtValue(d.f, d.mb))}</span>` : `<span class="mu-pos">Sem dado: ${porque(d.f)}.</span>`}
        ${origem({ fonte: d.f.source, ano: d.ano, tipo: d.tipo, formula: d.f.description !== d.f.label ? d.f.description : undefined })}</div>`).join("")}</div>
      ${nota("As frases são montadas por regra fixa: entram os indicadores em que o município fica mais longe do meio da lista do Brasil. Descrevem posição, não causa nem qualidade.")}`;
  }

  // --- gráficos por seção (dados sob demanda) -----------------------------------------------------------------------------
  const ufDocs = new Map();
  const ufDoc = (uf) => {
    if (!ufDocs.has(uf)) ufDocs.set(uf, fetch(`data/relatorio/${uf}.json`).then((r) => { if (!r.ok) throw new Error(`série do PIB de ${uf}: HTTP ${r.status}`); return r.json(); }).catch((e) => { ufDocs.delete(uf); throw e; }));
    return ufDocs.get(uf);
  };
  const arquivo = (n) => app.loadData(n).then((d) => { if (!d) throw new Error(`data/${n}.json não carregou`); return d; });

  const EXTRA = {
    async economia(el, m) {
      const d = await ufDoc(m.uf), x = d.municipios?.[m.geoid];
      if (!x) return el.replaceChildren();
      const real = x.pib.map((v, i) => (v == null || !x.pop[i] ? null : (v * 1000 * d.deflator[d.years[i]]) / x.pop[i]));
      const v = x.vab, partes = [["Serviços", v?.servicos], ["Indústria", v?.industria], ["Setor público", v?.adm_publica], ["Agropecuária", v?.agro], ["Impostos sobre produtos", v?.impostos]];
      el.innerHTML = `<div class="mu-g"></div>${v ? `<p class="k-graf-t">De onde vem o PIB, ${d.sector_year}</p>${composicao(partes.map(([nome, y], i) => ({ nome, v: (y || 0) * 1000, cor: i === 4 ? NEUTRA : CORES[i] })), { fmt: reais, rotulo: "Composição do PIB" })}` : ""}
        ${nota(`PIB per capita em reais de ${d.price_year}, corrigido pelo IPCA ${etiqueta("ca")}. Composição a preços de ${d.sector_year}, o último ano com setores ${etiqueta("of")}.`)}`;
      noTempo(el.querySelector(".mu-g"), d.years, [{ nome: m.name, v: real }], { titulo: `PIB per capita, ${d.years[0]} a ${d.years.at(-1)}`, fmt: (y) => brl(y), eixo: (y) => `${ate(y / 1000, 0)} mil`, altura: 180, zero: true });
    },
    async trabalho(el, m) {
      const [d, r] = await Promise.all([arquivo("regional_mun"), arquivo("regional")]);
      const e = d.mun[m.geoid]?.[0];
      const tot = e?.reduce((a, b) => a + b, 0), nac = d.nat2025.reduce((a, b) => a + b, 0);
      if (!tot) { el.innerHTML = nota("A RAIS 2025 não registra vínculo formal por setor neste município."); return; }
      const l = d.secs.map((s, i) => ({ s, v: e[i], ql: e[i] / tot / (d.nat2025[i] / nac) })).filter((x) => x.v > 0).sort((a, b) => b.v - a.v).slice(0, 8);
      el.innerHTML = `<p class="k-graf-t">Onde estão os empregos formais, 2025</p>${barras(l.map((x) => ({ nome: r.secoes[x.s].curto, sub: `QL ${num(x.ql, 1)}`, v: x.v, texto: `${int(x.v)} <small>${pct(x.v / tot)}</small>` })), { numeradas: false })}
        ${nota(`Vínculos em 31/12/2025, RAIS ${etiqueta("of")}. QL ${etiqueta("ca")} é o peso do setor aqui dividido pelo peso dele no Brasil: acima de 1, o município concentra mais esse setor que o país.`)}`;
    },
    async financas(el, m) {
      const d = await arquivo("receitas"), r = rowOf(d, m.geoid);
      if (!r) { el.innerHTML = nota(`A prefeitura não entregou ao Tesouro a declaração de contas (DCA) de ${d.ano} nem a de ${d.ano - 1}.`); return; }
      el.innerHTML = `<p class="k-graf-t">De onde vem a receita da prefeitura, ${r.ano}</p>${composicao(SEGS.map((s) => ({ nome: s.nome, cor: s.cor, v: s.parts.reduce((a, k) => a + r[k], 0) })), { fmt: reais, total: r.total, rotulo: "Composição da receita corrente" })}`;
    },
    async agro(el, m) {
      const d = await arquivo("agro"), c = Object.fromEntries(d.columns.map((k, i) => [k, i])), r = d.rows.find((x) => x[0] === m.geoid);
      if (!r?.[c.vpa]) { el.innerHTML = nota("O IBGE não registrou produção agropecuária neste município."); return; }
      const top = (r[c.top_produtos] || []).slice(0, 5);
      el.innerHTML = `<p class="k-graf-t">Valor da produção, ${d.ano_producao}</p>${composicao(d.partes_vpa.map((p2, i) => ({ nome: p2.label, v: r[c[p2.id]] || 0, cor: CORES[i] })), { fmt: reais, rotulo: "Valor da produção por origem" })}
        ${top.length ? `<p class="k-graf-t">Principais lavouras</p>${barras(top.map(([n, v]) => ({ nome: n, v, texto: reais(v) })))}` : ""}`;
    },
    async comercio(el, m) {
      const d = await arquivo("comex"), x = d.mun[m.geoid];
      if (!x) { el.innerHTML = nota("Nenhuma empresa com domicílio fiscal no município exportou ou importou em 2025 e 2026."); return; }
      const lista = (a, tot, nome, t) => (a?.length ? `<p class="k-graf-t">${t}</p>${barras(a.slice(0, 5).map(([k, v]) => ({ nome: nome(k), v, texto: `${usd(v)} <small>${pct(v / tot)}</small>` })))}` : "");
      const pais = (k) => d.paises[k]?.[0] || k, prod = (k) => d.produtos[k] || `SH ${k}`;
      el.innerHTML = `${x.e?.[2] ? lista(x.ep26, x.e[2], pais, `Para onde vende, ${d.periodos["2026"]}`) + lista(x.es26, x.e[2], prod, "O que vende") : nota(`Sem exportação em ${d.periodos["2026"]}.`)}
        ${x.i?.[2] ? lista(x.ip26, x.i[2], pais, `De onde compra, ${d.periodos["2026"]}`) : ""}${nota("Conta o domicílio fiscal da empresa, que nem sempre é onde se produz.")}`;
    },
    async populacao(el, m) {
      const d = await arquivo("demografia_piramides"), r = d.mun[m.geoid];
      if (!r) { el.innerHTML = nota("O Censo 2022 não traz a idade deste município (instalado depois)."); return; }
      const dez = r.length >= 84;
      el.innerHTML = `<p class="k-graf-t">Idade da população</p>${piramide(d.grupos, r.slice(0, 21), r.slice(21, 42), dez ? r.slice(42, 63) : null, dez ? r.slice(63, 84) : null)}`;
    },
    async moradia(el, m) {
      const v = (k) => model.value(m, k), q = v("pct_proprio_2022"), pg = v("pct_proprio_pagando_2022");
      if (q == null) return el.replaceChildren();
      const partes = [["Próprio quitado", q - pg], ["Próprio pagando", pg], ["Alugado", v("pct_alugado_2022")], ["Cedido", v("pct_cedido_2022")]];
      const resto = 1 - partes.reduce((a, [, x]) => a + (x || 0), 0);
      el.innerHTML = `<p class="k-graf-t">Como as famílias moram, Censo 2022</p>${composicao([...partes.map(([nome, x]) => ({ nome, v: x || 0 })), { nome: "Outra condição", v: Math.max(0, resto), cor: NEUTRA }], { fmt: (x) => pct(x), total: 1 }).replace(/ <small>[^<]*<\/small>/g, "")}`;
    },
    async energia(el, m) {
      const cl = [["Residencial", "residencial"], ["Comercial", "comercial"], ["Industrial", "industrial"], ["Rural", "rural"], ["Outras", "outras"]].map(([nome, k]) => ({ nome, v: model.value(m, `gd_solar_kw_${k}`) || 0 }));
      if (!cl.some((c) => c.v)) return el.replaceChildren();
      el.innerHTML = `<p class="k-graf-t">Quem gera energia solar aqui</p>${composicao(cl, { fmt: (x) => `${int(x)} kW`, rotulo: "Potência solar por classe" })}`;
    },
  };

  // --- página ------------------------------------------------------------------------------------------------------------
  function desenhar(el) {
    vigia?.disconnect();
    const m = atual();
    visto = m?.geoid || null;
    if (!m) return brasil(el);
    const texto = [m.uf === "DF" ? nomeDaUf(m.uf) : nomeDaUf(m.uf), model.value(m, "porte_populacional") ? `${model.value(m, "porte_populacional")} hab.` : ""].filter(Boolean);
    const cid = m.city ? app.cityById.get(m.city) : null;
    el.innerHTML = `<header class="mu-cab"><h3>${esc(m.name)}</h3><p>${esc(texto[0])}. Código IBGE ${esc(m.geoid)}.${cid && cid.metro !== false ? ` Faz parte da região de ${esc(cid.name)}.` : ""}</p>
        <div class="mu-acoes">
          <button type="button" class="k-btn" data-a="comparar">${icon("layers", "", { size: 14 })}Comparar</button>
          <button type="button" class="k-btn" data-a="csv">${icon("resources", "", { size: 14 })}Baixar CSV</button>
          ${app.cartoes ? `<button type="button" class="k-btn" data-a="cartao">${icon("share", "", { size: 14 })}Cartão</button>` : ""}
          ${app.relatorio ? `<button type="button" class="k-btn" data-a="pdf">${icon("book", "", { size: 14 })}Relatório PDF</button>` : ""}
          <button type="button" class="k-btn" data-a="link">${icon("share", "", { size: 14 })}Copiar link</button>
          <button type="button" class="k-btn" data-a="voar">${icon("map", "", { size: 14 })}Ver no mapa</button>
          ${cid ? `<button type="button" class="k-btn" data-a="cidade">${icon("people", "", { size: 14 })}Abrir a região no jogo</button>` : ""}</div></header>
      <div class="mu-pagina"><nav class="mu-indice" aria-label="Seções da página">${SECOES.map((s) => `<a href="#" data-ir="${s.id}">${icon(s.ic, "", { size: 15 })}<span>${esc(s.nome)}</span></a>`).join("")}</nav>
      <div class="mu-secoes">${SECOES.map((s) => `<section class="k-sec mu-sec" id="mu-${s.id}" data-sec="${s.id}" aria-labelledby="mu-h-${s.id}"><h3 id="mu-h-${s.id}">${icon(s.ic, "", { size: 18 })}<span>${esc(s.nome)}</span></h3>
        <div class="mu-corpo">${s.id === "resumo" ? resumo(m) : esqueleto(`Carregando ${s.nome}`, 3)}</div></section>`).join("")}</div></div>`;
    ligar(el, m);
    preencher(el, m);
    if (irPara) { const alvo = irPara; irPara = null; requestAnimationFrame(() => rolar(el, alvo, false)); }
  }

  function brasil(el) {
    const n = app.data.nation?.nation || {}, sm = (k) => model.median(campo(k) || { key: k });
    el.innerHTML = `<header class="mu-cab"><h3>Brasil</h3><p>Escolha um município para ver tudo sobre ele: economia, trabalho, finanças, agro, comércio exterior, população, saúde, educação, moradia, clima e energia.</p></header>
      <div class="k-chips">${ACHADOS.filter((g) => model.byGeoid.has(g)).map((g) => `<button type="button" class="k-chip" data-g="${g}">${esc(model.byGeoid.get(g).name)}</button>`).join("")}</div>
      ${secao("O país em números", cartoes([
        { rotulo: "População", valor: int(n.population), sub: n.population_year ? `estimativa ${n.population_year}` : "", tipo: "of" },
        { rotulo: "PIB", valor: reais(n.gdp), sub: n.gdp_year ? String(n.gdp_year) : "", tipo: "of" },
        { rotulo: "Desocupação", valor: pct(n.unemployment), sub: String(n.unemployment_year || ""), tipo: "ca" },
        { rotulo: "Ensino superior", valor: pct(n.bachelors), sub: "Censo 2022", tipo: "ca" }]))}
      ${secao("O município do meio", `${nota("A mediana é o valor do meio quando os municípios são postos em ordem: metade fica acima, metade abaixo.")}${tabela(["Indicador", { t: "Mediana", n: 1 }, "Ano"],
        ["population", "income", "work_income", "unemployment", "idhm", "ideb_2023", "sewer", "receita_corrente_pc", "mortalidade_infantil_2025"].map(campo).filter(Boolean).map((f) => { const [nome, ano] = nomeEAno(f, fontes.get(f.source)); return [esc(nome), `${esc(fmtValue(f, sm(f.key)))}`, esc(ano)]; }))}`)}`;
    el.querySelectorAll("[data-g]").forEach((b) => (b.onclick = () => M.set(b.dataset.g, { origem: "pagina", voar: true })));
  }

  // As seções são preenchidas quando chegam perto da tela.
  function preencher(el, m) {
    const raiz = p.corpo, feitas = new Set(["resumo"]);
    const enche = async (s) => {
      if (feitas.has(s.id)) return;
      feitas.add(s.id);
      const cx = el.querySelector(`#mu-${s.id} .mu-corpo`);
      const b = [s.painel, s.painel2].filter((x) => x && app[x[0]]?.open).map(([id, nome]) => `<button type="button" class="k-btn" data-painel="${id}">Ver painel completo: ${esc(nome)}</button>`);
      const lt = s.tema ? (app.atalhosTerritorio || []).filter((a) => s.tema.includes(a.tema)).slice(0, 5).map((a) => `<button type="button" class="k-chip" data-atalho="${esc(a.id)}">${esc(a.nome)}</button>`) : [];
      cx.innerHTML = `<div class="mu-extra"></div>${corpoDaSecao(m, s)}<div class="mu-pe">${b.join("")}${lt.length ? `<div class="k-chips"><span class="k-chips-t">Ver no mapa</span>${lt.join("")}</div>` : ""}</div>`;
      cx.querySelectorAll("[data-painel]").forEach((x) => (x.onclick = () => abrirPainel(x.dataset.painel)));
      cx.querySelectorAll("[data-atalho]").forEach((x) => (x.onclick = () => (app.atalhosTerritorio || []).find((a) => a.id === x.dataset.atalho)?.abrir()));
      const ex = cx.querySelector(".mu-extra");
      const f = EXTRA[s.id];
      if (!f) { ex.remove(); return; }
      ex.innerHTML = esqueleto(`Carregando o gráfico de ${s.nome}`, 3);
      const tenta = () => f(ex, m).catch((e) => {
        console.warn("município:", s.id, e);
        ex.innerHTML = erro("Não foi possível carregar o gráfico desta seção.", String(e.message || e));
        ex.querySelector("[data-tentar]").onclick = () => { ex.innerHTML = esqueleto("", 3); tenta(); };
      });
      await tenta();
    };
    const porId = new Map(SECOES.map((s) => [s.id, s]));
    vigia = new IntersectionObserver((es) => { for (const e of es) if (e.isIntersecting) enche(porId.get(e.target.dataset.sec)); }, { root: raiz, rootMargin: "350px 0px" });
    el.querySelectorAll(".mu-sec").forEach((s) => vigia.observe(s));
    // índice: marca a seção que está no alto
    let q = 0;
    const marca = () => {
      q = 0;
      if (!el.isConnected) { raiz.removeEventListener("scroll", rola); return; }
      const topo = raiz.getBoundingClientRect().top + 90;
      let id = "resumo";
      for (const s of el.querySelectorAll(".mu-sec")) if (s.getBoundingClientRect().top <= topo) id = s.dataset.sec;
      if (raiz.scrollTop + raiz.clientHeight >= raiz.scrollHeight - 4) id = SECOES.at(-1).id;
      const nav = el.querySelector(".mu-indice");
      nav.querySelectorAll("a").forEach((a) => {
        const on = a.dataset.ir === id;
        if (on && a.getAttribute("aria-current") !== "true") { const d = a.offsetLeft - nav.clientWidth / 2 + a.offsetWidth / 2; nav.scrollTo({ left: d, behavior: "smooth" }); }
        a.toggleAttribute("aria-current", on); if (on) a.setAttribute("aria-current", "true");
      });
    };
    const rola = () => { q ||= requestAnimationFrame(marca); };
    raiz.addEventListener("scroll", rola, { passive: true });
    marca();
    p.encher = enche;
  }
  async function rolar(el, id, suave = true) {
    const alvo = el.querySelector(`#mu-${id}`);
    if (!alvo) return;
    // enche as anteriores primeiro, para a altura não mudar embaixo do leitor
    const k = SECOES.findIndex((s) => s.id === id);
    const vez = p.vez;
    await Promise.all(SECOES.slice(0, k + 1).map((s) => p.encher?.(s)));
    if (p.vez !== vez || !el.isConnected) return;
    const nav = el.querySelector(".mu-indice"), topo = getComputedStyle(nav).flexDirection === "row" ? nav.offsetHeight : 0;
    const y = p.corpo.scrollTop + alvo.getBoundingClientRect().top - p.corpo.getBoundingClientRect().top - topo - 4;
    p.corpo.scrollTo({ top: y, behavior: suave && !matchMedia("(prefers-reduced-motion: reduce)").matches ? "smooth" : "auto" });
  }

  function abrirPainel(id) {
    const arg = { regional: "municipio", comex: "mun", demografia: "piramide", receitas: "muni", agro: "ficha" }[id];
    app[id].open(arg);
  }

  function ligar(el, m) {
    el.querySelectorAll("[data-ir]").forEach((a) => (a.onclick = (e) => { e.preventDefault(); rolar(el, a.dataset.ir); }));
    const A = {
      comparar: () => app.dados?.comparar?.(m.geoid),
      csv: () => baixar(m),
      cartao: () => app.cartoes.open({ kind: "muni", geoid: m.geoid }),
      pdf: async (b) => {
        b.disabled = true;
        const t = b.lastChild, antes = t.textContent;
        t.textContent = "Gerando…";
        await app.relatorio.gerar({ kind: "muni", geoid: m.geoid }, { onStatus: (msg, c) => c === "err" && app.ui.toast(msg) });
        b.disabled = false;
        t.textContent = antes;
      },
      link: async () => {
        const url = `${location.origin}${location.pathname}#municipio=${m.geoid}`;
        try { await navigator.clipboard.writeText(url); app.ui.toast("Link copiado."); } catch { app.ui.toast(url); }
      },
      voar: () => { if (celular()) p.fechar(); M.voar(m.geoid); },
      cidade: () => { const c = app.cityById.get(m.city); if (c) app.cityView?.open(c); },
    };
    el.querySelectorAll("[data-a]").forEach((b) => (b.onclick = () => A[b.dataset.a](b)));
  }

  function baixar(m) {
    const linhas = [];
    for (const s of SECOES.slice(1)) {
      const { principais, outras } = camposDa(s, model);
      for (const f of [...principais, ...outras]) {
        const d = dadosDe(m, f), fo = fontes.get(f.source);
        linhas.push([s.nome, d.nome, d.ano, d.v, f.format === "pct" ? "fração (0,25 = 25%)" : f.unit || "", d.mu, d.mb, d.r?.uf, d.r?.ufN, d.r?.nat, d.r?.natN, d.tipo === "calculo" ? "cálculo" : "oficial", fo ? `${fo.publisher}: ${fo.title}` : f.source || "", d.v == null ? porque(f) : ""]);
      }
    }
    downloadCsv(`brasilciv-${slug(`${m.name}-${m.uf}`)}.csv`, ["secao", "indicador", "periodo", "valor", "unidade", "mediana_uf", "mediana_brasil", "posicao_uf", "municipios_uf", "posicao_brasil", "municipios_brasil", "tipo", "fonte", "motivo_sem_dado"], linhas);
    app.ui.toast("Baixando o CSV do município.");
  }

  return {
    get aberta() { return p.aberto; },
    fechar: () => p.fechar(),
    abrir: async (secaoId = null, { voar = false } = {}) => {
      irPara = secaoId;
      const jaVisto = p.aberto && visto === M.get();
      await p.abrir();
      if (voar && M.get()) M.voar(M.get());
      if (jaVisto && secaoId) { irPara = null; rolar(p.corpo, secaoId); }
      return p;
    },
  };
}
