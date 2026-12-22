// Dicas de primeira vez: uma frase quando um painel abre pela primeira vez (lembrada em localStorage). Dispensável.
//   app.dicas.texto(id)      a frase de um painel ("agro" ou "btn-agro")
//   app.dicas.mostrar(id)    mostra agora, mesmo se já foi vista
//   app.dicas.marcarVista(id), app.dicas.esquecer()
//   evento "dica" {id, texto}: antes de mostrar; quem devolver true fica responsável por exibir (o cartão não aparece).
import { esc } from "../../format.js";
import { ico } from "../../ui/icones.js";
import { PAINEIS } from "./passos.js";

const CHAVE = "brasilciv.dicas.v1";
const ler = () => { try { const v = JSON.parse(localStorage.getItem(CHAVE) || "[]"); return new Set(Array.isArray(v) ? v : []); } catch { return new Set(); } };

export function createDicas(app, { ocupado }) {
  const vistas = ler();
  let el = null, atual = null;
  const grava = () => { try { localStorage.setItem(CHAVE, JSON.stringify([...vistas])); } catch { /* modo privado */ } };
  const chave = (id) => (String(id).startsWith("btn-") ? String(id) : `btn-${id}`);
  const texto = (id) => PAINEIS[chave(id)]?.[1] || "";
  function marcarVista(id) { vistas.add(chave(id)); grava(); }
  function fechar() { el?.remove(); el = null; atual = null; }
  function mostrar(id) {
    const k = chave(id), t = texto(k);
    if (!t) return false;
    marcarVista(k);
    if (app.emit("dica", { id: k.slice(4), texto: t })) return true;
    fechar();
    atual = k;
    el = document.createElement("div");
    el.className = "panel dica";
    el.setAttribute("role", "status");
    el.innerHTML = `<p><b>${esc(PAINEIS[k][0])}.</b> ${esc(t)}</p><button type="button" class="icon-btn" aria-label="Dispensar a dica">${ico("fechar", 16)}</button>`;
    el.querySelector("button").onclick = fechar;
    document.body.appendChild(el);
    return true;
  }
  app.nav?.aoMudar((b, aberto) => {
    if (!aberto) { if (atual === b.id) fechar(); return; }
    if (ocupado() || !PAINEIS[b.id] || vistas.has(b.id)) return;
    mostrar(b.id);
  });
  return { texto, mostrar, marcarVista, fechar, get aberta() { return atual; }, esquecer() { vistas.clear(); grava(); } };
}
