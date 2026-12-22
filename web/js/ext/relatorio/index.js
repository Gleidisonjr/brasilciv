// Relatório econômico em PDF (padrão ABNT) de qualquer município ou UF, gerado no navegador.
// Botão "Relatório" na barra do topo (escolhe UF e município) e botão "Relatório PDF" na ficha do painel Dados
// (gancho: evento "dados:ficha" emitido por dados/ficha.js). Dados: data/counties.json, data/sources.json e
// data/relatorio/<UF>.json (série do PIB 2002–2023 e VAB por atividade, baixado só quando se gera um relatório).
// Biblioteca: jsPDF pela CDN jsDelivr, com Subresource Integrity, carregada no primeiro uso.
import { montarRelatorio, linhas, UF_NOME } from "./dados.js";
import { gerarPDF } from "./pdf.js";
import { esc } from "../../format.js";

const JSPDF_VERSION = "4.2.1";
export const JSPDF_URL = `https://cdn.jsdelivr.net/npm/jspdf@${JSPDF_VERSION}/dist/jspdf.umd.min.js`;
const JSPDF_SRI = "sha384-qovJwSBbRDPP5cEjCp8S0UP66wrvnjaa60XMOGzTNanrThcrGfXfnZkvgY8N1KT3";
const CSS_HREF = new URL("../../../css/relatorio.css", import.meta.url).href;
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
  if (!document.getElementById("relatorio-css")) {
    const l = document.createElement("link");
    l.id = "relatorio-css"; l.rel = "stylesheet"; l.href = CSS_HREF;
    document.head.appendChild(l);
  }
  let rows = null, dlg = null, busy = false;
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

  // --- diálogo do botão do topo ------------------------------------------------------------------------------
  function abrir(pre = {}) {
    if (!dlg) {
      dlg = document.createElement("dialog");
      dlg.className = "panel rl-dlg";
      dlg.setAttribute("aria-label", "Relatório econômico em PDF");
      dlg.innerHTML = `<form method="dialog" class="rl-form">
        <h2>Relatório econômico em PDF</h2>
        <p class="rl-muted">Documento no padrão ABNT (capa, folha de rosto, resumo, sumário, tabelas no padrão IBGE, gráficos e referências), só com estatística descritiva de dados oficiais. Gerado no seu navegador.</p>
        <label>Unidade da Federação <select name="uf">${Object.entries(UF_NOME).sort((a, b) => a[1].localeCompare(b[1])).map(([k, v]) => `<option value="${k}">${esc(v)} (${k})</option>`).join("")}</select></label>
        <label>Município <select name="muni"><option value="">— relatório da UF inteira —</option></select></label>
        <details><summary>Autor e local (opcional, aparecem na capa)</summary>
          <label>Autor <input name="autor" type="text" maxlength="120" placeholder="BrasilCiv (geração automática)"></label>
          <label>Local <input name="local" type="text" maxlength="80" placeholder="[S. l.]"></label>
        </details>
        <p class="rl-status" role="status" aria-live="polite"></p>
        <div class="rl-actions"><button type="button" class="btn rl-go">Gerar PDF</button><button value="cancel" class="btn">Fechar</button></div>
      </form>`;
      document.body.appendChild(dlg);
      const f = dlg.querySelector("form");
      f.autor.value = prefs.autor || "";
      f.local.value = prefs.local || "";
      const fill = async () => {
        const rs = await ensureRows();
        const uf = f.uf.value;
        f.muni.innerHTML = `<option value="">— relatório da UF inteira —</option>` + rs.filter((r) => r.state === uf)
          .sort((a, b) => a.name.localeCompare(b.name, "pt-BR")).map((r) => `<option value="${esc(r.geoid)}">${esc(r.name)}</option>`).join("");
      };
      f.uf.onchange = () => fill();
      const st = dlg.querySelector(".rl-status");
      const status = (t, cls = "") => { st.textContent = t; st.className = `rl-status ${cls}`; };
      dlg.querySelector(".rl-go").onclick = async () => {
        prefs.autor = f.autor.value.trim(); prefs.local = f.local.value.trim();
        try { localStorage.setItem(PREFS, JSON.stringify(prefs)); } catch { /* sem armazenamento */ }
        const b = dlg.querySelector(".rl-go");
        b.disabled = true;
        await gerar(f.muni.value ? { kind: "muni", geoid: f.muni.value } : { kind: "uf", uf: f.uf.value }, { onStatus: status });
        b.disabled = false;
      };
      dlg._fill = fill;
    }
    const f = dlg.querySelector("form");
    dlg.querySelector(".rl-status").textContent = "";
    ensureRows().then(async (rs) => {
      const r = pre.geoid ? rs.find((x) => x.geoid === pre.geoid) : null;
      f.uf.value = r ? r.state : pre.uf || f.uf.value || "MT";
      await dlg._fill();
      if (r) f.muni.value = r.geoid;
    }).catch((e) => { dlg.querySelector(".rl-status").textContent = `Erro ao carregar os municípios: ${e.message}`; });
    if (!dlg.open) dlg.showModal();
  }

  app.ui.addTopButton({
    id: "btn-relatorio", icon: "book", label: "Relatório",
    title: "Relatório econômico em PDF (padrão ABNT) de um município ou de uma UF",
    onClick: () => abrir(),
  });

  // --- gancho na ficha do painel Dados ---------------------------------------------------------------------------
  app.on?.("dados:ficha", ({ el, geoid } = {}) => {
    if (!el || !geoid || el.querySelector(".rl-ficha")) return;
    const b = document.createElement("button");
    b.type = "button";
    b.className = "btn rl-ficha";
    b.title = "Baixar o relatório econômico deste município em PDF (padrão ABNT)";
    b.innerHTML = `<span aria-hidden="true">📄</span><span>Relatório PDF</span>`;
    b.onclick = async () => {
      b.disabled = true;
      const lbl = b.lastElementChild;
      await gerar({ kind: "muni", geoid }, { onStatus: (t, cls) => { lbl.textContent = cls === "ok" ? "Relatório PDF" : cls === "err" ? "Erro" : "Gerando…"; if (cls === "err") app.ui.toast?.(t); } });
      b.disabled = false;
    };
    el.appendChild(b);
  });

  app.relatorio = { gerar, abrir };
}
