// Painel "População": pirâmide etária (Brasil, UF ou município; Censo 2022 com o contorno de 2010), crescimento
// observado entre os censos, migração de data fixa (saldo das UFs, recém-chegados e origem de cada município) e
// benefícios do INSS 2025. Só dados oficiais e razões simples entre eles (docs/metodologia/demografia.md).
// Lê data/demografia.json (UFs e Brasil), data/demografia_piramides.json (sob demanda) e as colunas do counties.json.
// Camada opcional: os 15 maiores fluxos entre UFs como arcos entre as capitais (desligada por padrão).
// URL: #pop=<aba>.<BR|UF|geoid>
import { criarPainel, carregarDados, metodologia, esc, int, num as dec, pct, sinal as sgn, brlMi, brl as brl0, secao, tabela, cartao, nota, controles, escolha, vazio, esqueleto, erro, ligar, clicavel, lentes, piramide, barras } from "../kit/index.js";

const brl = (x) => (x == null || x < 1e6 ? brl0(x) : brlMi(x));

export function install(app) {
  const M = app.municipio;
  let doc = null, pir = null, model = null;
  // st.uf: "BR" ou a sigla. O município atual, quando há, é o recorte; escolher um estado o solta.
  const st = { flows: false, flowYear: "2022", ufSort: "saldo", uf: "BR", tab: "piramide" };
  const sel = () => M.get() || st.uf;

  const p = criarPainel(app, {
    id: "demografia", botao: "btn-demografia", icone: "people", rotulo: "População", grupo: "social", municipal: true,
    dica: "População: pirâmide etária, crescimento entre os censos, migração e benefícios do INSS",
    titulo: "População", chave: "pop",
    abas: [{ id: "piramide", nome: "Idade" }, { id: "migracao", nome: "Migração" }, { id: "inss", nome: "INSS" }],
    lerLink: (aba) => `${aba}.${sel()}`,
    abrirLink: (v) => { const [t, s] = v.split("."); if (/^\d{7}$/.test(s || "")) M.set(s, { origem: "link", voar: true }); else if (s) { st.uf = s; M.set(null); } return t; },
    carregar: async () => { [doc, model] = await Promise.all([carregarDados(app, "demografia"), M.modelo()]); },
    aoUf: (uf) => { escolheUf(uf); return true; },
    aoFechar: () => app.requestDraw(),
    desenhar(el, aba) {
      el.innerHTML = `${controles(escolha("uf", M.get() ? "Ver um estado no lugar do município" : "Recorte", [...(M.get() ? [["", "Escolher estado"]] : []), ["BR", "Brasil"], ...doc.ufs.map((u) => [u.uf, u.nome])], M.get() ? "" : st.uf))}
        ${{ piramide: tabIdade, migracao: tabMigracao, inss: tabInss }[aba]()}`;
      ligar(app, el, { escolhe: (k, v) => { if (k === "uf") { if (v) escolheUf(v); } else { st.flowYear = v; p.redesenhar(); app.requestDraw(); } }, ordena: (k) => { st.ufSort = k; p.redesenhar(); } });
      clicavel(el, "tr[data-uf]", (tr) => escolheUf(tr.dataset.uf));
      const cb = el.querySelector(".k-chave input");
      if (cb) cb.onchange = () => { st.flows = cb.checked; app.requestDraw(); };
    },
    fontes: (aba) => `<p>${aba === "inss" ? "Ministério da Previdência (benefícios emitidos por município, dados do INSS)." : "IBGE: Censos 2010 e 2022 e estimativa da população 2026."}</p><p>${metodologia("demografia")}.</p>`,
  });
  function escolheUf(uf) { st.uf = uf; if (M.get()) M.set(null, { origem: "painel" }); else p.redesenhar({ topo: true }); app.hash.update(); }
  const ufRow = (sig) => doc.ufs.find((u) => u.uf === sig);
  /** Linha de counties.json do município como objeto. */
  const muni = (g) => { const m = model.byGeoid.get(String(g)); return m && new Proxy({}, { get: (_, k) => model.value(m, k) }); };
  const kv = (rotulo, valor, tipo = "of", sub = "") => cartao({ rotulo, valor, sub, tipo });
  const ehMuni = () => !!M.get();

  function tabIdade() {
    let titulo, h22, m22, h10, m10, info;
    const isMun = ehMuni();
    if (isMun) {
      const m = muni(sel());
      if (!pir) {
        const vez = p.vez;
        carregarDados(app, "demografia_piramides").then((d) => { pir = d; }, (e) => { if (p.vez === vez && p.corpo) p.corpo.querySelector(".k-esq")?.insertAdjacentHTML("afterend", erro("As pirâmides dos municípios não carregaram.", e.message)); }).then(() => pir && p.vez === vez && p.redesenhar());
        return esqueleto("Carregando as pirâmides dos municípios…", 8);
      }
      const r = pir.mun[sel()];
      if (!r) return vazio("Sem pirâmide para este município", "O Censo 2022 não traz a idade da população dele (município instalado depois).");
      [h22, m22] = [r.slice(0, 21), r.slice(21, 42)];
      if (r.length >= 84) [h10, m10] = [r.slice(42, 63), r.slice(63, 84)];
      titulo = `${esc(m.name)} (${m.state})`;
      info = { pop2010: m.pop_censo2010, pop2022: m.pop_censo2022, pop2026: m.population, cresc: m.cresc_pop_2010_2022,
        env22: m.envelhecimento_2022, env10: m.envelhecimento_2010, dep22: m.dependencia_2022, dep10: m.dependencia_2010, idosos: m.idosos_65_2022 };
    } else {
      const u = sel() === "BR" ? null : ufRow(sel());
      const p = u ? { "2022": u.piramide2022, "2010": u.piramide2010 } : doc.brasil.piramide;
      [h22, m22] = p["2022"];
      if (p["2010"]) [h10, m10] = p["2010"];
      titulo = u ? esc(u.nome) : "Brasil";
      const b = doc.brasil;
      const tot22 = h22.reduce((a, c) => a + c, 0) + m22.reduce((a, c) => a + c, 0);
      const old = [...h22.slice(13), ...m22.slice(13)].reduce((a, c) => a + c, 0);
      info = u ? { pop2010: u.pop2010, pop2022: u.pop2022, pop2026: u.pop2026, cresc: u.cresc_2010_2022, env22: u.envelhecimento2022,
        env10: u.envelhecimento2010, dep22: u.dependencia2022, dep10: u.dependencia2010, idosos: old / tot22 }
        : { pop2010: b.pop2010, pop2022: b.pop2022, pop2026: b.pop2026, cresc: b.cresc_2010_2022, env22: b.ind2022.envelhecimento,
          env10: b.ind2010?.envelhecimento, dep22: b.ind2022.dependencia, dep10: b.ind2010?.dependencia, idosos: old / tot22 };
    }
    return `
      <h3 class="k-nome">${titulo} <small>Censo 2022, universo</small></h3>
      ${piramide(doc.brasil.piramide.grupos, h22, m22, h10, m10)}
      <div class="k-kpis">
        ${kv("População 2010", int(info.pop2010), "of", "Censo 2010")}
        ${kv("População 2022", int(info.pop2022), "of", "Censo 2022")}
        ${kv("Crescimento 2010–2022", info.cresc == null ? "–" : `${sgn(info.cresc * 100, (v) => `${dec(v, 2)}%`)} ao ano`, "ca", "taxa geométrica anual")}
        ${kv("Estimativa 2026", int(info.pop2026), "of", "IBGE; base ajustada, não comparar com o Censo")}
        ${kv("Índice de envelhecimento", `${dec(info.env22, 1)}`, "ca", `idosos 65+ por 100 jovens 0–14; em 2010: ${dec(info.env10, 1)}`)}
        ${kv("Razão de dependência", `${dec(info.dep22, 1)}`, "ca", `0–14 e 65+ por 100 de 15–64; em 2010: ${dec(info.dep10, 1)}`)}
        ${kv("Pessoas de 65+", pct(info.idosos), "ca", "da população em 2022")}
      </div>
      ${lentes(app, [["envelhecimento_2022", "Envelhecimento"], ["dependencia_2022", "Dependência"], ["cresc_pop_2010_2022", "Crescimento 2010–2022"]])}
      <p class="k-nota">A estimativa de 2026 parte da população de 2022 corrigida pelo IBGE para pessoas que o Censo não contou
        (pesquisa de pós-enumeração); por isso a diferença entre ela e o Censo não é crescimento. Barras: 2022; traços: 2010.</p>`;
  }

  function tabMigracao() {
    const isMun = ehMuni();
    let head = "";
    if (isMun) {
      const m = muni(sel());
      head = `<h3 class="k-nome">${esc(m.name)} (${m.state})</h3><div class="k-kpis">
        ${kv("Chegaram nos 5 anos antes do Censo 2022", int(m.imigrantes_2022), "of", "pessoas de 5 anos ou mais")}
        ${kv("Taxa de imigração 2022", pct(m.taxa_imigracao_2022), "ca", `da pop. de 5+ anos; em 2010: ${pct(m.taxa_imigracao_2010)}`)}
        ${kv("Vieram de outra UF", int(m.imigrantes_outra_uf_2022), "of")}
        ${kv("Vieram do exterior", int(m.imigrantes_exterior_2022), "of")}
        ${kv("Principal UF de origem", esc(m.origem_principal_2022 || "–"), "ca", "parcela entre os que vieram de outra UF")}
      </div><p class="k-nota">O Censo 2022 publica quem chegou a cada município, mas ainda não quem saiu; por isso não há saldo por município.</p>`;
    } else if (sel() !== "BR") {
      const u = ufRow(sel());
      const a = u.mig2022, b = u.mig2010;
      head = `<h3 class="k-nome">${esc(u.nome)}</h3><div class="k-kpis">
        ${kv("Chegaram de outras UFs", int(a.imigrantes), "of", `2010: ${int(b?.imigrantes)}`)}
        ${kv("Saíram para outras UFs", int(a.emigrantes), "ca", `soma da matriz origem × destino; em 2010: ${int(b?.emigrantes)}`)}
        ${kv("Saldo", sgn(a.saldo), "ca", `2010: ${sgn(b?.saldo)}`)}
        ${kv("Taxa líquida", `${sgn(a.taxa_liquida, (v) => dec(v, 1))} por mil`, "ca", `por mil hab. de 5+ anos; em 2010: ${sgn(b?.taxa_liquida, (v) => dec(v, 1))}`)}
        ${kv("Vieram do exterior", int(a.do_exterior), "of")}
      </div>`;
    }
    const k = st.ufSort;
    const rows = [...doc.ufs].sort((p, q) => (q.mig2022?.[k] ?? 0) - (p.mig2022?.[k] ?? 0));
    const tbl = tabela(["UF", { t: "Chegaram", n: 1, ordena: "imigrantes" }, { t: "Saíram", n: 1, ordena: "emigrantes" }, { t: "Saldo", n: 1, ordena: "saldo" }, { t: "Por mil hab.", n: 1, ordena: "taxa_liquida", dica: "Taxa líquida: saldo por mil habitantes de 5 anos ou mais" }, { t: "Em 2010", n: 1 }],
      rows.map((u) => { const t = u.mig2022.taxa_liquida; return [[u.uf, int(u.mig2022.imigrantes), int(u.mig2022.emigrantes), sgn(u.mig2022.saldo), `<b class="${t < 0 ? "neg" : "pos"}">${sgn(t, (v) => dec(v, 1))}</b>`, sgn(u.mig2010?.taxa_liquida, (v) => dec(v, 1))], { cls: u.uf === sel() ? "on" : "", attrs: `data-uf="${u.uf}"` }]; }), { ordem: st.ufSort });
    const fl = doc.fluxos[st.flowYear] || [];
    return `${head}
      ${secao("Maiores fluxos entre estados", `<label class="k-chave"><input type="checkbox"${st.flows ? " checked" : ""}> Mostrar os 15 maiores no mapa</label>
        ${controles(escolha("ano", "Censo", [["2022", "2022"], ["2010", "2010"]], st.flowYear))}${barras(fl.slice(0, 5).map((f) => ({ nome: `${f.de} → ${f.para}`, v: f.pessoas, texto: `${int(f.pessoas)} pessoas` })))}`)}
      ${secao("Migração entre UFs, 5 anos antes do Censo 2022", tbl)}
      ${lentes(app, [["imigracao_2022", "Recém-chegados por município"]])}
      <p class="k-nota">Migração de data fixa: compara onde a pessoa (de 5 anos ou mais) morava 5 anos antes do Censo com onde mora
        na data do Censo. Saldo = chegaram − saíram; taxa líquida = saldo ÷ população de 5 anos ou mais × 1.000. Dados da amostra do Censo.</p>`;
  }

  function tabInss() {
    const isMun = ehMuni();
    let head;
    if (isMun) {
      const m = muni(sel());
      head = `<h3 class="k-nome">${esc(m.name)} (${m.state})</h3><div class="k-kpis">
        ${kv("Benefícios em dez/2025", int(m.inss_beneficios_dez2025), "of", `${int(m.inss_aposentadorias_dez2025)} aposentadorias, ${int(m.inss_bpc_dez2025)} assistenciais`)}
        ${kv("Por 100 habitantes", dec(m.inss_benef_100hab_2025, 1), "ca")}
        ${kv("Pago em 2025", brl(m.inss_valor_2025), "of")}
        ${kv("Por habitante", brl(m.inss_valor_hab_2025), "ca", "no ano de 2025")}
        ${kv("Em relação ao PIB", pct(m.inss_pct_pib), "ca", "pago em 2025 ÷ PIB 2023")}
      </div>`;
    } else {
      const x = sel() === "BR" ? doc.brasil.inss : ufRow(sel()).inss;
      head = `<h3 class="k-nome">${sel() === "BR" ? "Brasil" : esc(ufRow(sel()).nome)}</h3><div class="k-kpis">
        ${kv("Benefícios em dez/2025", int(x.beneficios_dez2025), "of")}
        ${kv("Por 100 habitantes", dec(x.por_100hab, 1), "ca")}
        ${kv("Pago em 2025", brl(x.valor_2025), "of")}
        ${kv("Por habitante", brl(x.valor_hab), "ca")}
        ${kv("Em relação ao PIB", pct(x.pct_pib), "ca", "pago em 2025 ÷ PIB 2023")}
      </div>`;
    }
    const rows = [...doc.ufs].sort((p, q) => q.inss.pct_pib - p.inss.pct_pib);
    return `${head}
      ${secao("UFs por peso do INSS na economia", tabela(["UF", { t: "Por 100 hab.", n: 1 }, { t: "R$/hab. no ano", n: 1 }, { t: "% do PIB", n: 1 }], rows.map((u) => [[u.uf, dec(u.inss.por_100hab, 1), int(u.inss.valor_hab), pct(u.inss.pct_pib)], { cls: u.uf === sel() ? "on" : "", attrs: `data-uf="${u.uf}"` }])))}
      ${lentes(app, [["inss_benef_hab_2025", "Benefícios por habitante"], ["inss_pct_pib", "INSS ÷ PIB"]])}
      <p class="k-nota">Fonte: Ministério da Previdência (benefícios emitidos por município, dados do INSS). Inclui aposentadorias,
        pensões, auxílios e benefícios assistenciais (BPC). O PIB municipal mais recente é o de 2023; como os anos são diferentes, a razão
        serve para comparar municípios, não como participação exata. A planilha municipal de 2026 ainda não foi publicada.</p>`;
  }

  // --- camada dos fluxos (arcos entre capitais) -----------------------------------------------------------------
  app.registerOverlay({
    id: "demografia-fluxos", z: 90, space: "world",
    draw(ctx, cam) {
      if (!p?.aberto || !st.flows || !doc) return;
      const g = app.w.grid;
      const fl = (doc.fluxos[st.flowYear] || []).slice(0, 15).filter((f) => f.cell_de != null && f.cell_para != null);
      if (!fl.length) return;
      const s = cam.scale, mx = fl[0].pessoas;
      ctx.lineCap = "round";
      for (const f of fl.slice().reverse()) {
        const x0 = g.cx(f.cell_de), y0 = g.cy(f.cell_de), x1 = g.cx(f.cell_para), y1 = g.cy(f.cell_para);
        const mxp = (x0 + x1) / 2, myp = (y0 + y1) / 2, dx = x1 - x0, dy = y1 - y0;
        const cx = mxp - dy * 0.22, cy = myp + dx * 0.22;
        const w = (1.5 + 5 * (f.pessoas / mx)) / s;
        ctx.strokeStyle = "rgba(10,8,4,.55)";
        ctx.lineWidth = w + 2 / s;
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.quadraticCurveTo(cx, cy, x1, y1); ctx.stroke();
        ctx.strokeStyle = "rgba(255,211,106,.9)";
        ctx.lineWidth = w;
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.quadraticCurveTo(cx, cy, x1, y1); ctx.stroke();
        // ponta no destino
        ctx.fillStyle = "#fff3c4";
        ctx.beginPath(); ctx.arc(x1, y1, (3 + w * s * 0.5) / s, 0, Math.PI * 2); ctx.fill();
      }
    },
  });

  app.demografia = { open: (t) => p.abrir(t || st.tab), close: () => p.fechar(), st };
}
