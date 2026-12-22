// Gera os PDFs de exemplo do relatório (docs/exemplos/) fora do navegador, com o mesmo código do site.
// Uso: npm install --prefix /tmp/jspdf jspdf@4.2.1
//      node tools/relatorio_exemplos.mjs /tmp/jspdf/node_modules/jspdf/dist/jspdf.node.js [5103403 SP ...]
// Argumentos depois do caminho do jsPDF: códigos IBGE de municípios ou siglas de UF (padrão: Cuiabá-MT e SP).
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { montarRelatorio, linhas } from "../web/js/ext/relatorio/dados.js";
import { gerarPDF } from "../web/js/ext/relatorio/pdf.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const [jspdfPath, ...alvos] = process.argv.slice(2);
if (!jspdfPath) { console.error("informe o caminho de jspdf.node.js"); process.exit(1); }
const { jsPDF } = createRequire(import.meta.url)(jspdfPath);
const J = (p) => JSON.parse(readFileSync(join(ROOT, "web", "data", p), "utf8"));
const rows = linhas(J("counties.json"));
const sources = J("sources.json");
const hoje = new Date(2026, 11, 21);
const out = join(ROOT, "docs", "exemplos");
mkdirSync(out, { recursive: true });
const lista = alvos.length ? alvos : ["5103403", "SP"];
for (const a of lista) {
  const alvo = /^\d{7}$/.test(a) ? { kind: "muni", geoid: a } : { kind: "uf", uf: a.toUpperCase() };
  const uf = alvo.kind === "uf" ? alvo.uf : rows.find((r) => r.geoid === a).state;
  const t0 = Date.now();
  const rel = montarRelatorio({ rows, sources, ufDoc: J(`relatorio/${uf}.json`), alvo, hoje });
  const doc = gerarPDF(jsPDF, rel, {});
  const nome = `relatorio_${alvo.kind === "uf" ? uf : `${rel.meta.nome.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\W+/g, "_")}_${uf}`}.pdf`;
  writeFileSync(join(out, nome), Buffer.from(doc.output("arraybuffer")));
  console.log(`${nome}: ${doc.getNumberOfPages()} páginas, ${Date.now() - t0} ms`);
}
