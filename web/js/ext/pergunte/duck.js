// DuckDB-WASM carregado sob demanda do jsDelivr (nada é baixado até o painel abrir pela primeira vez).
// A tabela `municipios` é montada a partir de data/counties.json (as mesmas colunas, mais `regiao`), então sempre
// acompanha os dados do site. Depois da carga o acesso externo do DuckDB é desligado: as consultas só enxergam
// a tabela local.
import { REGIAO } from "./perguntas.js";

export const DUCKDB_VERSION = "1.32.0";
export const DUCKDB_ESM = `https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@${DUCKDB_VERSION}/+esm`;

function csvCell(v) {
  if (v == null || (typeof v === "number" && !Number.isFinite(v))) return "";
  const s = String(v);
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

/** counties.json → CSV (texto) com a coluna extra `regiao` (pelo 1º dígito do código IBGE). */
export function countiesCsv(doc) {
  const cols = doc.columns;
  const gi = cols.indexOf("geoid");
  const lines = [[...cols, "regiao"].map(csvCell).join(",")];
  for (const r of doc.rows) lines.push([...r.map(csvCell), csvCell(REGIAO[String(r[gi])[0]] || null)].join(","));
  return lines.join("\n");
}

let dbPromise = null;

/** Abre o DuckDB e cria a tabela. Devolve {db, conn, columns: [{name, type}], ms}. */
export function openDb(doc, { esm = DUCKDB_ESM } = {}) {
  if (dbPromise) return dbPromise;
  dbPromise = (async () => {
    const t0 = performance.now();
    const duckdb = await import(/* @vite-ignore */ esm);
    const bundle = await duckdb.selectBundle(duckdb.getJsDelivrBundles());
    const workerUrl = URL.createObjectURL(new Blob([`importScripts("${bundle.mainWorker}");`], { type: "text/javascript" }));
    const worker = new Worker(workerUrl);
    const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), worker);
    await db.instantiate(bundle.mainModule, bundle.pthreadWorker);
    URL.revokeObjectURL(workerUrl);
    await db.registerFileText("municipios.csv", countiesCsv(doc));
    const conn = await db.connect();
    const types = ["geoid", "cbsa", "name", "state", "perfil", "regiao"].filter((c) => c === "regiao" || doc.columns.includes(c));
    await conn.query(`CREATE TABLE municipios AS SELECT * FROM read_csv('municipios.csv', header = true, auto_detect = true,
      sample_size = -1, types = {${types.map((c) => `'${c}': 'VARCHAR'`).join(", ")}})`);
    try {
      await conn.query("SET enable_external_access = false");
    } catch {
      /* versões sem essa opção: segue igual */
    }
    const desc = await conn.query("DESCRIBE municipios");
    const columns = desc.toArray().map((r) => ({ name: String(r.column_name), type: String(r.column_type) }));
    return { db, conn, columns, ms: performance.now() - t0 };
  })();
  dbPromise.catch(() => { dbPromise = null; });
  return dbPromise;
}

const plain = (v) => {
  if (typeof v === "bigint") return Number(v);
  if (v && typeof v === "object" && typeof v.valueOf === "function" && typeof v.valueOf() !== "object") return plain(v.valueOf());
  return v;
};

/** Roda uma consulta e devolve {columns, rows (arrays de valores JS), ms}. */
export async function runQuery(conn, sql) {
  const t0 = performance.now();
  const res = await conn.query(sql);
  const columns = res.schema.fields.map((f) => f.name);
  const rows = res.toArray().map((r) => columns.map((c) => plain(r[c])));
  return { columns, rows, ms: performance.now() - t0 };
}
