// Abas "A reforma" (explicação factual da EC 132/2023 e da LC 214/2025, com fontes oficiais) e "Sobre os dados".
// Nada aqui é estimativa: os números do Brasil são somas e contagens dos valores declarados em data/receitas.json.
import { esc } from "../dados/model.js";
import { rowOf, rsMi } from "./muni.js";

const EC132 = "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm";
const LC214 = "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm";
const LC227 = "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp227.htm";
const SENADO = "https://www12.senado.leg.br/noticias/materias/2024/12/16/novos-tributos-comecam-a-ser-testados-em-2026-e-transicao-vai-ate-2033";
const FAZENDA = "https://www.gov.br/fazenda/pt-br/acesso-a-informacao/acoes-e-programas/reforma-tributaria";

const a = (href, txt) => `<a href="${href}" target="_blank" rel="noopener">${txt}</a>`;

const CRONO = [
  ["2026", "Ano de teste: notas fiscais destacam CBS de 0,9% e IBS de 0,1%. ISS e ICMS seguem iguais.", "ADCT art. 125"],
  ["2027", "CBS passa a ser cobrada e o Imposto Seletivo começa; PIS e Cofins são extintos e o IPI vai a zero (exceto Zona Franca de Manaus). IBS ainda simbólico: 0,05% estadual + 0,05% municipal (também em 2028).", "ADCT arts. 126 e 127"],
  ["2029", "Começa a troca: alíquotas do ICMS e do ISS caem a 9/10 das atuais; o IBS sobe para compensar.", "ADCT art. 128"],
  ["2030", "ICMS e ISS a 8/10.", "ADCT art. 128"],
  ["2031", "ICMS e ISS a 7/10.", "ADCT art. 128"],
  ["2032", "ICMS e ISS a 6/10.", "ADCT art. 128"],
  ["2033", "ICMS e ISS são extintos. Ficam CBS (federal), IBS (estados e municípios) e Imposto Seletivo.", "ADCT art. 129"],
];

function brasil(data) {
  let n = 0, n30 = 0, n10 = 0, issMaior = 0;
  const T = data.totais_brasil;
  for (const g of Object.keys(data.municipios)) {
    const r = rowOf(data, g);
    const s = (r.iss + r.icms) / r.total;
    n++;
    if (s >= 0.3) n30++;
    if (s < 0.1) n10++;
    if (r.iss > r.icms) issMaior++;
  }
  return { n, n30, n10, issMaior, T };
}

export function renderReforma(el, ctx) {
  const { data } = ctx;
  const b = brasil(data);
  const pt = (x) => `${(x * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
  const m = ctx.muni ? rowOf(data, ctx.muni.geoid) : null;
  el.innerHTML = `<div class="rc-text">
    <section class="cp-section dd-sec"><h3>O que muda, em uma frase</h3>
      <p class="dd-p">A reforma tributária do consumo troca cinco tributos (PIS, Cofins, IPI, ICMS e ISS) por um <b>IVA dual</b>:
        a <b>CBS</b> (Contribuição sobre Bens e Serviços, da União) e o <b>IBS</b> (Imposto sobre Bens e Serviços, de competência
        compartilhada entre estados, DF e municípios), mais um <b>Imposto Seletivo</b> sobre bens prejudiciais à saúde ou ao meio ambiente.</p>
      <p class="dd-p">Para as prefeituras, a mudança central é que o <b>ISS</b> (imposto municipal) e o <b>ICMS</b> (estadual, do qual
        25% vai aos municípios como cota-parte) deixam de existir em 2033. Os dois passam a ser substituídos pelo IBS.</p>
    </section>
    <section class="cp-section dd-sec"><h3>Cronograma (EC 132/2023, ADCT)</h3>
      <ol class="rc-crono">${CRONO.map(([y, t, ref]) => `<li><b>${y}</b><span>${esc(t)} <small class="muted">${ref}</small></span></li>`).join("")}</ol>
      <p class="rc-note">A distribuição do IBS entre estados e municípios também muda devagar: de 2029 a 2077, parte do imposto é
        repartida conforme a receita que cada ente tinha antes da reforma, e o restante pelo destino (onde o bem ou serviço é consumido)
        (ADCT art. 131). A cota-parte que hoje vem do ICMS passa a vir do IBS estadual: 25% dele vai aos municípios, repartidos
        80% pela população, 10% por indicadores de educação, 5% por indicadores ambientais e 5% em partes iguais (CF art. 158, IV, “b”, e § 2º).</p>
    </section>
    <section class="cp-section dd-sec"><h3>Quanto isso pesa hoje nas prefeituras</h3>
      <p class="dd-p">Somando as ${b.n.toLocaleString("pt-BR")} prefeituras com DCA (${esc(data.vintage)}; ${Object.entries(data.anos).filter(([y]) => +y !== data.ano).map(([y, n]) => `${n} com a de ${y}`).join(", ") || "todas do mesmo ano"}), o ISS foi ${rsMi(b.T.iss)} e a cota-parte do ICMS
        ${rsMi(b.T.icms)} (líquida do Fundeb), de uma receita corrente líquida total de ${rsMi(b.T.total)}: juntos,
        <b>${pt((b.T.iss + b.T.icms) / b.T.total)}</b> do total.</p>
      <ul class="rc-list">
        <li>${b.n30.toLocaleString("pt-BR")} prefeituras (${pt(b.n30 / b.n)}) têm 30% ou mais da receita vindo de ISS + ICMS;</li>
        <li>${b.n10.toLocaleString("pt-BR")} (${pt(b.n10 / b.n)}) têm menos de 10%: dependem sobretudo de FPM, SUS e Fundeb;</li>
        <li>em ${b.issMaior.toLocaleString("pt-BR")} (${pt(b.issMaior / b.n)}) o ISS arrecadado é maior que a cota-parte do ICMS recebida.</li>
      </ul>
      ${m ? `<p class="dd-p">Em <b>${esc(ctx.muni.name)}</b>: ${pt((m.iss + m.icms) / m.total)} da receita corrente (${rsMi(m.iss + m.icms)}).</p>` : ""}
      <p class="dd-p muted">São números do peso atual. Este projeto não calcula quanto cada município vai ganhar ou perder com a reforma:
        isso depende das alíquotas que cada ente vai fixar, da transição do art. 131 e do consumo em cada lugar.</p>
      <button class="dd-chip" data-lens="receita_iss_icms_pct">Ver no mapa: ISS + ICMS na receita</button>
    </section>
    <section class="cp-section dd-sec"><h3>Fontes oficiais</h3>
      <ul class="rc-list rc-fontes">
        <li>${a(EC132, "Emenda Constitucional nº 132, de 20/12/2023")} (Planalto): cria IBS, CBS e Imposto Seletivo; cronograma nos arts. 125 a 133 do ADCT.</li>
        <li>${a(LC214, "Lei Complementar nº 214, de 16/01/2025")} (Planalto): institui e regulamenta o IBS, a CBS e o Imposto Seletivo.</li>
        <li>${a(LC227, "Lei Complementar nº 227, de 13/01/2026")} (Planalto): cria o Comitê Gestor do IBS.</li>
        <li>${a(FAZENDA, "Ministério da Fazenda: página da reforma tributária")}.</li>
        <li>${a(SENADO, "Agência Senado (16/12/2024): novos tributos começam a ser testados em 2026 e transição vai até 2033")}.</li>
        <li>Receitas municipais: ${a("https://siconfi.tesouro.gov.br/", "SICONFI / Tesouro Nacional")}, DCA Anexo I-C.</li>
      </ul>
    </section></div>`;
  el.querySelectorAll("[data-lens]").forEach((x) => (x.onclick = () => ctx.showLens(x.dataset.lens)));
}

export function renderSobre(el, ctx) {
  const { data } = ctx;
  const anos = Object.entries(data.anos).map(([y, n]) => `${n.toLocaleString("pt-BR")} com DCA ${y}`).join(", ");
  el.innerHTML = `<div class="rc-text">
    <section class="cp-section dd-sec"><h3>De onde vêm os números</h3>
      <p class="dd-p">Toda prefeitura entrega ao Tesouro Nacional a <b>Declaração de Contas Anuais (DCA)</b>. O Anexo I-C lista as receitas
        realizadas por natureza (IPTU, ISS, FPM…). Coletamos o anexo de cada uma pela API de dados abertos do SICONFI: ${anos}.
        Onde a prefeitura não entregou a de ${data.ano}, usamos a do ano anterior (marcado no painel). Sem nenhuma das duas, o município
        fica sem dado — nada é estimado.</p>
      <p class="dd-p"><b>Receita corrente líquida</b> = receitas correntes brutas menos as deduções (os 20% de FPM, ICMS, IPVA… retidos para
        o Fundeb e as restituições). Cada fonte é mostrada líquida das suas deduções, então as fontes somam a receita corrente líquida.
        “Outras” é a diferença entre o total e as fontes listadas.</p>
      <p class="dd-p"><b>Por habitante</b>: dividido pela população estimada pelo IBGE em 1º de julho do mesmo ano (SIDRA, tabela 6579).</p>
      <p class="dd-p"><b>Medianas</b>: o valor do meio quando os municípios do grupo são ordenados. Usamos mediana, e não média, porque
        poucas capitais e cidades muito ricas puxariam a média para cima. Grupos: a UF, o porte populacional (7 faixas) e o Brasil.</p>
      <p class="dd-p"><b>Limitações</b>: são valores declarados pelas prefeituras, que às vezes classificam receitas de forma diferente;
        a análise é só descritiva (não há modelo, previsão nem simulação da reforma).</p>
      <p class="dd-p">Metodologia completa: ${a(data.metodologia, "docs/metodologia/receitas.md")}.</p>
    </section></div>`;
}
