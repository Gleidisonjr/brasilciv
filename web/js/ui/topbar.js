// A faixa "O Brasil em números", sob os menus. Cada indicador traz o nome, o ano e o valor, e abre o relatório
// nacional (ui/yieldReport.js, ligado em main.js). Os quatro que contam empregos formais ficam juntos, sob um rótulo
// que diz isso; no celular o grupo se recolhe num botão, para a faixa nunca passar da largura da tela.
import { esc } from "../format.js";
import { ico } from "./icones.js";
import { origem } from "./origem.js";
import { statDefs, fmtStat, origemDe } from "./yieldReport.js";

export function renderTopbar(nation) {
  const el = document.getElementById("yields");
  if (!el) return;
  const defs = statDefs(nation);
  const jobs = defs.filter((d) => d.yield && d.key !== "gold");
  const soltos = ["population", "gold", "unemployment"].map((k) => defs.find((d) => d.key === k)).filter(Boolean);
  const item = (d, comAno) => {
    const valor = fmtStat(d, d.value);
    return `<button type="button" class="yield" data-report="${esc(d.key)}" aria-expanded="false" aria-haspopup="dialog" aria-controls="yield-report"
      title="${esc(`${d.name}${d.ano ? ` (${d.ano})` : ""}. Clique para ver o relatório.`)}" aria-label="${esc(`${d.name}${d.ano ? `, ${d.ano}` : ""}: ${valor} ${d.unidade || ""}. Abrir o relatório`)}">
      <span class="yd-nome">${esc(d.key === "unemployment" ? "Desemprego" : d.label)}${comAno && d.ano ? ` <i>${esc(d.ano)}</i>` : ""}</span><b>${esc(valor)}</b></button>`;
  };
  const anoJobs = jobs[0]?.ano;
  el.innerHTML = soltos.map((d) => `<span class="yd">${item(d, true)}${origem(origemDe(d.key, nation))}</span>`).join("")
    + (jobs.length ? `<button type="button" class="yield yd-abre" aria-expanded="false" aria-controls="yd-jobs"><span class="yd-nome">Empregos</span><b>por setor ${ico("seta", 14)}</b></button>
      <span class="yd-jobs" id="yd-jobs" role="group" aria-label="Empregos formais${anoJobs ? ` em ${anoJobs}` : ""}">
        <span class="yd-grupo">Empregos formais${anoJobs ? ` <i>${esc(anoJobs)}</i>` : ""}${origem(origemDe("jobs", nation))}</span>
        ${jobs.map((d) => item(d, false)).join("")}</span>` : "");

  // celular: "Empregos por setor" abre o grupo logo abaixo da faixa
  const abre = el.querySelector(".yd-abre");
  const recolhe = (on) => { el.classList.toggle("com-jobs", on); abre?.setAttribute("aria-expanded", String(on)); };
  abre?.addEventListener("click", () => recolhe(!el.classList.contains("com-jobs")));
  document.addEventListener("pointerdown", (e) => { if (!el.contains(e.target) && !e.target.closest(".origem-balao")) recolhe(false); });
  el.addEventListener("click", (e) => { if (e.target.closest("[data-report]")) recolhe(false); });
}
