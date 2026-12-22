// Relatório econômico em PDF (padrão ABNT) de qualquer município ou UF, gerado no navegador.
// Painel "Relatório" (município atual ou uma UF inteira) e botão "Relatório PDF" na página do município, que chama
// app.relatorio.gerar(). Dados: data/counties.json, data/sources.json e
// data/relatorio/<UF>.json (série do PIB 2002–2023 e VAB por atividade, baixado só quando se gera um relatório).
// Biblioteca: jsPDF pela CDN jsDelivr, com Subresource Integrity, carregada no primeiro uso.
import { montarRelatorio, linhas, UF_NOME } from "./dados.js";
import { gerarPDF } from "./pdf.js";
import { criarPainel, nota, paragrafo, controles, escolha, detalhes, esc } from "../kit/index.js";

const JSPDF_VERSION = "4.2.1";
export const JSPDF_URL = `https://cdn.jsdelivr.net/npm/jspdf@${JSPDF_VERSION}/dist/jspdf.umd.min.js`;
const JSPDF_SRI = "sha384-qovJwSBbRDPP5cEjCp8S0UP66wrvnjaa60XMOGzTNanrThcrGfXfnZkvgY8N1KT3";
const PREFS = "brasilciv.relatorio";

let jspdfLoad = null;
function loadJsPDF() {
  if (globalThis.jspdf?.jsPDF) return Promise.resolve(globalThis.jspdf.jsPDF);
  jspdfLoad = jspdfLoad || new Promise((ok, fail) => {
    const s = document.createElement("script");
    s.src = JSPDF_URL;
    s.integrity = JSPDF_SRI;
    s.crossOrigin = "anonymous";
    s.onload = () => (globalThis.jspdf?.jsPDF ? ok(globalThis.jspdf.jsPDF) : fail(new Error("jsPDF não carregou")));
    s.onerror = () => { jspdfLoad = null; fail(new Error("não foi possível baixar a biblioteca de PDF (cdn.jsdelivr.net)")); };
    document.head.appendChild(s);
  });
  return jspdfLoad;
}

const slug = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^\w]+/g, "_").replace(/^_|_$/g, "");

export function install(app) {
  const M = app.municipio;
  let rows = null, busy = false;
  const ufCache = new Map();
  const prefs = (() => { try { return JSON.parse(localStorage.getItem(PREFS)) || {}; } catch { return {}; } })();

  async function ensureRows() {
    if (rows) return rows;
    const file = await app.loadCounties();
    if (!file?.rows) throw new Error("counties.json ausente");
    rows = linhas(file);
    return rows;
  }
  async function ufDoc(uf) {
    if (!ufCache.has(uf)) {
      ufCache.set(uf, fetch(`data/relatorio/${uf}.json`).then((r) => {
        if (!r.ok) throw new Error(`data/relatorio/${uf}.json: HTTP ${r.status}`);
        return r.json();
      }).catch((e) => { ufCache.delete(uf); throw e; }));
    }
    return ufCache.get(uf);
  }

  /** Gera e baixa o PDF. alvo: {kind:"muni", geoid} | {kind:"uf", uf}. Devolve o nome do arquivo. */
  async function gerar(alvo, { onStatus = () => {} } = {}) {
    if (busy) return null;
    busy = true;
    try {
      onStatus("Carregando dados e biblioteca de PDF…");
      const rs = await ensureRows();
      const uf = alvo.kind === "uf" ? alvo.uf : rs.find((r) => r.geoid === alvo.geoid)?.state;
      if (!uf) throw new Error("município não encontrado");
      const [jsPDF, doc] = await Promise.all([loadJsPDF(), ufDoc(uf)]);
      onStatus("Montando o relatório…");
      await new Promise((r) => setTimeout(r, 0));
      const rel = montarRelatorio({ rows: rs, sources: app.data.sources || [], ufDoc: doc, alvo });
      const pdf = gerarPDF(jsPDF, rel, { autor: prefs.autor, local: prefs.local });
      const nome = `relatorio_${slug(alvo.kind === "uf" ? `${UF_NOME[uf]}` : `${rel.meta.nome}_${uf}`)}.pdf`;
      pdf.save(nome);
      onStatus(`Pronto: ${nome} (${pdf.getNumberOfPages()} páginas).`, "ok");
      app.ui.toast?.(`Relatório baixado: ${nome}`);
      return nome;
    } catch (e) {
      console.warn("relatório:", e);
      onStatus(`Não foi possível gerar o relatório: ${e.message || e}`, "err");
      return null;
    } finally { busy = false; }
  }

  // --- painel ----------------------------------------------------------------------------------------------------
  let uf = "";
  const p = criarPainel(app, {
    id: "relatorio", botao: "btn-relatorio", icone: "book", rotulo: "Relatório", grupo: "ferramentas", municipal: true,
    dica: "Relatório econômico em PDF (padrão ABNT) de um município ou de uma UF", titulo: "Relatório econômico em PDF",
    aoMunicipio: (m) => { if (m) uf = ""; },
    aoUf: (u) => { uf = u; p.redesenhar(); return true; },
    desenhar(el) {
      const m = M.info(), alvo = uf || !m ? { kind: "uf", uf: uf || "MT" } : { kind: "muni", geoid: m.geoid };
      const nome = alvo.kind === "uf" ? UF_NOME[alvo.uf] : `${m.nome} – ${m.uf}`;
      el.innerHTML = `${paragrafo("Documento no padrão ABNT (capa, folha de rosto, resumo, sumário, tabelas no padrão IBGE, gráficos e referências), só com estatística descritiva de dados oficiais. Gerado no seu navegador.")}
        ${controles(escolha("uf", "Relatório de", [...(m ? [["", `${m.nome} – ${m.uf}`]] : []), ...Object.entries(UF_NOME).sort((a, b) => a[1].localeCompare(b[1], "pt-BR")).map(([k, v]) => [k, `${v} (estado inteiro)`])], m && !uf ? "" : alvo.uf))}
        ${detalhes("Autor e local (opcional, aparecem na capa)", controles(`<label class="k-esc"><span>Autor</span><input type="text" name="autor" maxlength="120" value="${esc(prefs.autor || "")}" placeholder="BrasilCiv (geração automática)"></label>`,
          `<label class="k-esc"><span>Local</span><input type="text" name="local" maxlength="80" value="${esc(prefs.local || "")}" placeholder="[S. l.]"></label>`))}
        <div class="k-acoes"><button type="button" class="k-btn forte rl-go">Gerar PDF de ${esc(nome)}</button></div><p class="k-nota rl-status" role="status" aria-live="polite"></p>
        ${nota("Precisa de conexão na primeira vez: a biblioteca de PDF vem de cdn.jsdelivr.net.")}`;
      el.querySelector("select").onchange = (e) => { uf = e.target.value; p.redesenhar(); };
      el.querySelectorAll("input").forEach((i) => (i.oninput = () => {
        prefs[i.name] = i.value.trim();
        try { localStorage.setItem(PREFS, JSON.stringify(prefs)); } catch { /* sem armazenamento */ }
      }));
      const b = el.querySelector(".rl-go"), s = el.querySelector(".rl-status");
      b.onclick = async () => {
        b.disabled = true;
        await gerar(alvo, { onStatus: (t, cls) => { s.textContent = t; s.classList.toggle("neg", cls === "err"); } });
        b.disabled = false;
      };
    },
    fontes: () => "<p>As mesmas tabelas do mapa; cada relatório traz a lista de referências com todas as fontes usadas.</p>",
  });

  app.relatorio = { gerar, abrir: (o = {}) => { if (o.geoid) M.set(o.geoid); if (o.uf) uf = o.uf; return p.abrir(); }, close: () => p.fechar() };
  app.relatorio.open = app.relatorio.abrir;
}
