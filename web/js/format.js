// Formato brasileiro: vírgula decimal, "mil", "mi", "bi", "tri".
const dec = (s) => s.replace(".", ",");
export function compact(n) {
  if (n == null || Number.isNaN(n)) return "–";
  const a = Math.abs(n);
  if (a >= 1e12) return dec((n / 1e12).toFixed(a >= 1e13 ? 1 : 2)) + " tri";
  if (a >= 1e9) return dec((n / 1e9).toFixed(a >= 1e11 ? 0 : 1)) + " bi";
  if (a >= 1e6) return dec((n / 1e6).toFixed(a >= 1e8 ? 0 : 1)) + " mi";
  if (a >= 1e3) return dec((n / 1e3).toFixed(a >= 1e5 ? 0 : 1).replace(/\.0$/, "")) + " mil";
  return String(Math.round(n));
}

export const money = (n) => (n == null ? "–" : "R$ " + compact(n));
export const dollars = (n) => (n == null ? "–" : "R$ " + Math.round(n).toLocaleString("pt-BR"));
export const int = (n) => (n == null ? "–" : Math.round(n).toLocaleString("pt-BR"));
export const pct = (x, d = 1) => (x == null ? "–" : dec((x * 100).toFixed(d)) + "%");

// Nos blocos de rendimento o ícone já diz que é dinheiro: sem "R$" para caber em uma linha.
export function yieldValue(y, v) {
  return compact(v);
}

export function popShort(n) {
  if (n >= 9.95e6) return Math.round(n / 1e6) + " mi";
  if (n >= 999500) return dec((n / 1e6).toFixed(1)) + " mi";
  if (n >= 1e3) return Math.round(n / 1e3) + " mil";
  return String(Math.round(n || 0));
}

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
