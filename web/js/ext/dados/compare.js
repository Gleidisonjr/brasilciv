// Comparar de 2 a 4 municípios: uma barra por município em cada número, por tema, com a mediana do Brasil marcada.
import { fmtValue, unitOf } from "./model.js";
import { esc, nota, vazio, detalhes, secao, CORES } from "../kit/index.js";

// Até quatro municípios: as quatro primeiras cores validadas, na ordem em que entraram.
const cor = (k) => CORES[k];

export function renderCompare(el, ctx) {
  const { model, app } = ctx, list = ctx.compare, cheio = list.length >= 4;
  el.innerHTML = `<div class="dd-lista">${list.map((m, k) => `<span class="dd-m"><i style="background:${cor(k)}"></i><button type="button" class="k-link" data-abrir="${k}" title="Abrir a página do município">${esc(m.name)}</button> <small>${esc(m.uf)}</small>
      <button type="button" class="k-muni-x" data-tira="${k}" aria-label="Tirar ${esc(m.name)} da comparação">✕</button></span>`).join("")}</div>
    ${cheio ? nota("Máximo de 4 municípios: tire um para trocar.") : `<div class="dd-busca"></div>${nota(`Escolha de 2 a 4 municípios (${list.length} de 4) pela busca ou no mapa.`)}`}<div class="dd-corpo"></div>`;
  const b = el.querySelector(".dd-busca");
  if (b) app.municipio.campo(b, (g) => ctx.addCompare(g), { texto: "Adicionar município" });
  el.querySelectorAll("[data-tira]").forEach((x) => (x.onclick = () => ctx.removeCompare(+x.dataset.tira)));
  el.querySelectorAll("[data-abrir]").forEach((x) => (x.onclick = () => ctx.abrirPagina(list[+x.dataset.abrir].geoid)));

  const bloco = (f) => {
    const vals = list.map((m) => model.value(m, f.key)), nums = vals.filter((v) => typeof v === "number" && Number.isFinite(v)), med = model.median(f), u = unitOf(f);
    if (!nums.length && list.length) return "";
    const todos = med == null ? nums : [...nums, med], lo = Math.min(0, ...todos), esp = Math.max(0, ...todos) - lo || 1, melhor = Math.max(...nums), x = (v) => ((v - lo) / esp) * 100;
    return `<div class="dd-f" title="${esc(f.description || f.label)}"><div class="dd-f-n">${esc(f.label)}${u ? ` <small>${esc(u)}</small>` : ""}<small class="dd-med">mediana do Brasil ${esc(fmtValue(f, med))}</small></div>
      ${vals.map((v, k) => {
        const ok = typeof v === "number" && Number.isFinite(v);
        return `<div class="dd-b"><span class="k-b-t">${ok ? `<i style="left:${x(Math.min(0, v)).toFixed(1)}%;width:${Math.max(0.8, (Math.abs(v) / esp) * 100).toFixed(1)}%;background:${cor(k)}"></i>` : ""}${med != null ? `<u style="left:${x(med).toFixed(1)}%"></u>` : ""}</span>
          <span class="sr-only">${esc(list[k].name)}: </span><span class="dd-v${ok && v === melhor && nums.length > 1 ? " maior" : ""}">${esc(fmtValue(f, v))}</span></div>`;
      }).join("")}</div>`;
  };
  const temas = () => model.grouped().map((g) => { const h = g.fields.map(bloco).join(""); return h ? secao(esc(g.theme.name), h, { ic: g.theme.icon }) : ""; }).join("");
  const corpo = el.querySelector(".dd-corpo");
  if (list.length < 2) {
    corpo.innerHTML = `${vazio(list.length ? "Falta mais um município" : "Nenhum município escolhido", "Os números aparecem lado a lado, com a mediana do Brasil de referência.", { ic: "layers" })}
      ${detalhes(list.length ? `Ver só ${esc(list[0].name)} e a mediana do Brasil` : "Ver a mediana dos municípios do Brasil", temas(), !list.length)}`;
    return;
  }
  corpo.innerHTML = `${secao("Perfil", model.texts.map((f) => `<div class="dd-f"><div class="dd-f-n">${esc(f.label)}</div>${list.map((m, k) => `<div class="dd-t"><i style="background:${cor(k)}"></i><span>${esc(fmtValue(f, model.value(m, f.key)))}</span></div>`).join("")}</div>`).join(""), { ic: "pedia" })}${temas()}
    ${nota("Barras na mesma escala dentro de cada número; o traço claro é a mediana do Brasil e o maior valor fica em destaque.")}`;
}
