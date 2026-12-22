// Gráficos do painel de conjuntura: junta as séries de um gráfico (mesma frequência) num eixo de datas e desenha com o
// gráfico de tempo do kit (linha, ou colunas com o sinal pela cor), com legenda, leitura por ponto e tabela.
import { noTempo } from "../kit/graficos.js";
import { fmtVal, fmtData } from "./fmt.js";

/** renderChart(host, {grafico, series: [serie], desde}) — desde: primeira data visível (seletor de período). */
export function renderChart(host, { grafico, series, desde }) {
  const datas = [...new Set(series.flatMap((s) => s.datas))].sort().filter((d) => !desde || d >= desde);
  const ref = series[0], rot = new Map(ref.rotulos ? ref.datas.map((d, i) => [d, ref.rotulos[i]]) : []);
  const linhas = series.map((s) => { const m = new Map(s.datas.map((d, i) => [d, s.valores[i]])); return { nome: s.nome, v: datas.map((d) => m.get(d) ?? null) }; });
  const vs = linhas.flatMap((l) => l.v).filter((v) => v != null), esp = Math.max(...vs) - Math.min(...vs), curto = datas.length <= 14;
  noTempo(host, datas, linhas, {
    tipo: grafico.tipo === "barra" ? "colunas" : "linha",
    fmt: (v) => fmtVal(v, ref.unidade, ref.decimais ?? 2),
    eixo: (t) => fmtVal(t, ref.unidade, Math.abs(t) >= 1000 ? 0 : esp < 2 ? 2 : esp < 20 ? 1 : 0, true),
    rotX: (d) => (curto ? fmtData(d, ref, true) : /-01$|T1$/.test(d) ? d.slice(0, 4) : null),
    dicaX: (d) => rot.get(d) || fmtData(d, ref),
  });
}
