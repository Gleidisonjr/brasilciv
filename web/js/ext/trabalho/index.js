// Painel "Trabalho": mercado de trabalho formal (RAIS 2025) e informalidade (PNAD Contínua) do Brasil e de cada UF.
// Análise só descritiva: médias, medianas e razões de médias, por sexo, cor/raça, subsetor IBGE e escolaridade.
// Dados: data/trabalho.json (pipeline_br/trabalho_br.py). Metodologia: docs/metodologia/trabalho.md.
// Selecionar um estado no mapa troca o recorte do painel para ele.
import { criarPainel, carregarDados, injetarCss, metodologia, esc, int, pct, pctv, brl, num, secao, tabela, cartao, cartoes, nota, controles, escolha, vazio, ligar, lentes, faisca, OFICIAL } from "../kit/index.js";

const rz = (v) => num(v, 2);
// Fundo da razão: abaixo de 1 o grupo comparado ganha menos (laranja), acima ganha mais (azul); mais forte com a distância.
const rzCel = (v) => {
  if (v == null) return "–";
  const d = Math.min(1, Math.abs(1 - v) / 0.4);
  return `<span class="tb-rz" style="background:rgba(${v < 1 ? "231,102,36" : "51,140,237"},${(0.12 + 0.45 * d).toFixed(2)})">${rz(v)}</span>`;
};
const LENTES = [["rais_rem_media_2025", "Média"], ["rais_rem_mediana_2025", "Mediana"], ["rais_razao_mulheres_homens", "Mulheres ÷ homens"],
  ["rais_razao_negros_brancos", "Negros ÷ brancos"], ["rais_part_feminina", "% mulheres"], ["rais_pct_superior", "% superior"],
  ["pnad_informalidade_uf", "Informalidade (UF)"], ["censo_nao_contrib_prev", "Sem previdência (Censo)"]];

export function install(app) {
  injetarCss(new URL("../../../css/trabalho.css", import.meta.url).href);
  const M = app.municipio;
  let data = null, model = null, geo = M.info()?.uf || "BR"; // geo: BR ou UF. O município atual leva o recorte para a UF dele.
  const nomeUf = (u) => app.w.raw.states.find((s) => s.abbr === u)?.name || u;

  const p = criarPainel(app, {
    id: "trabalho", botao: "btn-trabalho", icone: "i-construction", rotulo: "Trabalho", grupo: "economia", municipal: true, largura: 540,
    dica: "Mercado de trabalho: salários por sexo e cor/raça, setores, escolaridade e informalidade (RAIS 2025, PNAD)",
    titulo: "Mercado de trabalho", chave: "trabalho",
    abas: [["resumo", "Resumo"], ["setor", "Setor"], ["escolaridade", "Escolaridade"], ["informal", "Informalidade"], ["conferencia", "Conferência"]].map(([id, nome]) => ({ id, nome })),
    lerLink: (aba) => `${aba}.${geo}`,
    abrirLink: (v) => { const [t, g] = v.split("."); if (g) geo = g; return t; },
    carregar: async () => { [data, model] = await Promise.all([carregarDados(app, "trabalho"), M.modelo()]); },
    aoMunicipio: (m) => { geo = m ? m.uf : "BR"; },
    aoUf: (uf) => { if (!data?.rais?.uf?.[uf]) return false; geo = uf; p.redesenhar(); app.hash.update(); return true; },
    desenhar(el, aba) {
      const ufs = Object.keys(data.rais?.uf || data.pnad?.uf || {}).sort((a, b) => nomeUf(a).localeCompare(nomeUf(b), "pt-BR"));
      const html = { resumo, setor: () => tabelaDe("setor"), escolaridade: () => tabelaDe("escolaridade"), informal, conferencia }[aba]();
      el.innerHTML = `${aba === "conferencia" ? "" : `${aba === "resumo" ? municipio() : ""}${controles(escolha("geo", "Recorte", [["BR", "Brasil"], ...ufs.map((u) => [u, nomeUf(u)])], geo))}`}${html}${lentes(app, LENTES)}`;
      ligar(app, el, { escolhe: (_, v) => { geo = v; p.redesenhar(); app.hash.update(); } });
    },
    fontes: () => `<p>Emprego formal: ${esc(data.rais?.edicao || "RAIS")}, microdados do MTE agregados pelo projeto. Informalidade: PNAD Contínua, IBGE. Só estatística descritiva.</p>${data.rais?.base?.texto ? `<p>${esc(data.rais.base.texto)}</p>` : ""}<p>${metodologia("trabalho")}.</p>`,
  });
  app.on("lens", () => p.redesenhar());

  /** O que a RAIS e o Censo dizem do município atual (colunas de counties.json). */
  function municipio() {
    const m = M.get() && model.byGeoid.get(M.get());
    if (!m) return "";
    const v = (k) => model.value(m, k), emp = v("vinculos_rais_2025") ?? v("formal_jobs");
    return `<h3 class="k-nome">${esc(m.name)} <small>${esc(m.uf)}</small></h3>${cartoes([
      { rotulo: "Vínculos formais", valor: int(emp), sub: "31/12/2025, RAIS", tipo: "of" }, { rotulo: "Remuneração média", valor: brl(v("rais_rem_media_2025")), tipo: "ca" }, { rotulo: "Remuneração mediana", valor: brl(v("rais_rem_mediana_2025")), tipo: "ca" },
      { rotulo: "Mulheres ÷ homens", valor: rz(v("rais_razao_mulheres_homens")), sub: "razão das médias", tipo: "ca" }, { rotulo: "Negros ÷ brancos", valor: rz(v("rais_razao_negros_brancos")), sub: "razão das médias", tipo: "ca" },
      { rotulo: "Sem previdência", valor: pct(v("censo_nao_contrib_prev")), sub: "dos ocupados, Censo 2022", tipo: "ca" }])}<h3 class="k-h3">O estado e o país</h3>`;
  }
  const recorte = () => (geo === "BR" ? data.rais?.brasil : data.rais?.uf?.[geo]);

  function resumo() {
    const r = recorte();
    if (!r) return vazio("Sem dados da RAIS para este recorte");
    const raz = (a, b) => (a && b ? a / b : null);
    return `${cartoes([{ rotulo: "Vínculos ativos em 31/12", valor: int(r.vinculos) }, { rotulo: "Remuneração média", valor: brl(r.media) }, { rotulo: "Remuneração mediana", valor: brl(r.mediana) }, { rotulo: "Mulheres nos vínculos", valor: pct(r.part_fem) }])}
      ${tabela(["", { t: "Média", n: 1 }, { t: "Mediana", n: 1 }, { t: "Razão das médias", n: 1 }], [
        ["Homens", brl(r.media_h), brl(r.mediana_h), "1,00"], ["Mulheres", brl(r.media_m), brl(r.mediana_m), rzCel(r.razao_mh)],
        [["Brancos", brl(r.media_b), brl(r.mediana_b), "1,00"], { cls: "sep" }], ["Negros (pretos + pardos)", brl(r.media_n), brl(r.mediana_n), rzCel(r.razao_nb)]])}
      ${nota(`Razão das medianas: mulheres/homens ${rz(raz(r.mediana_m, r.mediana_h))}, negros/brancos
        ${rz(raz(r.mediana_n, r.mediana_b))}. Diferença <b>bruta</b>: compara médias de grupos que diferem em setor,
        escolaridade, jornada e ocupação; as abas Setor e Escolaridade mostram a mesma razão dentro de cada grupo.`)}${data.rais?.base?.texto ? nota(esc(data.rais.base.texto)) : ""}`;
  }

  function tabelaDe(kind) {
    const rows = (data.rais?.[kind] || []).map((l) => ({ l, r: geo === "BR" ? l.brasil : l.uf?.[geo] })).filter((x) => x.r && x.r.vinculos > 0);
    if (!rows.length) return vazio("Sem dados da RAIS para este recorte");
    if (kind === "setor") rows.sort((a, b) => b.r.vinculos - a.r.vinculos);
    return `${tabela([kind === "setor" ? "Subsetor IBGE" : "Escolaridade", { t: "Vínculos", n: 1 }, { t: "% mulheres", n: 1 }, { t: "Média homens", n: 1 }, { t: "Média mulheres", n: 1 },
      { t: "M/H", n: 1, dica: "Média das mulheres ÷ média dos homens" }, { t: "N/B", n: 1, dica: "Média de negros ÷ média de brancos" }],
      rows.map(({ l, r }) => [esc(l.nome), int(r.vinculos), pct(r.part_fem, 0), brl(r.media_h), brl(r.media_m), rzCel(r.razao_mh), rzCel(r.razao_nb)]))}
      ${nota(`M/H = média das mulheres ÷ média dos homens; N/B = média de negros ÷ média de brancos, no mesmo
        ${kind === "setor" ? "subsetor" : "nível de escolaridade"}. Células com menos de ${data.min_n} vínculos em algum
        grupo ficam vazias (–). Ainda é comparação de médias: dentro de um setor seguem misturadas ocupações e jornadas.`)}`;
  }

  function informal() {
    const q = data.pnad, r = q && (geo === "BR" ? q.brasil : q.uf?.[geo]);
    if (!r) return vazio("Sem dados da PNAD para este recorte");
    const cats = (o, cls) => Object.entries(o || {}).map(([k, v], i) => [[esc(k), pctv(v)], { cls: cls && !i ? "sep" : "" }]);
    return `<div class="k-kpis">${cartao({ rotulo: "Taxa de informalidade", valor: pctv(r.ultimo), sub: esc(q.ultimo) })}${cartao({ rotulo: "Média dos trimestres de 2026", valor: pctv(r.media_2026) })}
        <div class="k-kpi"><span class="k-kpi-r">${esc(q.trimestres[0])} a ${esc(q.ultimo)}</span>${faisca(r.serie, { rotulo: `Informalidade, ${q.trimestres[0]} a ${q.ultimo}` })}</div></div>
      ${tabela([esc(q.ultimo), { t: "Informalidade", n: 1 }], [...cats(r.por_sexo), ...cats(r.por_raca, true)])}${censo()}
      ${nota(`Dado ${OFICIAL} do IBGE (PNAD Contínua, tabelas SIDRA 8529, 4093 e 6402): parcela dos ocupados sem
        carteira assinada, sem CNPJ ou trabalhando como auxiliar familiar. É pesquisa amostral: há margem de erro e não
        existe valor por município. A RAIS, ao contrário, só cobre o emprego formal.`)}`;
  }

  function censo() {
    const c = data.censo, r = c && (geo === "BR" ? c.brasil : c.uf?.[geo]);
    return r ? secao("Censo 2022", nota(`Tabela SIDRA 10264: <b>${pct(r.pct)}</b> dos ${int(r.ocupados)} ocupados não
      contribuíam para a previdência oficial no trabalho principal. Medida parecida, mas não igual, à informalidade da
      PNAD; tem valor por município (lente “Sem previdência”).`)) : "";
  }

  function conferencia() {
    const c = data.conferencia;
    if (!c) return vazio("Sem conferência neste build");
    const nome = { vinculos: "Vínculos ativos", media: "Média", media_h: "Média homens", media_m: "Média mulheres",
      vinc_h: "Vínculos homens", vinc_m: "Vínculos mulheres", mediana: "Mediana", mediana_h: "Mediana homens", mediana_m: "Mediana mulheres" };
    const f = (k, v) => (k.startsWith("vin") ? int(v) : brl(v));
    return `${tabela(["Indicador", { t: "Oficial (MTE)", n: 1 }, { t: "Calculado", n: 1 }, { t: "Desvio", n: 1 }], c.itens.map((i) => [nome[i.indicador] || esc(i.indicador), f(i.indicador, i.oficial), f(i.indicador, i.calculado), pct(i.desvio, 2)]))}
      ${nota(`Conferência dos microdados agregados pelo projeto com o <a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.fonte)}</a>
        (Brasil). Diferenças pequenas vêm de vínculos sem município e de arredondamentos.`)}`;
  }

  app.trabalho = { open: (t) => p.abrir(t), close: () => p.fechar() };
}
