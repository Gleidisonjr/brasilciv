// Formatação dos números e das datas do painel de conjuntura (pt-BR).
const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

export function num(v, d = 2) {
  if (v == null || Number.isNaN(v)) return "–";
  return v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });
}

/** Valor com a unidade. curto = rótulo de eixo (sem unidade longa). */
export function fmtVal(v, unidade, d = 2, curto = false) {
  if (v == null) return "–";
  if (unidade === "vagas") {
    const s = Math.abs(v) >= 1000 && curto ? `${num(v / 1000, Math.abs(v) >= 1e5 ? 0 : 1)} mil` : num(v, 0);
    return curto ? s : `${s} vagas`;
  }
  if (curto) return num(v, d);
  if (unidade === "%" || unidade === "p.p.") return `${num(v, d)}${unidade === "%" ? "%" : " p.p."}`;
  if (unidade === "% a.a.") return `${num(v, d)}% a.a.`;
  if (unidade === "R$/US$") return `R$ ${num(v, d)}`;
  if (unidade === "R$ bilhões") return `R$ ${num(v, d)} bi`;
  return num(v, d);
}

/** Variação com sinal explícito. */
export function fmtDelta(v, unidade) {
  if (v == null) return "–";
  const s = v > 0 ? "+" : v < 0 ? "−" : "±";
  const a = Math.abs(v);
  if (unidade === "p.p.") return `${s}${num(a, 2)} p.p.`;
  if (unidade === "%") return `${s}${num(a, 1)}%`;
  if (unidade === "vagas") return `${s}${num(a, 0)} vagas`;
  if (unidade === "R$/US$") return `R$ ${num(v, 4)}`;
  return `${s}${num(a, 2)}`;
}

/** 'AAAA-MM' → 'out/2026'; 'AAAATn' → '3º tri/2026'. curto: 'out/26'. */
export function fmtData(d, serie, curto = false) {
  if (!d) return "–";
  const t = /^(\d{4})T(\d)$/.exec(d);
  if (t) return curto ? `${t[2]}T/${t[1].slice(2)}` : `${t[2]}º tri/${t[1]}`;
  const m = /^(\d{4})-(\d{2})$/.exec(d);
  if (m) return `${MESES[+m[2] - 1]}/${curto ? m[1].slice(2) : m[1]}`;
  return d;
}

/** Primeira data visível para um período ('12m', '24m', '5a', 'tudo') a partir da última data. */
export function desdePeriodo(ultima, periodo) {
  const meses = { "12m": 12, "24m": 24, "5a": 60 }[periodo];
  if (!meses || !ultima) return null;
  const t = /^(\d{4})T(\d)$/.exec(ultima);
  if (t) {
    const q = +t[1] * 4 + (+t[2] - 1) - meses / 3 + 1;
    return `${Math.floor(q / 4)}T${(q % 4) + 1}`;
  }
  const [a, mm] = ultima.split("-").map(Number);
  const k = a * 12 + (mm - 1) - meses + 1;
  return `${Math.floor(k / 12)}-${String((k % 12) + 1).padStart(2, "0")}`;
}
