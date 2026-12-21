// Camada opcional de terras indígenas (FUNAI) e unidades de conservação (CNUC, sem APAs): contornos dissolvidos em km do
// mapa, de web/data/territorios.json (pipeline_br/ambiente_br.py). O arquivo só é baixado quando a chave é ligada.
// Com uma lente ativa, só os contornos aparecem (a lente é dona da cor dos hexes).
const STYLE = {
  ti: { fill: "rgba(222,150,70,.20)", halo: "rgba(60,30,5,.45)", stroke: "rgba(250,190,110,.95)" },
  uc: { fill: "rgba(80,175,95,.20)", halo: "rgba(10,45,15,.45)", stroke: "rgba(150,225,140,.95)" },
};

export function makeTerritorios(app, on) {
  let paths = null;
  let state = "idle"; // idle → loading → ready | missing
  let ver = 0;
  function build(d) {
    paths = (d?.layers || []).filter((l) => STYLE[l.id]).map((l) => {
      const p = new Path2D();
      for (const r of l.rings) {
        p.moveTo(r[0], r[1]);
        for (let k = 2; k < r.length; k += 2) p.lineTo(r[k], r[k + 1]);
        p.closePath();
      }
      return { id: l.id, path: p };
    });
    ver++;
  }
  function ensure() {
    if (state !== "idle") return;
    state = "loading";
    app.loadData("territorios").then((d) => {
      state = d ? "ready" : "missing";
      if (d) build(d);
      app.requestDraw();
    }, (err) => {
      state = "missing";
      console.warn("territorios: falha ao carregar", err);
    });
  }
  return {
    id: "territorios", z: 59, minRpx: 1,
    visible: () => {
      if (!on.territorios) return false;
      ensure();
      return !!paths && paths.length > 0;
    },
    sig: () => `t${ver}`,
    draw(ctx, vp, w, o) {
      const s = vp.s;
      ctx.lineJoin = "round";
      for (const l of paths) {
        const st = STYLE[l.id];
        if (!o.lens) {
          ctx.fillStyle = st.fill;
          ctx.fill(l.path, "evenodd");
        }
        ctx.strokeStyle = st.halo;
        ctx.lineWidth = Math.max(2, Math.min(3.4, o.Rpx * 0.09)) / s;
        ctx.stroke(l.path);
        ctx.strokeStyle = st.stroke;
        ctx.lineWidth = Math.max(1, Math.min(1.8, o.Rpx * 0.05)) / s;
        ctx.stroke(l.path);
      }
    },
  };
}
