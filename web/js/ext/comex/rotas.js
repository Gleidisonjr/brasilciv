// Camada de rotas de exportação: arcos das principais URFs (portos, aeroportos e pontes de fronteira onde a mercadoria
// sai do país) até os principais países de destino. Os países ficam na borda do mapa, na direção geográfica aproximada
// (rumo inicial do círculo máximo a partir do centro do Brasil): é um diagrama de fluxos, não a rota real do navio.
// Largura do arco ∝ raiz do valor (área ∝ valor). Desligada por padrão.
import { esc } from "../../format.js";

const usd = (v) => (v >= 1e9 ? `US$ ${(v / 1e9).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} bi`
  : `US$ ${(v / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 0 })} mi`);

/** Ponto de controle da curva: deslocado para o lado, proporcional ao comprimento. */
function ctrl(x0, y0, x1, y1, bow = 0.18) {
  const mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
  const dx = x1 - x0, dy = y1 - y0;
  return [mx - dy * bow, my + dx * bow];
}

function sample(a, n = 24) {
  const pts = [];
  for (let k = 0; k <= n; k++) {
    const t = k / n, u = 1 - t;
    pts.push([u * u * a.x0 + 2 * u * t * a.cx + t * t * a.x1, u * u * a.y0 + 2 * u * t * a.cy + t * t * a.y1]);
  }
  return pts;
}

export function makeRotasLayer(app, st) {
  let cache = { key: null, arcs: [] };
  const arcs = () => {
    const d = st.data;
    if (!d) return [];
    const key = st.period;
    if (cache.key === key) return cache.arcs;
    const r = d.rotas;
    const list = (r.arcos[key] || []).map(([u, p, v]) => {
      const U = r.urfs[u], P = r.paises[p];
      if (!U || !P) return null;
      const [cx, cy] = ctrl(U.x, U.y, P.x, P.y);
      const a = { urf: u, pais: p, v, x0: U.x, y0: U.y, x1: P.x, y1: P.y, cx, cy };
      a.pts = sample(a);
      return a;
    }).filter(Boolean).sort((a, b) => a.v - b.v);
    const vmax = Math.max(1, ...list.map((a) => a.v));
    for (const a of list) a.wpx = 1.2 + 9 * Math.sqrt(a.v / vmax);
    cache = { key, arcs: list };
    return list;
  };

  // Rótulos dos países em espaço de tela (sobreposição redesenhada a cada quadro): do maior para o menor valor; um
  // rótulo que colidiria com outro sobe/desce uma linha, ou fica só o ponto.
  app.registerOverlay({
    id: "comex-rotas-rotulos", z: 60, space: "screen",
    draw(ctx, cam) {
      if (!st.on || !st.data) return;
      const d = st.data, list = arcs(), byP = new Map();
      for (const a of list) byP.set(a.pais, (byP.get(a.pais) || 0) + a.v);
      ctx.font = "600 12px system-ui, sans-serif";
      ctx.textBaseline = "middle";
      const placed = [], lh = 19;
      const hits = (r) => placed.some((q) => r.x0 < q.x1 && r.x1 > q.x0 && r.y0 < q.y1 && r.y1 > q.y0);
      for (const [p, v] of [...byP].sort((a, b) => b[1] - a[1])) {
        const P = d.rotas.paises[p];
        const [sx, sy] = cam.toScreen(P.x, P.y);
        const txt = `${d.paises[p]?.[0] || p} · ${usd(v)}`;
        const tw = ctx.measureText(txt).width;
        const x = sx - tw / 2;
        for (const k of [0, 1, -1, 2, -2, 3, -3]) {
          const y = sy + k * lh;
          const r = { x0: x - 4, x1: x + tw + 4, y0: y - lh / 2 + 1, y1: y + lh / 2 - 1 };
          if (hits(r)) continue;
          placed.push(r);
          ctx.fillStyle = "rgba(16,22,30,.85)";
          ctx.fillRect(r.x0, r.y0, r.x1 - r.x0, r.y1 - r.y0);
          ctx.fillStyle = "#fff3cf";
          ctx.fillText(txt, x, y);
          break;
        }
      }
    },
  });

  return {
    id: "comex-rotas", z: 86, minRpx: 0,
    visible: () => !!st.on && !!st.data,
    sig: () => `${st.period}:${st.hl || ""}`,
    draw(ctx, vp) {
      const s = vp.s, d = st.data, list = arcs();
      ctx.lineCap = "round";
      for (const a of list) {
        const dim = st.hl && st.hl !== a.urf && st.hl !== a.pais;
        ctx.globalAlpha = dim ? 0.18 : 0.85;
        ctx.beginPath();
        ctx.moveTo(a.x0, a.y0);
        ctx.quadraticCurveTo(a.cx, a.cy, a.x1, a.y1);
        ctx.strokeStyle = "rgba(20,14,6,.55)";
        ctx.lineWidth = (a.wpx + 2) / s;
        ctx.stroke();
        ctx.strokeStyle = "#f0c661";
        ctx.lineWidth = a.wpx / s;
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
      // URFs (pontos) e países (rótulos)
      const used = new Set(list.map((a) => a.urf));
      for (const u of used) {
        const U = d.rotas.urfs[u];
        ctx.beginPath();
        ctx.arc(U.x, U.y, 4 / s, 0, Math.PI * 2);
        ctx.fillStyle = "#fff3cf";
        ctx.strokeStyle = "#3a2a10";
        ctx.lineWidth = 1.5 / s;
        ctx.fill();
        ctx.stroke();
      }
      for (const P of Object.values(d.rotas.paises)) if (list.some((a) => d.rotas.paises[a.pais] === P)) {
        ctx.beginPath();
        ctx.arc(P.x, P.y, 3 / s, 0, Math.PI * 2);
        ctx.fillStyle = "#f0c661";
        ctx.fill();
      }
    },
    hit(x, y, Rpx) {
      const s = Rpx / app.w.grid.R;
      const tol = 7 / s;
      let best = null, bd = Infinity;
      for (const a of arcs()) {
        for (let k = 1; k < a.pts.length; k++) {
          const [ax, ay] = a.pts[k - 1], [bx, by] = a.pts[k];
          const vx = bx - ax, vy = by - ay;
          const t = Math.max(0, Math.min(1, ((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy || 1)));
          const dd = Math.hypot(x - (ax + vx * t), y - (ay + vy * t));
          if (dd < tol + a.wpx / s / 2 && dd < bd) { bd = dd; best = a; }
        }
      }
      return best ? { kind: "comex-rota", data: best } : null;
    },
    tooltip(it) {
      const a = it.data, d = st.data;
      const U = d.rotas.urfs[a.urf], P = d.paises[a.pais];
      const tot = U.total?.[st.period] || 0;
      return `<b>${esc(U.nome)} → ${esc(P?.[0] || a.pais)}</b><br>${usd(a.v)} exportados (${esc(d.periodos[st.period])})` +
        (tot ? `, ${((a.v / tot) * 100).toLocaleString("pt-BR", { maximumFractionDigits: 0 })}% do que saiu por esta URF` : "") +
        `<br><span class="muted">Via principal: ${esc(U.via)}. Dado oficial (ComexStat); a posição do país é só a direção.</span>`;
    },
  };
}
