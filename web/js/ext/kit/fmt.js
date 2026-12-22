// Formatação única dos painéis, em português do Brasil. Regra: vírgula decimal, "mil/mi/bi/tri", "–" quando não há
// dado (nunca zero no lugar de ausência) e o sinal de menos tipográfico nas variações.
import { esc as escBase, compact } from "../../format.js";

const ok = (v) => v != null && typeof v === "number" && Number.isFinite(v);
const cache = new Map();
function nf(min, max) {
  const k = `${min}|${max}`;
  if (!cache.has(k)) cache.set(k, new Intl.NumberFormat("pt-BR", { minimumFractionDigits: min, maximumFractionDigits: max }));
  return cache.get(k);
}

export const esc = (s) => escBase(s ?? "");
/** Número com casas fixas: num(1234.5, 1) → "1.234,5". */
export const num = (v, d = 0) => (ok(v) ? nf(d, d).format(v) : "–");
/** Número com até `d` casas (sem zeros à direita). */
export const ate = (v, d = 2) => (ok(v) ? nf(0, d).format(v) : "–");
export const int = (v) => (ok(v) ? nf(0, 0).format(Math.round(v)) : "–");
/** Fração → porcentagem: pct(0.253) → "25,3%". */
export const pct = (v, d = 1) => (ok(v) ? `${nf(d, d).format(v * 100)}%` : "–");
/** Valor que já vem em porcentagem: pctv(25.3) → "25,3%". */
export const pctv = (v, d = 1) => (ok(v) ? `${nf(d, d).format(v)}%` : "–");
/** Com sinal explícito: sinal(-3, int) → "−3". */
export const sinal = (v, f = int) => (ok(v) ? `${v > 0 ? "+" : v < 0 ? "−" : ""}${f(Math.abs(v))}` : "–");

/** 1.234.567 → "1,2 mi" (o mesmo formato da barra do topo e das lentes). */
export const compacto = (v) => (ok(v) ? compact(v).replace(" ", "\u00a0") : "–");
/** Reais em formato compacto: "R$ 39,1 bi". */
export const reais = (v) => (ok(v) ? `R$\u00a0${compacto(v)}` : "–");
/** Reais com casas fixas: brl(3141.56) → "R$ 3.142". */
export const brl = (v, d = 0) => (ok(v) ? `R$\u00a0${num(v, d)}` : "–");
/** Reais em milhões ou bilhões. */
export const brlMi = (v) => (!ok(v) ? "–" : Math.abs(v) >= 1e12 ? `R$\u00a0${ate(v / 1e12, 2)}\u00a0tri` : Math.abs(v) >= 1e9 ? `R$\u00a0${ate(v / 1e9, 1)}\u00a0bi` : `R$\u00a0${ate(v / 1e6, Math.abs(v) >= 1e8 ? 0 : 1)}\u00a0mi`);
export const usd = (v) => {
  if (!ok(v)) return "–";
  const a = Math.abs(v);
  return a >= 1e9 ? `US$\u00a0${num(v / 1e9, 2)}\u00a0bi` : a >= 1e6 ? `US$\u00a0${num(v / 1e6, 1)}\u00a0mi` : a >= 1e3 ? `US$\u00a0${num(v / 1e3, 0)}\u00a0mil` : `US$\u00a0${num(v, 0)}`;
};
export const ord = (n) => `${int(n)}º`;

/** Busca sem acento nem caixa. */
export const semAcento = (s) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

export function mediana(xs) {
  const v = xs.filter(ok).sort((a, b) => a - b);
  if (!v.length) return null;
  const k = v.length >> 1;
  return v.length % 2 ? v[k] : (v[k - 1] + v[k]) / 2;
}
