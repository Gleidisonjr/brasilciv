// Aba "Município": composição da receita corrente da prefeitura (barras empilhadas em R$ por habitante) ao lado das
// medianas da UF, do porte populacional e do Brasil, e uma tabela com cada fonte de receita.
// Todas as medianas são calculadas aqui, sobre os municípios de data/receitas.json com dado.
import { esc } from "../dados/model.js";

// Fatias das barras (6, para a cor ser legível); a tabela mostra as 11 fontes.
export const SEGS = [
  { id: "iss", nome: "ISS", cor: "#338ced", parts: ["iss"] },
  { id: "icms", nome: "Cota-parte do ICMS", cor: "#e76624", parts: ["icms"] },
  { id: "propria", nome: "IPTU, ITBI, IR retido e taxas", cor: "#00a888", parts: ["iptu", "itbi", "irrf", "taxas"] },
  { id: "fpm", nome: "FPM", cor: "#d28e05", parts: ["fpm"] },
  { id: "vinc", nome: "SUS e Fundeb", cor: "#e24d8b", parts: ["sus", "fundeb"] },
  { id: "outras", nome: "Outras (IPVA, royalties, contribuições…)", cor: "#7a7f86", parts: ["ipva", "outras"] },
];
const PORTE_MIN = [0, 5e3, 10e3, 20e3, 50e3, 100e3, 500e3];
export const porteOf = (pop) => PORTE_MIN.filter((x) => pop >= x).length - 1;

const nf0 = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });
const pct = (x) => (x == null ? "–" : `${(x * 100).toLocaleString("pt-BR", { maximumFractionDigits: x < 0.1 ? 1 : 0 })}%`);
const rs = (x) => (x == null ? "–" : `R$ ${nf0.format(x)}`);
export const rsMi = (x) => (Math.abs(x) >= 1e9 ? `R$ ${(x / 1e9).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} bi`
  : `R$ ${(x / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: x >= 1e8 ? 0 : 1 })} mi`);

function median(xs) {
  const v = xs.filter((x) => x != null && Number.isFinite(x)).sort((a, b) => a - b);
  if (!v.length) return null;
  const k = v.length >> 1;
  return v.length % 2 ? v[k] : (v[k - 1] + v[k]) / 2;
}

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
  if (!G.med.has(k)) G.med.set(k, { pc: median(rows.map((r) => sum(r, parts) / r.pop)), pct: median(rows.map((r) => sum(r, parts) / r.total)) });
  return G.med.get(k);
}

function bar(label, sub, vals, max, note) {
  const tot = vals.reduce((s, v) => s + Math.max(0, v.v), 0);
  return `<div class="rc-bar">
    <div class="rc-bar-lbl"><b>${esc(label)}</b> <span class="muted">${esc(sub)}</span><span class="rc-bar-tot">${rs(tot)}${note ? "*" : ""}</span></div>
    <div class="rc-track" role="img" aria-label="${esc(label)}: ${vals.map((v) => `${v.s.nome} ${rs(v.v)} por habitante`).join(", ")}">${vals.map((v) =>
      v.v > 0 ? `<i style="width:${(v.v / max) * 100}%;background:${v.s.cor}" title="${esc(v.s.nome)}: ${rs(v.v)} por hab.${v.p != null ? ` (${pct(v.p)} da receita)` : ""}"></i>` : "").join("")}</div>
  </div>`;
}

export function renderMuni(el, ctx) {
  const { data, model, muni: m } = ctx;
  if (!m) {
    el.innerHTML = `<div class="dd-empty-state"><span style="font-size:28px">💰</span><p>Escolha um município.</p>
      <p class="muted">Veja de onde vem a receita da prefeitura (impostos próprios, FPM, ICMS, SUS, Fundeb…) e quanto dela vem do
      ISS e da cota-parte do ICMS, os dois tributos que o IBS vai substituir até 2033.</p>
      <p class="muted">Dados de ${Object.keys(data.municipios).length.toLocaleString("pt-BR")} prefeituras (${esc(data.vintage)}, SICONFI).</p></div>
      <div class="rc-lensbtns">${lensButtons()}</div>`;
    wireLens(el, ctx);
    return;
  }
  const r = rowOf(data, m.geoid);
  if (!r) {
    el.innerHTML = `<div class="cp-head dd-head-muni"><h2 class="cp-name">${esc(m.name)} <small class="muted">${esc(m.uf)}</small></h2></div>
      <p class="dd-hint">A prefeitura não entregou ao Tesouro a Declaração de Contas Anuais (DCA) de ${data.ano} nem a de ${data.ano - 1},
      ou ela veio sem receita corrente. Sem dado não há gráfico: nada é estimado.</p>`;
    return;
  }
  const G = groups(data, model);
  const p = porteOf(r.pop);
  const ufRows = G.uf.get(m.uf) || [], porteRows = G.porte.get(p) || [];
  const segVals = (fn) => SEGS.map((s) => ({ s, ...fn(s) }));
  const mv = segVals((s) => ({ v: sum(r, s.parts) / r.pop, p: sum(r, s.parts) / r.total }));
  const gv = (key, rows) => segVals((s) => { const x = med(G, key, rows, s.parts); return { v: x.pc, p: x.pct }; });
  const uv = gv(`uf:${m.uf}`, ufRows), pv = gv(`porte:${p}`, porteRows), bv = gv("br", G.all);
  const totOf = (vs) => vs.reduce((s, v) => s + Math.max(0, v.v), 0);
  const max = Math.max(totOf(mv), totOf(uv), totOf(pv), totOf(bv));
  const both = (r.iss + r.icms) / r.total;
  const mBoth = med(G, "br", G.all, ["iss", "icms"]), uBoth = med(G, `uf:${m.uf}`, ufRows, ["iss", "icms"]);
  const prop = sum(r, ["iptu", "iss", "itbi", "irrf", "taxas"]);
  const old = r.ano !== data.ano;

  const rowsT = data.componentes.map((c) => {
    const parts = [c.id];
    const u = med(G, `uf:${m.uf}`, ufRows, parts).pct, q = med(G, `porte:${p}`, porteRows, parts).pct, b = med(G, "br", G.all, parts).pct;
    const hot = c.id === "iss" || c.id === "icms";
    return `<tr class="${hot ? "rc-hot" : ""}" title="${esc(c.descricao)}"><th scope="row">${esc(c.nome)}</th>
      <td>${rs(r[c.id] / r.pop)}</td><td><b>${pct(r[c.id] / r.total)}</b></td><td>${pct(u)}</td><td>${pct(q)}</td><td>${pct(b)}</td></tr>`;
  }).join("");

  el.innerHTML = `
    <div class="cp-head dd-head-muni"><span class="stripe" style="background:#c9a45c"></span>
      <div class="cp-kind">Prefeitura · ${esc(m.uf)} · ${esc(data.portes[p])}</div>
      <h2 class="cp-name">${esc(m.name)}</h2>
      <div class="cp-full">População ${nf0.format(r.pop)} (IBGE, ${r.ano}) · receita corrente líquida <b>${rsMi(r.total)}</b>
        <span class="rc-tag ${old ? "rc-old" : ""}" title="${old ? `A prefeitura não entregou a DCA de ${data.ano}; usamos a de ${r.ano}.` : "Exercício mais recente."}">DCA ${r.ano}${old ? " (ano anterior)" : ""}</span></div>
    </div>
    <div class="rc-kpis">
      <div class="rc-kpi rc-kpi-hot"><span>ISS + cota-parte do ICMS</span><b>${pct(both)}</b><small>da receita corrente · ${rsMi(r.iss + r.icms)} no ano<br>
        mediana ${esc(m.uf)} ${pct(uBoth.pct)} · Brasil ${pct(mBoth.pct)}</small></div>
      <div class="rc-kpi"><span>Receita tributária própria</span><b>${rs(prop / r.pop)}</b><small>por habitante · ${pct(prop / r.total)} da receita</small></div>
      <div class="rc-kpi"><span>FPM</span><b>${pct(r.fpm / r.total)}</b><small>da receita · mediana do porte ${pct(med(G, `porte:${p}`, porteRows, ["fpm"]).pct)}</small></div>
      <div class="rc-kpi"><span>Receita corrente</span><b>${rs(r.total / r.pop)}</b><small>por habitante</small></div>
    </div>
    <section class="cp-section dd-sec"><h3>De onde vem o dinheiro (R$ por habitante, ${r.ano})</h3>
      ${bar(m.name, "", mv, max)}
      ${bar(`Mediana ${m.uf}`, `${ufRows.length} municípios`, uv, max, true)}
      ${bar(`Mediana do porte`, `${data.portes[p]} · ${porteRows.length}`, pv, max, true)}
      ${bar("Mediana Brasil", `${G.all.length} municípios`, bv, max, true)}
      <div class="rc-legend">${SEGS.map((s) => `<span><i style="background:${s.cor}"></i>${esc(s.nome)}</span>`).join("")}</div>
      <p class="rc-note">* Nas barras de mediana, cada fatia é a mediana daquela fonte no grupo; o total é a soma dessas medianas,
        não a receita de um município real. Passe o mouse numa fatia para ver o valor.</p>
    </section>
    <section class="cp-section dd-sec"><h3>Cada fonte, em % da receita corrente</h3>
      <div class="rc-tablewrap"><table class="rc-table">
        <thead><tr><th scope="col">Fonte</th><th scope="col">R$/hab.</th><th scope="col">${esc(m.name.length > 12 ? "Município" : m.name)}</th>
          <th scope="col">Med. ${esc(m.uf)}</th><th scope="col">Med. porte</th><th scope="col">Med. BR</th></tr></thead>
        <tbody>${rowsT}</tbody>
        <tfoot><tr><th scope="row">Receita corrente líquida</th><td>${rs(r.total / r.pop)}</td><td>100%</td><td colspan="3"></td></tr></tfoot>
      </table></div>
      <p class="rc-note">Cota-parte do ICMS e FPM aparecem líquidos dos 20% retidos para o Fundeb (que voltam na linha Fundeb).
        ICMS bruto, antes da retenção: ${rsMi(r.icms_bruto)}.</p>
    </section>
    <section class="cp-section dd-sec rc-reform-box"><h3>E a reforma tributária?</h3>
      <p class="dd-p">Em ${r.ano}, o ISS (${rsMi(r.iss)}) e a cota-parte do ICMS (${rsMi(r.icms)}) somaram <b>${pct(both)}</b> da receita corrente
        de ${esc(m.name)}. Pela EC 132/2023, as alíquotas desses dois impostos caem a 9/10 em 2029, 8/10 em 2030, 7/10 em 2031 e 6/10 em 2032,
        e eles são extintos em 2033, substituídos pelo IBS (imposto sobre bens e serviços, de estados e municípios).</p>
      <p class="dd-p muted">Este painel mostra só o peso atual desses tributos. Ele <b>não</b> estima quanto o município vai receber de IBS:
        isso depende de regras de transição e de distribuição (arts. 131 e 158 do texto constitucional) e de dados que não estão aqui.</p>
      <button class="btn rc-go-reforma">Entenda a reforma →</button>
    </section>
    <div class="rc-lensbtns">${lensButtons()}</div>
    <div class="cp-foot"><b>Dado oficial:</b> valores em R$ declarados pela prefeitura ao Tesouro (SICONFI, DCA ${r.ano}, Anexo I-C) e população
      estimada pelo IBGE. <b>Cálculo deste projeto:</b> valores por habitante, percentuais e medianas.</div>`;
  el.querySelector(".rc-go-reforma").onclick = () => ctx.setTab("reforma");
  wireLens(el, ctx);
}

const LENSES = [
  ["receita_iss_icms_pct", "ISS + ICMS na receita"], ["receita_iss_pct", "Peso do ISS"], ["receita_icms_pct", "Peso do ICMS"],
  ["receita_propria_pc", "Receita própria/hab."], ["receita_fpm_pct", "Dependência do FPM"],
];
function lensButtons() {
  return `<span class="muted">Ver no mapa:</span> ${LENSES.map(([id, n]) => `<button class="dd-chip" data-lens="${id}">${n}</button>`).join("")}`;
}
function wireLens(el, ctx) {
  el.querySelectorAll("[data-lens]").forEach((b) => (b.onclick = () => ctx.showLens(b.dataset.lens)));
}
