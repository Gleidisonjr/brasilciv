// Painel "Regional": indicadores DESCRITIVOS de economia regional calculados no passo pipeline_br/regional_br.py.
// Abas: Setores (emprego e QL por seção CNAE), Município (QL, shift-share, HHI e entropia de um município),
// Shift-share (por região e UF), Desigualdade (Gini e Theil T 2002–2023, decomposição entre/dentro) e Método
// (validação contra os totais oficiais, explicação de cada fórmula). Dados: data/regional.json e, sob demanda,
// data/regional_mun.json. Metodologia completa: docs/metodologia/regional.md. URL: #regional=<aba>[.<geoid>]
import { criarPainel, carregarDados, metodologia, esc, num as nf, int, pct, sinal as sgn, secao, tabela, cartoes, nota, paragrafo, detalhes, vazio, esqueleto, erro, ligar, clicavel, lentes,
  OFICIAL, CALCULO as CALC, barras, noTempo } from "../kit/index.js";

const ABAS = [{ id: "setores", nome: "Setores" }, { id: "municipio", nome: "Município", municipal: true }, { id: "shiftshare", nome: "Emprego 2015–2025" }, { id: "desigualdade", nome: "Desigualdade" }, { id: "metodo", nome: "Método" }];
const pctS = (v, d = 1) => sgn(v == null ? null : v * 100, (x) => `${nf(x, d)}%`);
const cor = (v) => (v < 0 ? "neg" : "pos");

export function install(app) {
  const M = app.municipio;
  let R = null, abriuSetor = null;
  const st = { sort: "e2025", desc: true };

  const p = criarPainel(app, {
    id: "regional", botao: "btn-regional", icone: "map", rotulo: "Regional", grupo: "economia", largura: 520,
    dica: "Economia regional: especialização (QL), shift-share, diversificação e desigualdade entre municípios",
    titulo: "Economia regional", abas: ABAS, chave: "regional",
    lerLink: (aba) => aba + (aba === "municipio" && M.get() ? `.${M.get()}` : ""),
    abrirLink: (v) => { const [t, g] = String(v).split("."); if (!ABAS.some((x) => x.id === t)) return false; if (g) M.set(g, { origem: "link", voar: true }); return t; },
    carregar: async () => { R = await carregarDados(app, "regional"); },
    aoFechar: soltaDestaque,
    desenhar(el, aba) {
      if (aba !== "setores") soltaDestaque();
      ({ setores: renderSetores, municipio: renderMunicipio, shiftshare: renderShift, desigualdade: renderDesig, metodo: renderMetodo })[aba](el);
      liga(el);
    },
    fontes: () => `<p>Indicadores descritivos clássicos de economia regional (Haddad 1989) sobre dados oficiais: RAIS (MTE) e PIB dos Municípios (IBGE).
      ${OFICIAL} = número oficial; ${CALC} = conta feita aqui, explicada na aba Método. Nada aqui é previsão.</p><p>${metodologia("regional")}.</p>`,
  });
  const liga = (el) => { ligar(app, el, { ordena: (k) => { if (st.sort === k) st.desc = !st.desc; else { st.sort = k; st.desc = k !== "sec"; } p.redesenhar(); } });
    el.querySelectorAll("[data-geo]").forEach((a) => (a.onclick = (e) => { e.stopPropagation(); M.set(a.dataset.geo, { origem: "tabela", voar: true }); p.ir("municipio"); })); };

  // Destaque passageiro dos municípios de maior QL de um setor.
  let meu = null;
  function destaca(geoids) {
    const cells = geoids.flatMap((g) => M.hexes(g));
    if (cells.length) app.setHighlight((meu = { cells: new Set(cells), color: "#ffe08a" }));
  }
  function soltaDestaque() { if (meu && app.state.highlight === meu) app.setHighlight(null); meu = null; }

  const muniName = (g) => (R.nomes[g] ? `${R.nomes[g][0]} (${R.nomes[g][1]})` : g);
  const muniLink = (g) => (R.nomes[g] ? `<button type="button" class="k-link" data-geo="${esc(g)}">${esc(muniName(g))}</button>` : esc(g));
  const am = (s) => `<i class="k-am" style="background:${R.secoes[s]?.cor || "#777"}"></i>`;

  // Setores -----------------------------------------------------------------------------------------------------
  function renderSetores(body) {
    if (!R.setores) { body.innerHTML = vazio("Sem dados da RAIS neste build"); return; }
    const k = st.sort, min = R.parametros.min_emp, V = R.diversificacao;
    const rows = R.setores.map((d) => ({ ...d, var: d.e2015 ? d.e2025 / d.e2015 - 1 : null }))
      .sort((a, b) => ((a[k] ?? -Infinity) > (b[k] ?? -Infinity) ? 1 : (a[k] ?? -Infinity) < (b[k] ?? -Infinity) ? -1 : 0) * (st.desc ? -1 : 1));
    const linhas = rows.flatMap((d) => {
      const aberta = abriuSetor === d.sec;
      const l = [[[`${am(d.sec)}${d.sec} ${esc(d.curto)}`, int(d.e2025), pctS(d.var), int(d.n_ql1), int(d.n_principal)], { attrs: `data-sec="${d.sec}" aria-expanded="${aberta}"`, cls: aberta ? "on" : "" }]];
      if (aberta) l.push([[`<span class="rg-det">${esc(d.nome)}. Maiores QL (ao menos ${min} vínculos): ${d.top.map(([g, q, e]) => `${muniLink(g)} QL ${nf(q, 1)} (${int(e)} vínculos)`).join("; ") || "nenhum"}.</span>`], { cls: "det", attrs: 'data-det="1"' }]);
      return l;
    });
    body.innerHTML = `${paragrafo(`<b>Quociente locacional (QL)</b> ${CALC}: quanto um setor pesa no emprego formal do município comparado com o peso
        dele no Brasil. QL = 2: o setor tem o dobro do peso local que tem no país. O município é “especializado” num setor quando
        QL &gt; 1 e há ao menos ${min} vínculos nele (administração pública, serviços domésticos e organismos internacionais ficam fora).`)}
      ${lentes(app, [["especializacao_ql_2025", "Especialização"], ["ql_max_2025", "Maior QL"], ["ql_agro_2025", "QL agro"], ["ql_industria_2025", "QL indústria"]])}
      ${secao("Emprego formal por setor, Brasil", `${nota(`Vínculos ativos em 31/12 ${OFICIAL} (soma dos microdados da RAIS por seção CNAE 2.0). Toque numa linha para ver os municípios com maior QL no setor.`)}
      ${tabela([{ t: "Seção CNAE", ordena: "sec" }, { t: "Vínculos 2025", n: 1, ordena: "e2025", dica: "Vínculos ativos em 31/12/2025" }, { t: "Variação 2015–25", n: 1, ordena: "var" },
        { t: "Municípios com QL&gt;1", n: 1, ordena: "n_ql1", dica: `Municípios com QL > 1 e ao menos ${min} vínculos no setor` }, { t: "É o principal em", n: 1, ordena: "n_principal", dica: "Municípios em que este é o setor de maior QL" }], linhas, { ordem: k, desc: st.desc })}`)}
      ${V ? secao(`Diversificação do emprego ${CALC}`, `${nota(`HHI = soma dos quadrados das participações dos 21 setores no emprego (perto de 1 = tudo num setor só). Entropia relativa:
        0 = um setor só, 1 = emprego igualmente repartido.`)}
        ${tabela(["", { t: "HHI", n: 1 }, { t: "Entropia", n: 1 }], [["Brasil inteiro", nf(V.hhi_brasil, 3), nf(V.entropia_brasil, 3)], ["Município mediano", nf(V.hhi_mediana, 3), nf(V.entropia_mediana, 3)]])}
        <p class="k-graf-t">Municípios por faixa do HHI</p>${barras(Object.entries(V.faixas_hhi).map(([f, v]) => ({ nome: f.replace("1.01", "1").replaceAll(".", ","), v, texto: int(v) })), { numeradas: false })}
        ${lentes(app, [["hhi_emprego_2025", "HHI"], ["entropia_emprego_2025", "Entropia"]])}`) : ""}`;
    body.querySelectorAll("tr[data-det] th").forEach((t) => (t.colSpan = 5));
    clicavel(body, "tr[data-sec]", (tr) => {
      abriuSetor = abriuSetor === tr.dataset.sec ? null : tr.dataset.sec;
      if (abriuSetor) destaca(R.setores.find((x) => x.sec === abriuSetor).top.map((t) => t[0])); else soltaDestaque();
      p.redesenhar();
    });
  }

  // Município ---------------------------------------------------------------------------------------------------
  function renderMunicipio(host) {
    const g = M.get();
    host.innerHTML = esqueleto("Carregando o emprego por setor…");
    const vez = p.vez;
    Promise.all([carregarDados(app, "regional_mun"), M.modelo()]).then(([mun, model]) => {
      if (p.vez !== vez || !p.aberto) return;
      if (g) umMunicipio(host, g, mun, model); else oBrasil(host, mun);
      liga(host);
    }, (e) => { if (p.vez === vez) { host.innerHTML = erro("Não foi possível carregar o emprego por setor.", e.message); host.querySelector("[data-tentar]").onclick = () => p.redesenhar(); } });
  }
  const soma = (v) => v.reduce((x, y) => x + y, 0);

  function oBrasil(host, mun) {
    const t25 = soma(mun.nat2025), t15 = soma(mun.nat2015 || []), V = R.diversificacao, S = R.shiftshare;
    host.innerHTML = `<h3 class="k-nome">Brasil</h3>${nota("Escolha um município para ver a especialização de cada setor, a decomposição do emprego 2015–2025 e a diversificação. Abaixo, o país.")}
      ${cartoes([{ rotulo: "Vínculos 2025", valor: int(t25), tipo: "of" }, { rotulo: "Vínculos 2015", valor: int(t15), tipo: "of" }, V && { rotulo: "HHI", valor: nf(V.hhi_brasil, 3), sub: `município mediano ${nf(V.hhi_mediana, 3)}`, tipo: "ca" }, S && { rotulo: "Crescimento 2015–2025", valor: pctS(S.r), tipo: "ca" }])}
      <p class="k-graf-t">Vínculos por setor, 2025</p>${barras(mun.secs.map((s, i) => ({ s, v: mun.nat2025[i] })).filter((x) => x.v > 1000).sort((a, b) => b.v - a.v).map((x) => ({ nome: R.secoes[x.s].curto, v: x.v, texto: `${int(x.v)} <small>${pct(x.v / t25)}</small>` })), { numeradas: false })}`;
  }

  function umMunicipio(host, g, mun, model) {
    const m = model.byGeoid.get(g), col = (k) => (m ? model.value(m, k) : null);
    const [a25, a15] = mun.mun[g] || [mun.secs.map(() => 0), mun.secs.map(() => 0)];
    const e25 = soma(a25), e15 = soma(a15), t25 = soma(mun.nat2025), t15 = mun.nat2015 ? soma(mun.nat2015) : 0;
    const items = mun.secs.map((s, k) => ({ s, a: a25[k], b: a15[k],
      ql25: e25 && mun.nat2025[k] ? (a25[k] / e25) / (mun.nat2025[k] / t25) : null, ql15: e15 && mun.nat2015?.[k] ? (a15[k] / e15) / (mun.nat2015[k] / t15) : null })).filter((x) => x.a || x.b);
    items.sort((x, y) => (y.ql25 ?? 0) - (x.ql25 ?? 0));
    const ss = [["Variação observada", col("ss_variacao"), "emprego 2025 − emprego 2015"], ["= Nacional", col("ss_nacional"), "quanto teria variado crescendo como o Brasil"],
      ["+ Estrutural", col("ss_estrutural"), "ganho/perda por ter em 2015 setores que cresceram mais/menos no país"], ["+ Diferencial", col("ss_diferencial"), "quanto os setores locais foram melhor/pior que os mesmos setores no Brasil"]];
    const min = R.parametros.min_emp, fora = new Set(R.parametros.fora_especializacao);
    host.innerHTML = `<h3 class="k-nome">${esc(muniName(g))}</h3>
      ${cartoes([{ rotulo: "Vínculos 2025", valor: int(e25), tipo: "of" }, { rotulo: "Vínculos 2015", valor: int(e15), tipo: "of" }, { rotulo: "HHI", valor: nf(col("hhi_emprego_2025"), 3), tipo: "ca" }, { rotulo: "Entropia relativa", valor: nf(col("entropia_emprego_2025"), 3), tipo: "ca" }])}
      ${paragrafo(`<b>Especialização 2025:</b> ${esc(col("especializacoes_top3_2025") || `nenhum setor com QL > 1 e ao menos ${min} vínculos`)}.
        ${col("especializacao_principal_2015") ? `Em 2015 o setor principal era <b>${esc(col("especializacao_principal_2015"))}</b>.` : ""}`)}
      ${secao(`Shift-share do emprego formal 2015→2025 ${CALC}`, `${["5101837", "5107925", "5106240"].includes(g) ? `<p class="k-aviso">Valores da área comparável Sorriso + Nova Ubiratã + Boa Esperança do Norte (MT), município instalado em 2025.</p>` : ""}
        ${ss[0][1] == null ? nota("Sem os dois anos para comparar.") : barras(ss.map(([nome, v, t]) => ({ nome, sub: t, v, texto: sgn(v), cor: v < 0 ? "#e76624" : "#338ced" })), { numeradas: false })}${ss[3][1] != null ? origemDoDiferencial(items, ss[3][1]) : ""}`)}
      ${secao(`Quociente locacional por setor ${CALC}`, `${nota(`QL = (emprego do setor no município ÷ emprego do município) ÷ (emprego do setor no Brasil ÷ emprego do Brasil).
        Linhas esmaecidas: menos de ${min} vínculos (QL alto com poucos empregos diz pouco).`)}
        ${tabela(["Seção", { t: "Vínculos 2025", n: 1 }, { t: "QL 2025", n: 1 }, { t: "Vínculos 2015", n: 1 }, { t: "QL 2015", n: 1 }], items.map((x) => { const forte = x.ql25 > 1 && x.a >= min && !fora.has(x.s);
          return [[`${am(x.s)}${x.s} ${esc(R.secoes[x.s].curto)}`, int(x.a), forte ? `<b>${nf(x.ql25, 2)}</b>` : nf(x.ql25, 2), int(x.b), nf(x.ql15, 2)], { cls: x.a < min || fora.has(x.s) ? "fraca" : "" }]; }))}`)}`;
  }

  /** Que setores formam o efeito diferencial, e a ressalva quando a administração pública responde por boa parte. */
  function origemDoDiferencial(items, total) {
    const r = R.shiftshare?.e_setor;
    if (!r) return "";
    const l = items.map((x) => ({ ...x, d: r[x.s]?.[0] ? x.a - x.b * (r[x.s][1] / r[x.s][0]) : 0 })).sort((a, b) => Math.abs(b.d) - Math.abs(a.d));
    const adm = l.find((x) => x.s === "O"), pesa = adm && Math.abs(adm.d) >= 100 && adm.d * total > 0 && Math.abs(adm.d) >= Math.abs(total) * 0.4;
    return `<h4 class="k-h4">Setores que mais pesam no diferencial</h4>${barras(l.slice(0, 5).filter((x) => Math.abs(x.d) >= 1).map((x) => ({ nome: R.secoes[x.s].curto, sub: `${int(x.b)} → ${int(x.a)} vínculos`, v: x.d, texto: sgn(x.d), cor: x.d < 0 ? "#e76624" : "#338ced" })), { numeradas: false })}
      ${pesa ? `<p class="k-aviso"><b>Leia com cuidado.</b> Dos ${sgn(total)} vínculos do diferencial, ${int(Math.abs(adm.d))} vêm da administração pública, que passou de ${int(adm.b)} para ${int(adm.a)} vínculos entre 2015 e 2025.
        Pode ser mudança no registro desses vínculos na RAIS, e não emprego novo: é uma hipótese, não verificada aqui.</p>` : ""}`;
  }

  // Shift-share -------------------------------------------------------------------------------------------------
  function renderShift(body) {
    const S = R.shiftshare;
    if (!S) { body.innerHTML = vazio("Sem shift-share neste build"); return; }
    const T = S.totais, uf = M.info()?.uf;
    const c = (v) => `<span class="${cor(v)}">${sgn(v)}</span>`;
    const tbl = (obj, label) => tabela([label, { t: "2015", n: 1 }, { t: "2025", n: 1 }, { t: "Nacional", n: 1, dica: "Efeito nacional" }, { t: "Estrutural", n: 1, dica: "Efeito estrutural" }, { t: "Diferencial", n: 1, dica: "Efeito diferencial" }],
      Object.entries(obj).sort((a, b) => b[1].e1 - a[1].e1).map(([k, v]) => [[esc(k), int(v.e0), int(v.e1), sgn(v.nac), c(v.est), c(v.dif)], { cls: k === uf ? "on" : "" }]));
    const lst = (arr, rel) => tabela(["Município", { t: rel ? "% do emprego de 2015" : "Vínculos", n: 1 }], arr.map(([g, n, , x, y]) => [R.nomes[g] ? muniLink(g) : esc(n), rel ? `<span class="${cor(x)}">${pctS(x)}</span>` : c(y)]));
    body.innerHTML = `${paragrafo(`<b>Shift-share</b> (Dunn 1960) ${CALC}: divide a variação do emprego formal de cada lugar entre 31/12/2015 e 31/12/2025 em três partes
        que somam exatamente a variação: <b>nacional</b> (crescer no ritmo do Brasil, r = ${pct(S.r)}), <b>estrutural</b> (ter mais emprego em
        setores que cresceram mais no país) e <b>diferencial</b> (os setores locais crescerem mais ou menos que os mesmos setores no Brasil).`)}
      ${nota(`É uma conta contábil: descreve, não explica causas. Brasil: ${sgn(T.variacao)} = ${sgn(T.nacional)} + ${int(T.estrutural)} + ${int(T.diferencial)}
        (no país inteiro estrutural e diferencial somam zero).`)}
      <p class="k-aviso">O efeito diferencial pode misturar emprego novo com mudança na forma de registrar o vínculo na RAIS, sobretudo na administração pública. Em Cuiabá, por exemplo, ela responde pela maior parte. Essa explicação é uma hipótese, não verificada aqui.</p>
      ${lentes(app, [["ss_variacao_2015_2025", "Variação"], ["ss_estrutural_2015_2025", "Estrutural"], ["ss_diferencial_2015_2025", "Diferencial"]])}
      ${secao(`Crescimento de cada setor no Brasil, 2015–2025 ${OFICIAL}`, `${tabela(["Seção", { t: "2015", n: 1 }, { t: "2025", n: 1 }, { t: "Crescimento", n: 1 }],
        Object.entries(S.r_setor).sort((a, b) => b[1] - a[1]).map(([s, r]) => [`${am(s)}${s} ${esc(R.secoes[s].curto)}`, int(S.e_setor[s][0]), int(S.e_setor[s][1]), `<span class="${r < S.r ? "neg" : "pos"}">${pctS(r)}</span>`]))}
        ${nota(`Verde/vermelho: acima/abaixo do crescimento total (${pct(S.r)}); é isso que gera o efeito estrutural.`)}`)}
      ${secao("Por grande região", tbl(S.por_regiao, "Região"))}${secao("Por UF", tbl(S.por_uf, "UF"))}
      ${secao("Maiores efeitos diferenciais", lst(S.top_dif))}${secao("Menores efeitos diferenciais", lst(S.bottom_dif))}
      ${secao("Maiores e menores em relação ao tamanho", `${nota(`Só municípios com ao menos ${int(S.min_rank)} vínculos em 2015.`)}${lst(S.top_dif_rel, true)}${lst(S.bottom_dif_rel, true)}`)}`;
  }

  // Desigualdade ------------------------------------------------------------------------------------------------
  function renderDesig(body) {
    const D = R.desigualdade;
    if (!D) { body.innerHTML = vazio("Sem série do PIB neste build"); return; }
    const n = D.anos.length - 1, uf = M.info()?.uf;
    const f3 = (v) => nf(v, 3);
    body.innerHTML = `${paragrafo(`Desigualdade do <b>PIB per capita entre os municípios</b>, ${D.anos[0]}–${D.anos[n]} ${CALC}, sobre o PIB dos Municípios
        ${OFICIAL} (IBGE). Cada município pesa pela sua população. Mede onde a produção acontece, não a renda das famílias
        (que é medida por pesquisas domiciliares, como a PNAD).`)}
      ${secao("Gini e Theil T", `<div class="g1"></div>${nota(`<b>Gini</b>: 0 = todos os municípios com o mesmo PIB per capita; 1 = toda a produção num só. <b>Theil T</b>: 0 = igualdade;
        quanto maior, mais desigual (não tem teto fixo). O Gini “sem peso” trata cada município igual, do menor ao maior.`)}`)}
      ${secao("Theil T: entre UFs × dentro das UFs", `<div class="g2"></div>${nota(`O Theil se divide exatamente em duas partes (Theil 1967): <b>entre</b> grupos (a desigualdade que sobraria se todo município
        tivesse o PIB per capita médio da sua UF) e <b>dentro</b> dos grupos (a desigualdade entre municípios de uma mesma UF).
        Em ${D.anos[n]}, ${pct(D.entre_uf[n] / D.theil_t[n], 0)} do Theil T é entre UFs e ${pct(D.entre_regiao[n] / D.theil_t[n], 0)} entre as cinco
        grandes regiões; em ${D.anos[0]} eram ${pct(D.entre_uf[0] / D.theil_t[0], 0)} e ${pct(D.entre_regiao[0] / D.theil_t[0], 0)}.`)}
        ${detalhes("Tabela anual", tabela(["Ano", ...["Municípios", "Gini", "Gini sem peso", "Theil T", "Entre UFs", "Dentro UFs", "Entre regiões", "P90/P10"].map((t) => ({ t, n: 1 }))],
          D.anos.map((a, i) => [a, int(D.municipios[i]), f3(D.gini[i]), f3(D.gini_simples[i]), f3(D.theil_t[i]), f3(D.entre_uf[i]), f3(D.dentro_uf[i]), f3(D.entre_regiao[i]), nf(D.p90_p10[i], 1)]), { alta: true }))}`)}
      ${secao(`Desigualdade dentro de cada UF, ${D.ultimo_ano}`, `${nota("Parcela no “dentro” = (PIB da UF ÷ PIB do Brasil) × Theil da UF; a soma das parcelas é o componente “dentro das UFs”.")}
        ${tabela(["UF", ...["Municípios", "% do PIB", "PIB pc ÷ Brasil", "Gini", "Theil T", "Parcela"].map((t) => ({ t, n: 1 }))],
          Object.entries(D.ufs_ultimo_ano).sort((a, b) => b[1].parcela - a[1].parcela).map(([u, v]) => [[esc(u), int(v.n), pct(v.peso_pib), nf(v.pibpc_rel, 2), f3(v.gini), f3(v.theil), nf(v.parcela, 4)], { cls: u === uf ? "on" : "" }]))}`)}`;
    const op = { fmt: f3, eixo: (v) => nf(v, 2), tabela: false };
    noTempo(body.querySelector(".g1"), D.anos, [{ nome: "Gini", v: D.gini }, { nome: "Theil T", v: D.theil_t }, { nome: "Gini sem peso", v: D.gini_simples }], op);
    noTempo(body.querySelector(".g2"), D.anos, [{ nome: "Dentro das UFs", v: D.dentro_uf }, { nome: "Entre UFs", v: D.entre_uf }, { nome: "Entre regiões", v: D.entre_regiao }], { ...op, zero: true });
  }

  // Método ------------------------------------------------------------------------------------------------------
  function renderMetodo(body) {
    const V = Object.values(R.validacao || {});
    body.innerHTML = `${secao("Conferência da RAIS com os totais oficiais", `${tabela(["Ano", ...["Soma dos microdados", "Divulgado pelo MTE", "Diferença", "Sem município"].map((t) => ({ t, n: 1 }))],
        V.map((v) => [v.ano, int(v.microdados), `<a href="${esc(v.url_oficial)}" target="_blank" rel="noopener">${int(v.oficial)}</a>`, pctS(v.desvio, 3), int(v.sem_municipio)]))}
      ${V.filter((v) => v.uf_desvio_max).map((v) => nota(`${v.ano}: as 27 UFs conferidas com a tabela do MTE; maior diferença ${esc(v.uf_desvio_max[0])} (${pctS(v.uf_desvio_max[1], 3)}).`)).join("")}
      ${V.filter((v) => v.grupamentos).map((v) => nota(`${v.ano}, grandes setores (microdados × MTE): ${Object.entries(v.grupamentos).map(([k, [a, b]]) => `${esc(k)} ${pctS(a / b - 1, 2)}`).join("; ")}.`)).join("")}`)}
      ${secao("O que é cada coisa (em uma frase)", `<ul class="k-lista">
        <li><b>Quociente locacional</b> (Haddad 1989): peso do setor no emprego local ÷ peso dele no Brasil. QL &gt; 1 = o município concentra mais esse setor que o país.</li>
        <li><b>Shift-share</b> (Dunn 1960): divide a variação do emprego em nacional + estrutural + diferencial. As três somam a variação observada.</li>
        <li><b>HHI</b> (Hirschman-Herfindahl): soma dos quadrados das participações dos setores; alto = emprego concentrado.</li>
        <li><b>Entropia</b> (Shannon): −Σ s·ln(s) ÷ ln(21); perto de 1 = emprego bem repartido entre setores.</li>
        <li><b>Gini</b>: área entre a curva de Lorenz e a reta de igualdade; 0 a 1.</li>
        <li><b>Theil T</b> (Theil 1967): Σ (parcela do PIB) × ln(parcela do PIB ÷ parcela da população); divide-se em “entre” e “dentro” de grupos.</li></ul>`)}
      ${secao("Limitações", nota(`A RAIS cobre só o emprego formal (fica de fora a informalidade, perto de 4 em cada 10 ocupados) e registra o vínculo no
        município do estabelecimento declarante; entre 2015 e 2025 a declaração migrou para o eSocial. O PIB per capita mede produção, não renda
        das pessoas. Tudo aqui é descritivo: nenhum número é previsão ou estimativa de modelo. Fórmulas com exemplos numéricos, fontes e
        referências: ${metodologia("regional", "docs/metodologia/regional.md")}.`))}`;
  }

  app.regional = { open: (t) => p.abrir(t), close: () => p.fechar(), muni: (g) => { M.set(g, { voar: true }); return p.abrir("municipio"); } };
}
