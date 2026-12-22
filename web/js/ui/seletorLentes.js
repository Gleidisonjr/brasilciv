// Seletor de lentes: busca (sem acento, por nome e descrição), temas com contagem, destaques, favoritas e recentes.
// Mostra só metadados: nenhum valor de lente é baixado ao abrir (os valores chegam quando uma lente é escolhida).
import { esc } from "../format.js";
import { glyph } from "./icon.js";
import { ico, temIcone } from "./icones.js";
import { semAcento, nomeLente, anoLente, fonteLente, temasDe, primeiraFrase } from "./lenteInfo.js";

const DESTAQUES = ["income", "work_income", "idhm", "density", "bolsa_familia_2026", "sewer", "ideb_2023", "agro_share", "exportacoes_pc_2026", "caged_saldo_2026", "prodes_acum", "gd_kw_mil_hab"];
const CH_FAV = "brasilciv.lentesFavoritas", CH_REC = "brasilciv.lentesRecentes";
const ler = (k) => { try { const v = JSON.parse(localStorage.getItem(k) || "[]"); return Array.isArray(v) ? v.filter((x) => typeof x === "string") : []; } catch { return []; } };
const gravar = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* modo privado: vale só nesta visita */ } };
const fone = () => matchMedia("(max-width: 700px)").matches;

/** opts: {lensFile, sources, botao (quem abre), pick(id|null), ativa() → lente|null, aoAbrir(bool)} */
export function createSeletor(opts) {
  const el = document.getElementById("lens-picker");
  const lentes = opts.lensFile?.lenses || [];
  const src = opts.sources || [];
  const byId = new Map(lentes.map((l) => [l.id, l]));
  const temas = (opts.lensFile?.groups || []).map((g) => ({ ...g, n: lentes.filter((l) => temasDe(l).includes(g.id)).length })).filter((g) => g.n);
  const orfas = lentes.filter((l) => !temasDe(l).some((t) => temas.some((g) => g.id === t)));
  if (orfas.length) temas.push({ id: "__outras", name: "Outras", n: orfas.length });
  const indice = lentes.map((l) => ({ l, nome: semAcento(`${nomeLente(l)} ${l.name}`), desc: semAcento(`${l.description} ${l.unit} ${temasDe(l).map((t) => temas.find((g) => g.id === t)?.name).join(" ")} ${fonteLente(l, src)}`) }));
  let fav = ler(CH_FAV).filter((id) => byId.has(id));
  let rec = ler(CH_REC).filter((id) => byId.has(id));
  let tema = "inicio", q = "", volta = null, montado = false;
  const destaques = DESTAQUES.map((id) => byId.get(id)).filter(Boolean);
  // Dentro de um tema, as marcadas como destaque em lenses.json vêm primeiro.
  const emOrdem = (ls) => [...ls.filter((l) => l.destaque), ...ls.filter((l) => !l.destaque)];

  function monta() {
    if (montado) return;
    montado = true;
    el.innerHTML = `<div class="sl-topo"><h2 class="sl-tit">Escolha uma lente</h2>
        <button type="button" class="icon-btn sl-fecha" aria-label="Fechar o seletor de lentes">${ico("fechar", 18)}</button>
        <label class="sl-busca">${ico("busca", 18)}<input type="search" id="sl-q" placeholder="Buscar entre ${lentes.length} lentes" aria-label="Buscar lente por nome ou descrição" autocomplete="off" spellcheck="false"></label></div>
      <div class="sl-ativa"></div>
      <div class="sl-corpo"><div class="sl-temas" role="tablist" aria-label="Temas" aria-orientation="vertical"></div>
        <div class="sl-lista" id="sl-lista" role="tabpanel" tabindex="-1"></div></div>`;
    const inp = el.querySelector("#sl-q");
    inp.addEventListener("input", () => { q = semAcento(inp.value).trim(); lista(true); });
    el.addEventListener("click", clique);
    el.addEventListener("keydown", tecla);
  }

  const aba = (id, nome, n, icone) => `<button type="button" role="tab" class="sl-tema" data-tema="${esc(id)}" aria-selected="${!q && tema === id}" aria-controls="sl-lista" tabindex="${tema === id ? 0 : -1}">
    ${icone}<span>${esc(nome)}</span><i>${n}</i></button>`;
  const icTema = (g) => (temIcone(g.id) ? ico(g.id, 18) : g.icon ? glyph(g, 18) : ico("geral", 18));
  function abas() {
    el.querySelector(".sl-temas").innerHTML = aba("inicio", "Destaques", destaques.length, ico("estrela", 18))
      + temas.map((g) => aba(g.id, g.name, g.n, icTema(g))).join("") + aba("todas", "Todas, de A a Z", lentes.length, ico("geral", 18));
  }
  function linha(l) {
    const on = (opts.ativa()?.id ?? null) === l.id, f = fav.includes(l.id);
    const ano = anoLente(l, src);
    const cores = l.format === "category"
      ? l.ramp.map((c, k, a) => `${c} ${(k / a.length) * 100}% ${((k + 1) / a.length) * 100}%`).join(",") : l.ramp.join(",");
    return `<li class="sl-item${on ? " on" : ""}"><button type="button" class="sl-pick" data-id="${esc(l.id)}" aria-pressed="${on}">
        <span class="sl-ic">${glyph(l, 18)}</span>
        <span class="sl-tx"><b>${esc(nomeLente(l))}${ano ? ` <i>${esc(ano)}</i>` : ""}</b><small>${esc(primeiraFrase(l.description))}</small></span>
        <span class="sl-rampa" style="background:linear-gradient(90deg,${esc(cores)})"></span></button>
      <button type="button" class="sl-fav" data-fav="${esc(l.id)}" aria-pressed="${f}" aria-label="${f ? "Tirar das favoritas" : "Guardar nas favoritas"}: ${esc(l.name)}" title="${f ? "Tirar das favoritas" : "Guardar nas favoritas"}">${ico("estrela", 18, f)}</button></li>`;
  }
  const secao = (t, ls) => (ls.length ? `<section><h3>${esc(t)}</h3><ul>${ls.map(linha).join("")}</ul></section>` : "");
  function busca() {
    const ps = q.split(/\s+/);
    return indice.map(({ l, nome, desc }) => {
      if (!ps.every((p) => nome.includes(p) || desc.includes(p))) return null;
      const s = nome.startsWith(q) ? 0 : ps.every((p) => ` ${nome}`.includes(` ${p}`)) ? 1 : ps.every((p) => nome.includes(p)) ? 2 : ps.some((p) => nome.includes(p)) ? 3 : 4;
      return [s, l];
    }).filter(Boolean).sort((a, b) => a[0] - b[0]).map((x) => x[1]);
  }
  function lista(topo = false) {
    const box = el.querySelector(".sl-lista");
    const rolagem = box.scrollTop;
    let h;
    if (q) {
      const r = busca();
      h = r.length ? secao(`${r.length} ${r.length === 1 ? "lente encontrada" : "lentes encontradas"}`, r)
        : `<p class="sl-vazio">Nenhuma lente com esse texto. Tente uma palavra mais geral, como “renda”, “chuva” ou “emprego”, ou escolha um tema.</p>`;
    } else if (tema === "inicio") {
      const f = fav.map((id) => byId.get(id)).filter(Boolean);
      const r = rec.filter((id) => !fav.includes(id)).map((id) => byId.get(id)).filter(Boolean).slice(0, 4);
      h = secao("Favoritas", f) + secao("Usadas há pouco", r) + secao("Destaques", destaques.filter((l) => !f.includes(l) && !r.includes(l)));
    } else if (tema === "todas") h = secao("Todas as lentes", [...lentes].sort((a, b) => nomeLente(a).localeCompare(nomeLente(b), "pt-BR")));
    else {
      const g = temas.find((x) => x.id === tema);
      h = secao(g?.name || "", emOrdem(tema === "__outras" ? orfas : lentes.filter((l) => temasDe(l).includes(tema))));
    }
    el.dataset.vista = q ? "busca" : tema === "inicio" ? "inicio" : "tema";
    box.innerHTML = `<button type="button" class="sl-volta">${ico("voltar", 18)}Todos os temas</button>${h}`;
    box.scrollTop = topo ? 0 : rolagem;
    if (topo && fone()) el.querySelector(".sl-corpo").scrollTop = 0;
    const l = opts.ativa();
    el.querySelector(".sl-ativa").innerHTML = l
      ? `<span class="sl-ic">${glyph(l, 16)}</span><span>No mapa: <b>${esc(nomeLente(l))}</b>, ${esc([anoLente(l, src), fonteLente(l, src)].filter(Boolean).join(", "))}</span><button type="button" class="btn sl-terreno">Voltar ao terreno</button>`
      : `<span class="sl-ic">${ico("mapa", 16)}</span><span>No mapa: <b>terreno</b>, sem lente</span>`;
  }

  function escolhe(id) {
    rec = [id, ...rec.filter((x) => x !== id)].slice(0, 8);
    gravar(CH_REC, rec);
    opts.pick(id);
    fecha();
  }
  function clique(e) {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.classList.contains("sl-fecha")) return fecha();
    if (b.classList.contains("sl-terreno")) { opts.pick(null); return fecha(); }
    if (b.classList.contains("sl-volta")) return vaiTema("inicio");
    if (b.dataset.tema) return vaiTema(b.dataset.tema);
    if (b.dataset.fav) {
      const id = b.dataset.fav;
      fav = fav.includes(id) ? fav.filter((x) => x !== id) : [id, ...fav];
      gravar(CH_FAV, fav);
      lista();
      el.querySelector(`[data-fav="${CSS.escape(id)}"]`)?.focus({ preventScroll: true });
      opts.aoFavoritar?.();
      return;
    }
    if (b.dataset.id) escolhe(b.dataset.id);
  }
  function vaiTema(id, foco = false) {
    tema = id === "inicio" || id === "todas" || temas.some((g) => g.id === id) ? id : "inicio";
    q = "";
    el.querySelector("#sl-q").value = "";
    abas();
    lista(true);
    if (foco) el.querySelector(`[data-tema="${CSS.escape(tema)}"]`)?.focus();
  }
  function tecla(e) {
    const t = e.target;
    if (t.getAttribute("role") === "tab") {
      const l = [...el.querySelectorAll(".sl-tema")], i = l.indexOf(t);
      const n = { ArrowDown: i + 1, ArrowRight: null, ArrowUp: i - 1, Home: 0, End: l.length - 1 }[e.key];
      if (e.key === "ArrowRight") { e.preventDefault(); el.querySelector(".sl-lista .sl-pick")?.focus(); } else if (n != null) { e.preventDefault(); vaiTema(l[(n + l.length) % l.length].dataset.tema, true); }
      return;
    }
    const picks = [...el.querySelectorAll(".sl-lista .sl-pick")];
    if (t.id === "sl-q") {
      if (e.key === "ArrowDown") { e.preventDefault(); picks[0]?.focus(); } else if (e.key === "Enter" && q && picks[0]) { e.preventDefault(); escolhe(picks[0].dataset.id); } else if (e.key === "Escape" && t.value) { e.preventDefault(); e.stopPropagation(); vaiTema(tema); t.focus(); }
      return;
    }
    const i = picks.indexOf(t);
    if (i < 0) return;
    if (e.key === "ArrowDown") { e.preventDefault(); picks[Math.min(picks.length - 1, i + 1)].focus(); } else if (e.key === "ArrowUp") { e.preventDefault(); (i ? picks[i - 1] : el.querySelector("#sl-q")).focus(); } else if (e.key === "ArrowLeft") { e.preventDefault(); el.querySelector('.sl-tema[aria-selected="true"], .sl-tema')?.focus(); }
  }
  // No celular o seletor ocupa a tela toda: o Tab não sai dele.
  el.addEventListener("keydown", (e) => {
    if (e.key !== "Tab" || !fone()) return;
    const f = [...el.querySelectorAll("button, input")].filter((x) => x.getClientRects().length && x.tabIndex >= 0);
    const i = f.indexOf(document.activeElement);
    if ((e.shiftKey && i <= 0) || (!e.shiftKey && i === f.length - 1)) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0]?.focus(); }
  });

  function abre(id) {
    monta();
    const era = el.hidden;
    if (era) volta = document.activeElement;
    el.hidden = false;
    document.body.classList.add("lentes-abertas");
    vaiTema(id || (era ? "inicio" : tema));
    opts.botao?.setAttribute("aria-expanded", "true");
    opts.aoAbrir?.(true);
    if (fone()) el.focus({ preventScroll: true }); // sem abrir o teclado do celular
    else el.querySelector("#sl-q").focus({ preventScroll: true });
  }
  function fecha(devolve = true) {
    if (el.hidden) return;
    el.hidden = true;
    document.body.classList.remove("lentes-abertas");
    opts.botao?.setAttribute("aria-expanded", "false");
    opts.aoAbrir?.(false);
    if (devolve) (volta && document.contains(volta) && volta.getClientRects().length ? volta : opts.botao)?.focus({ preventScroll: true });
  }
  document.addEventListener("pointerdown", (e) => {
    if (!el.hidden && !fone() && !el.contains(e.target) && !opts.botao?.contains(e.target) && !e.target.closest?.("#legend, .origem-balao")) fecha(false);
  });

  return {
    abre, fecha,
    atualiza() { if (!el.hidden) lista(); },
    lembra(id) { if (byId.has(id)) { rec = [id, ...rec.filter((x) => x !== id)].slice(0, 8); gravar(CH_REC, rec); } },
    temTema: (id) => temas.some((g) => g.id === id),
    /** Até n lentes para os atalhos da doca: favoritas, depois recentes, depois destaques. */
    atalhos(n) { return [...new Set([...fav, ...rec, ...destaques.map((l) => l.id)])].slice(0, n).map((id) => byId.get(id)); },
    get aberto() { return !el.hidden; },
    get favoritas() { return [...fav]; },
  };
}
