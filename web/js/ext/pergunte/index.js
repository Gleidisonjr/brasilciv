// "Pergunte ao mapa": um painel de perguntas sobre os municípios, respondidas com SQL no próprio navegador
// (DuckDB-WASM, sem servidor e sem chave paga). Perguntas prontas em português viram SQL; o SQL pode ser editado;
// o resultado sai em tabela e os municípios (ou estados) da resposta são realçados no mapa.
// Modo IA opcional: a pessoa cola a própria chave de um LLM, que só fica no navegador (ia.js).
// Dados: data/counties.json (tabela `municipios`), data/previsao.json não é necessário aqui.
import { esc } from "../../format.js";
import { PERGUNTAS } from "./perguntas.js";
import { openDb, runQuery } from "./duck.js";
import { PROVEDORES, loadSettings, saveSettings, forget, perguntaParaSql } from "./ia.js";

const CSS_HREF = new URL("../../../css/pergunte.css", import.meta.url).href;
const MAX_ROWS = 500;
const HASH_KEY = "pergunta";

function injectCss() {
  if (document.getElementById("pergunte-css")) return;
  const l = document.createElement("link");
  l.id = "pergunte-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

const fmtNum = (v) => {
  if (typeof v !== "number") return v == null ? "–" : esc(String(v));
  if (Number.isInteger(v)) return v.toLocaleString("pt-BR");
  return v.toLocaleString("pt-BR", { maximumFractionDigits: Math.abs(v) < 1 ? 4 : 2 });
};
const GEO_COLS = ["geoid", "codigo", "cod", "codigo_ibge"];
const UF_COLS = ["uf", "state", "estado"];

export function install(app) {
  injectCss();
  let open = false, dock = null, presetId = null, db = null, last = null, highlight = null;
  const ia = loadSettings();

  // geoid → hexes do município (world.json `county`), com a sede como reserva para os muito pequenos
  let cellsByGeoid = null;
  function cellIndex() {
    if (cellsByGeoid) return cellsByGeoid;
    cellsByGeoid = new Map();
    const { county, counties } = app.w.raw;
    if (county && counties) {
      for (let i = 0; i < county.length; i++) {
        const k = county[i];
        if (k < 0) continue;
        const g = counties[k]?.geoid;
        if (!g) continue;
        if (!cellsByGeoid.has(g)) cellsByGeoid.set(g, []);
        cellsByGeoid.get(g).push(i);
      }
    }
    const doc = app.data.counties;
    if (doc) {
      const gi = doc.columns.indexOf("geoid"), ci = doc.columns.indexOf("cell");
      for (const r of doc.rows) if (!cellsByGeoid.has(r[gi]) && r[ci] != null) cellsByGeoid.set(r[gi], [r[ci]]);
    }
    return cellsByGeoid;
  }
  const stateIdxByUf = new Map((app.w.raw.states || []).map((s, i) => [s.abbr, i]));

  app.ui.addTopButton({
    id: "btn-pergunte", icon: "🔎", label: "Pergunte",
    title: "Pergunte ao mapa: perguntas sobre os municípios, respondidas com SQL no navegador",
    onClick: () => (open ? close() : start()),
  });

  function start(id = presetId) {
    open = true;
    dock = app.ui.dock("left", { width: 440, label: "Pergunte ao mapa" });
    dock.classList.add("pg-dock");
    render();
    const p = PERGUNTAS.find((q) => q.id === id) || null;
    if (p) choose(p, true);
    else dock.querySelector(".pg-presets")?.focus();
    ensureDb();
  }

  function close() {
    open = false;
    presetId = null;
    clearHighlight();
    dock?.classList.remove("pg-dock");
    app.ui.undock("left");
    dock = null;
    app.hash.update();
  }

  function clearHighlight() {
    if (highlight && app.state.highlight === highlight) app.setHighlight(null);
    highlight = null;
  }

  // --- DuckDB -----------------------------------------------------------------------------------------------
  let dbPromise = null;
  function ensureDb() {
    if (dbPromise) return dbPromise;
    status("Carregando o DuckDB e os 5.564 municípios…", "busy");
    dbPromise = app.loadCounties()
      .then((doc) => {
        if (!doc) throw new Error("data/counties.json não carregou");
        return openDb(doc);
      })
      .then((d) => {
        db = d;
        status(`Pronto: tabela municipios com ${d.columns.length} colunas (DuckDB ${Math.round(d.ms)} ms).`);
        renderSchema();
        return d;
      })
      .catch((err) => {
        dbPromise = null;
        status(`Não foi possível abrir o DuckDB (${err.message || err}). Verifique a conexão com cdn.jsdelivr.net.`, "err");
        throw err;
      });
    return dbPromise;
  }

  // --- painel -------------------------------------------------------------------------------------------------
  function render() {
    const groups = [...new Set(PERGUNTAS.map((p) => p.grupo))];
    const opts = groups.map((g) => `<optgroup label="${esc(g)}">${PERGUNTAS.filter((p) => p.grupo === g)
      .map((p) => `<option value="${p.id}">${esc(p.titulo)}</option>`).join("")}</optgroup>`).join("");
    dock.innerHTML = `
      <div class="pg-head">
        <h2 class="pg-title"><span aria-hidden="true">🔎</span> Pergunte ao mapa</h2>
        <button type="button" class="btn btn-icon pg-close" aria-label="Fechar" title="Fechar (Esc)">✕</button>
      </div>
      <p class="pg-lead">Escolha uma pergunta pronta ou escreva SQL. A consulta roda no seu navegador (DuckDB-WASM)
        sobre a tabela <code>municipios</code>; os municípios da resposta acendem no mapa.</p>
      <label class="pg-label" for="pg-presets">Perguntas prontas</label>
      <select id="pg-presets" class="pg-presets"><option value="">— escolha uma pergunta —</option>${opts}</select>
      <details class="pg-ia">
        <summary>Modo IA: pergunte em português (com a sua chave)</summary>
        <div class="pg-ia-body">
          <textarea class="pg-q" rows="2" placeholder="Ex.: quais capitais têm mais leitos de UTI por habitante?"></textarea>
          <div class="pg-row">
            <select class="pg-prov">${Object.entries(PROVEDORES).map(([k, v]) => `<option value="${k}">${esc(v.nome)}</option>`).join("")}</select>
            <input class="pg-model" type="text" spellcheck="false" aria-label="Modelo">
          </div>
          <input class="pg-url" type="url" spellcheck="false" aria-label="Endereço da API">
          <div class="pg-row">
            <input class="pg-key" type="password" autocomplete="off" spellcheck="false" placeholder="Cole a sua chave de API" aria-label="Chave de API">
            <button type="button" class="btn pg-ask">Gerar SQL</button>
          </div>
          <label class="pg-check"><input type="checkbox" class="pg-remember"> lembrar a chave neste navegador</label>
          <button type="button" class="pg-link pg-forget">esquecer a chave</button>
          <p class="pg-fine">A chave vai direto do seu navegador para o provedor escolhido e fica só aqui
            (sessão, ou armazenamento local se marcar a caixa). O site não tem servidor. O SQL gerado aparece abaixo antes de rodar.</p>
        </div>
      </details>
      <label class="pg-label" for="pg-sql">SQL <span class="pg-kbd">Ctrl+Enter roda</span></label>
      <textarea id="pg-sql" class="pg-sql" rows="9" spellcheck="false">SELECT geoid, name AS municipio, state AS uf, population
FROM municipios
ORDER BY population DESC
LIMIT 10</textarea>
      <div class="pg-row pg-actions">
        <button type="button" class="btn pg-run">▶ Executar</button>
        <button type="button" class="btn pg-csv" disabled>Baixar CSV</button>
        <button type="button" class="btn pg-clear">Limpar realce</button>
      </div>
      <div class="pg-status" role="status" aria-live="polite"></div>
      <div class="pg-result"></div>
      <details class="pg-schema"><summary>Colunas da tabela municipios</summary><div class="pg-cols">carregando…</div></details>
      <p class="pg-fine">Dados: <a href="catalogo.html" target="_blank" rel="noopener">catálogo das fontes</a>.
        PIB previsto 2026 é estimativa de modelo, não dado oficial.</p>`;
    dock.querySelector(".pg-close").addEventListener("click", close);
    const sel = dock.querySelector(".pg-presets");
    sel.addEventListener("change", () => {
      const p = PERGUNTAS.find((q) => q.id === sel.value);
      if (p) choose(p, true);
    });
    const ta = dock.querySelector(".pg-sql");
    ta.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        run();
      }
      e.stopPropagation(); // não deixa atalhos do mapa (setas, +/-) roubarem as teclas
    });
    ta.addEventListener("input", () => {
      if (presetId) { presetId = null; app.hash.update(); }
    });
    dock.querySelector(".pg-run").addEventListener("click", () => run());
    dock.querySelector(".pg-csv").addEventListener("click", downloadCsv);
    dock.querySelector(".pg-clear").addEventListener("click", () => { clearHighlight(); dock.querySelectorAll("tr.on").forEach((t) => t.classList.remove("on")); });
    // modo IA
    const prov = dock.querySelector(".pg-prov"), model = dock.querySelector(".pg-model"), url = dock.querySelector(".pg-url");
    const key = dock.querySelector(".pg-key"), rem = dock.querySelector(".pg-remember"), q = dock.querySelector(".pg-q");
    prov.value = ia.provedor;
    model.value = ia.modelo;
    url.value = ia.url;
    key.value = ia.chave || "";
    rem.checked = !!ia.lembrar;
    prov.addEventListener("change", () => {
      model.value = PROVEDORES[prov.value].modelo;
      url.value = PROVEDORES[prov.value].url;
    });
    for (const el of [q, model, url, key]) el.addEventListener("keydown", (e) => e.stopPropagation());
    dock.querySelector(".pg-forget").addEventListener("click", () => {
      forget();
      key.value = "";
      ia.chave = "";
      status("Chave apagada deste navegador.");
    });
    dock.querySelector(".pg-ask").addEventListener("click", async () => {
      Object.assign(ia, { provedor: prov.value, modelo: model.value.trim(), url: url.value.trim(), chave: key.value.trim(), lembrar: rem.checked });
      if (!q.value.trim()) return status("Escreva a pergunta.", "err");
      if (!ia.chave) return status("Cole a sua chave de API (ela fica só neste navegador).", "err");
      saveSettings(ia);
      status("Perguntando ao modelo…", "busy");
      try {
        const d = await ensureDb();
        const sql = await perguntaParaSql(q.value.trim(), schemaText(d.columns), ia);
        ta.value = sql;
        presetId = null;
        app.hash.update();
        run();
      } catch (err) {
        status(`O modelo não respondeu: ${err.message || err}`, "err");
      }
    });
  }

  function choose(p, runIt) {
    presetId = p.id;
    if (!dock) return;
    dock.querySelector(".pg-presets").value = p.id;
    dock.querySelector(".pg-sql").value = p.sql;
    app.hash.update();
    if (runIt) run();
  }

  function status(msg, kind = "") {
    const el = dock?.querySelector(".pg-status");
    if (!el) return;
    el.textContent = msg;
    el.dataset.kind = kind;
  }

  function fieldInfo() {
    const doc = app.data.counties;
    return new Map((doc?.fields || []).map((f) => [f.key, f]));
  }
  function schemaText(columns) {
    const info = fieldInfo();
    return columns.map((c) => {
      const f = info.get(c.name);
      const d = c.name === "regiao" ? "região (Norte, Nordeste, Sudeste, Sul, Centro-Oeste)" : f ? `${f.label}${f.unit ? ` (${f.unit})` : ""}` : "";
      return `${c.name}: ${c.type}${d ? ` — ${d}` : ""}`;
    }).join("\n");
  }
  function renderSchema() {
    const el = dock?.querySelector(".pg-cols");
    if (!el || !db) return;
    const info = fieldInfo();
    el.innerHTML = `<table class="pg-coltab"><tbody>${db.columns.map((c) => {
      const f = info.get(c.name);
      const d = c.name === "regiao" ? "Região" : f ? `${f.label}${f.unit ? ` <small>(${esc(f.unit)})</small>` : ""}` : "";
      return `<tr><td><code>${esc(c.name)}</code></td><td>${d || ""}</td><td class="pg-type">${esc(c.type)}</td></tr>`;
    }).join("")}</tbody></table>`;
  }

  // --- consulta, tabela e realce ------------------------------------------------------------------------------------
  async function run() {
    const sql = dock?.querySelector(".pg-sql").value.trim();
    if (!sql) return;
    status("Consultando…", "busy");
    let d;
    try {
      d = await ensureDb();
    } catch {
      return;
    }
    try {
      last = await runQuery(d.conn, sql);
    } catch (err) {
      last = null;
      dock.querySelector(".pg-result").innerHTML = "";
      dock.querySelector(".pg-csv").disabled = true;
      return status(`Erro no SQL: ${String(err.message || err).split("\n")[0]}`, "err");
    }
    const n = last.rows.length;
    status(`${n.toLocaleString("pt-BR")} linha${n === 1 ? "" : "s"} em ${Math.round(last.ms)} ms${n > MAX_ROWS ? ` (mostrando ${MAX_ROWS})` : ""}.`);
    dock.querySelector(".pg-csv").disabled = !n;
    renderTable();
    highlightResult(true);
  }

  function keyCols() {
    const lc = last.columns.map((c) => c.toLowerCase());
    return { g: lc.findIndex((c) => GEO_COLS.includes(c)), u: lc.findIndex((c) => UF_COLS.includes(c)) };
  }

  function renderTable() {
    const el = dock.querySelector(".pg-result");
    const { g, u } = keyCols();
    const clickable = g >= 0 || u >= 0;
    const rows = last.rows.slice(0, MAX_ROWS);
    el.innerHTML = `<div class="pg-tablewrap"><table class="pg-table"><thead><tr>${last.columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead>
      <tbody>${rows.map((r, i) => `<tr data-i="${i}"${clickable ? ' tabindex="0"' : ""}>${r.map((v) => `<td${typeof v === "number" ? ' class="num"' : ""}>${fmtNum(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
      ${clickable ? '<p class="pg-fine">Clique numa linha para ir até ela no mapa.</p>' : ""}`;
    if (!clickable) return;
    const focusRow = (tr) => {
      el.querySelectorAll("tr.on").forEach((t) => t.classList.remove("on"));
      tr.classList.add("on");
      highlightRows([last.rows[+tr.dataset.i]], true);
    };
    el.querySelectorAll("tbody tr").forEach((tr) => {
      tr.addEventListener("click", () => focusRow(tr));
      tr.addEventListener("keydown", (e) => { if (e.key === "Enter") focusRow(tr); });
    });
  }

  function highlightResult(fit) {
    highlightRows(last.rows, fit);
  }

  function highlightRows(rows, fit) {
    clearHighlight();
    const { g, u } = keyCols();
    if (g < 0 && u < 0) return;
    const h = { cells: new Set(), states: new Set(), dimOthers: true, color: "#ffe08a" };
    if (g >= 0) {
      const idx = cellIndex();
      for (const r of rows) for (const c of idx.get(String(r[g])) || []) h.cells.add(c);
    } else {
      for (const r of rows) {
        const s = stateIdxByUf.get(String(r[u]).toUpperCase());
        if (s != null) h.states.add(s);
      }
    }
    if (!h.cells.size && !h.states.size) return;
    highlight = h;
    app.setHighlight(h);
    if (!fit) return;
    const b = app.highlightBounds(h);
    if (b) {
      const pad = Math.max(app.w.grid.R * 6, (b.x1 - b.x0 + b.y1 - b.y0) * 0.04);
      app.fitBounds(b.x0 - pad, b.y0 - pad, b.x1 + pad, b.y1 + pad, { maxScale: 40 / app.w.grid.R, ms: 650 });
    }
  }

  function downloadCsv() {
    if (!last) return;
    const cell = (v) => {
      if (v == null) return "";
      const s = String(v);
      return /[",;\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const txt = [last.columns.map(cell).join(","), ...last.rows.map((r) => r.map(cell).join(","))].join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + txt], { type: "text/csv;charset=utf-8" }));
    a.download = `pergunte-ao-mapa${presetId ? "-" + presetId : ""}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }

  // Esc fecha o painel; o link compartilhável guarda a pergunta pronta (#pergunta=bois)
  app.on("escape", () => {
    if (!open) return false;
    close();
    return true;
  });
  app.hash.register(HASH_KEY, {
    get: () => (open && presetId ? presetId : null),
    set: (v) => {
      if (v && PERGUNTAS.some((p) => p.id === v)) {
        if (!open) start(v);
        else choose(PERGUNTAS.find((p) => p.id === v), true);
      } else if (!v && open && presetId) close();
    },
  });
  app.pergunte = { open: start, close, run: (sql) => { if (!open) start(); dock.querySelector(".pg-sql").value = sql; return run(); }, perguntas: PERGUNTAS };
}
