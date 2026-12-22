// Aba "Município": composição da receita corrente da prefeitura (barras empilhadas em R$ por habitante) ao lado das
// medianas da UF, do porte populacional e do Brasil, e uma tabela com cada fonte de receita.
// Todas as medianas são calculadas aqui, sobre os municípios de data/receitas.json com dado.
import { esc, int, pct as pctBase, brl as rs, brlMi as rsMi, mediana, cartao, secao, tabela, nota, paragrafo, vazio, lentes, ligar, legenda, etiqueta, NEUTRA } from "../kit/index.js";

// Fatias das barras (6, para a cor ser legível); a tabela mostra as 11 fontes.
export const SEGS = [
  { id: "iss", nome: "ISS", cor: "#338ced", parts: ["iss"] },
  { id: "icms", nome: "Cota-parte do ICMS", cor: "#e76624", parts: ["icms"] },
  { id: "propria", nome: "IPTU, ITBI, IR retido e taxas", cor: "#00a888", parts: ["iptu", "itbi", "irrf", "taxas"] },
  { id: "fpm", nome: "FPM", cor: "#d28e05", parts: ["fpm"] },
  { id: "vinc", nome: "SUS e Fundeb", cor: "#e24d8b", parts: ["sus", "fundeb"] },
  { id: "outras", nome: "Outras (IPVA, royalties, contribuições…)", cor: NEUTRA, parts: ["ipva", "outras"] },
];
const PORTE_MIN = [0, 5e3, 10e3, 20e3, 50e3, 100e3, 500e3];
export const porteOf = (pop) => PORTE_MIN.filter((x) => pop >= x).length - 1;

const pct = (x) => pctBase(x, x != null && x < 0.1 ? 1 : 0);

/** Linha de data/receitas.json → objeto {ano, pop, total, iptu, …}. */
export function rowOf(data, geoid) {
  const a = data.municipios[geoid];
  if (!a) return null;
  const o = {};
  data.colunas.forEach((c, i) => (o[c] = a[i]));
  return o;
}

// Índices por grupo (UF e porte), montados uma vez.
let cache = null;
function groups(data, model) {
  if (cache && cache.data === data) return cache;
  const all = [], uf = new Map(), porte = new Map();
  for (const g of Object.keys(data.municipios)) {
    const r = rowOf(data, g);
    const m = model.byGeoid.get(g);
    all.push(r);
    const u = m?.uf;
    if (u) { if (!uf.has(u)) uf.set(u, []); uf.get(u).push(r); }
    const p = porteOf(r.pop);
    if (!porte.has(p)) porte.set(p, []);
    porte.get(p).push(r);
  }
  cache = { data, all, uf, porte, med: new Map() };
  return cache;
}
const sum = (r, parts) => parts.reduce((s, k) => s + r[k], 0);
/** Mediana, num grupo de municípios, de uma soma de fontes: em R$ por habitante (pc) e em % da receita (pct). */
function med(G, key, rows, parts) {
  const k = `${key}|${parts.join("+")}`;
  if (!G.med.has(k)) G.med.set(k, { pc: mediana(rows.map((r) => sum(r, parts) / r.pop)), pct: mediana(rows.map((r) => sum(r, parts) / r.total)) });
  return G.med.get(k);
}

function bar(label, sub, vals, max, somaDeMedianas) {
  const tot = vals.reduce((s, v) => s + Math.max(0, v.v), 0);
  return `<div class="rc-bar"><div class="rc-bar-l"><b>${esc(label)}</b> <small>${esc(sub)}</small><span>${rs(tot)}${somaDeMedianas ? "*" : ""}</span></div>
    <div class="rc-track" role="img" aria-label="${esc(label)}: ${vals.map((v) => `${esc(v.s.nome)} ${rs(v.v)} por habitante`).join(", ")}">${vals.map((v) =>
      (v.v > 0 ? `<i style="width:${(v.v / max) * 100}%;background:${v.s.cor}" title="${esc(v.s.nome)}: ${rs(v.v)} por hab.${v.p != null ? ` (${pct(v.p)} da receita)` : ""}"></i>` : "")).join("")}</div></div>`;
}
const NOTA_BARRAS = "* Nas barras de mediana, cada fatia é a mediana daquela fonte no grupo; o total é a soma dessas medianas, não a receita de um município real. Toque ou passe o mouse numa fatia para ver o valor.";
const segVals = (fn) => SEGS.map((s) => ({ s, ...fn(s) }));
const totOf = (vs) => vs.reduce((s, v) => s + Math.max(0, v.v), 0);
const LENTES = [["receita_iss_icms_pct", "ISS + ICMS na receita"], ["receita_iss_pct", "Peso do ISS"], ["receita_icms_pct", "Peso do ICMS"], ["receita_propria_pc", "Receita própria/hab."], ["receita_fpm_pct", "Dependência do FPM"]];

export function renderMuni(el, ctx) {
  const { data, model, muni: m, app } = ctx, G = groups(data, model), geo = app.municipio.get();
  const r = geo ? rowOf(data, geo) : null;
  el.innerHTML = geo && !r ? `<h3 class="k-nome">${esc(app.municipio.nome(geo))}</h3>${vazio("Sem declaração de contas", `A prefeitura não entregou ao Tesouro a Declaração de Contas Anuais (DCA) de ${data.ano} nem a de ${data.ano - 1},
      ou ela veio sem receita corrente. Sem dado não há gráfico: nada é estimado.`)}` : r ? municipio(ctx, m, r, G) : brasil(data, G);
  el.insertAdjacentHTML("beforeend", lentes(app, LENTES));
  el.querySelector("[data-reforma]")?.addEventListener("click", () => ctx.setTab("reforma"));
  ligar(app, el);
}

/** Sem município: o total das prefeituras e a mediana por porte. */
function brasil(data, G) {
  const T = data.totais_brasil, soma = (parts) => parts.reduce((s, k) => s + T[k], 0);
  const gv = (key, rows) => segVals((s) => { const x = med(G, key, rows, s.parts); return { v: x.pc, p: x.pct }; });
  const grupos = [["Mediana Brasil", `${int(G.all.length)} municípios`, gv("br", G.all)], ...data.portes.map((n, p) => [n, `${int((G.porte.get(p) || []).length)} municípios`, gv(`porte:${p}`, G.porte.get(p) || [])])];
  const max = Math.max(...grupos.map((g) => totOf(g[2])));
  return `<h3 class="k-nome">Brasil <small>soma de ${int(G.all.length)} prefeituras, ${esc(data.vintage)}</small></h3>
    <div class="k-kpis">${cartao({ rotulo: "Receita corrente líquida", valor: rsMi(T.total), tipo: "ca" })}${cartao({ rotulo: "ISS + cota-parte do ICMS", valor: pct((T.iss + T.icms) / T.total), sub: `da receita, ${rsMi(T.iss + T.icms)}`, tipo: "ca" })}
      ${cartao({ rotulo: "FPM", valor: pct(T.fpm / T.total), sub: `da receita, ${rsMi(T.fpm)}`, tipo: "ca" })}</div>
    ${secao("De onde vem o dinheiro, somando todas", tabela(["Fonte", { t: "Total no ano", n: 1 }, { t: "% da receita", n: 1 }], SEGS.map((s) => [`<i class="k-am" style="background:${s.cor}"></i>${esc(s.nome)}`, rsMi(soma(s.parts)), pct(soma(s.parts) / T.total)])))}
    ${secao("O município do meio, por tamanho (R$ por habitante)", `${grupos.map(([n, sub, v]) => bar(n, sub, v, max, true)).join("")}${legenda(SEGS)}${nota(NOTA_BARRAS)}`)}`;
}

function municipio(ctx, m, r, G) {
  const { data } = ctx, p = porteOf(r.pop), ufRows = G.uf.get(m.uf) || [], porteRows = G.porte.get(p) || [];
  const mv = segVals((s) => ({ v: sum(r, s.parts) / r.pop, p: sum(r, s.parts) / r.total }));
  const gv = (key, rows) => segVals((s) => { const x = med(G, key, rows, s.parts); return { v: x.pc, p: x.pct }; });
  const uv = gv(`uf:${m.uf}`, ufRows), pv = gv(`porte:${p}`, porteRows), bv = gv("br", G.all), max = Math.max(...[mv, uv, pv, bv].map(totOf));
  const both = (r.iss + r.icms) / r.total, mBoth = med(G, "br", G.all, ["iss", "icms"]), uBoth = med(G, `uf:${m.uf}`, ufRows, ["iss", "icms"]);
  const prop = sum(r, ["iptu", "iss", "itbi", "irrf", "taxas"]), old = r.ano !== data.ano;
  const linhas = data.componentes.map((c) => {
    const x = (k, rows) => pct(med(G, k, rows, [c.id]).pct);
    return [[`<span title="${esc(c.descricao)}">${esc(c.nome)}</span>`, rs(r[c.id] / r.pop), `<b>${pct(r[c.id] / r.total)}</b>`, x(`uf:${m.uf}`, ufRows), x(`porte:${p}`, porteRows), x("br", G.all)], { cls: c.id === "iss" || c.id === "icms" ? "on" : "" }];
  });
  linhas.push([["<b>Receita corrente líquida</b>", `<b>${rs(r.total / r.pop)}</b>`, "<b>100%</b>", "", "", ""], { cls: "sep" }]);
  return `<h3 class="k-nome">${esc(m.name)} <small>${esc(m.uf)}, ${esc(data.portes[p])}</small></h3>
    ${nota(`População ${int(r.pop)} (IBGE, ${r.ano}), receita corrente líquida <b>${rsMi(r.total)}</b>, DCA ${r.ano}.`)}
    ${old ? `<p class="k-aviso">A prefeitura não entregou a DCA de ${data.ano}; usamos a de ${r.ano}.</p>` : ""}
    <div class="k-kpis">${cartao({ rotulo: "ISS + cota-parte do ICMS", valor: pct(both), sub: `da receita corrente, ${rsMi(r.iss + r.icms)} no ano. Mediana ${esc(m.uf)} ${pct(uBoth.pct)}, Brasil ${pct(mBoth.pct)}`, destaque: true, tipo: "ca" })}
      ${cartao({ rotulo: "Receita tributária própria", valor: rs(prop / r.pop), sub: `por habitante, ${pct(prop / r.total)} da receita` })}
      ${cartao({ rotulo: "FPM", valor: pct(r.fpm / r.total), sub: `da receita; mediana do porte ${pct(med(G, `porte:${p}`, porteRows, ["fpm"]).pct)}` })}
      ${cartao({ rotulo: "Receita corrente", valor: rs(r.total / r.pop), sub: "por habitante" })}</div>
    ${secao(`De onde vem o dinheiro (R$ por habitante, ${r.ano})`, `${bar(m.name, "", mv, max)}${bar(`Mediana ${m.uf}`, `${ufRows.length} municípios`, uv, max, true)}
      ${bar("Mediana do porte", `${data.portes[p]}, ${int(porteRows.length)} municípios`, pv, max, true)}${bar("Mediana Brasil", `${int(G.all.length)} municípios`, bv, max, true)}${legenda(SEGS)}${nota(NOTA_BARRAS)}`)}
    ${secao(`Cada fonte, em % da receita corrente ${etiqueta("ca")}`, `${tabela(["Fonte", { t: "R$/hab.", n: 1 }, { t: esc(m.name.length > 12 ? "Município" : m.name), n: 1 }, { t: `Mediana ${esc(m.uf)}`, n: 1 }, { t: "Mediana do porte", n: 1 }, { t: "Mediana Brasil", n: 1 }], linhas)}
      ${nota(`Cota-parte do ICMS e FPM aparecem líquidos dos 20% retidos para o Fundeb (que voltam na linha Fundeb). ICMS bruto, antes da retenção: ${rsMi(r.icms_bruto)}.`)}`)}
    ${secao("E a reforma tributária?", `${paragrafo(`Em ${r.ano}, o ISS (${rsMi(r.iss)}) e a cota-parte do ICMS (${rsMi(r.icms)}) somaram <b>${pct(both)}</b> da receita corrente
        de ${esc(m.name)}. Pela EC 132/2023, as alíquotas desses dois impostos caem a 9/10 em 2029, 8/10 em 2030, 7/10 em 2031 e 6/10 em 2032,
        e eles são extintos em 2033, substituídos pelo IBS (imposto sobre bens e serviços, de estados e municípios).`)}
      ${nota(`Este painel mostra só o peso atual desses tributos. Ele <b>não</b> estima quanto o município vai receber de IBS:
        isso depende de regras de transição e de distribuição (arts. 131 e 158 do texto constitucional) e de dados que não estão aqui.`)}
      <button type="button" class="k-btn" data-reforma>Entenda a reforma</button>`)}`;
}
