// Energia: camada opcional "Usinas planejadas" com as usinas outorgadas pela ANEEL que ainda não operam (SIGA: em
// construção ou com construção não iniciada), de web/data/energia_usinas.json (pipeline_br/energia_br.py).
// Desligada por padrão; o arquivo só é baixado quando a chave é ligada. Círculo vazado = construção não iniciada,
// cheio = em construção; área proporcional à potência outorgada (MW). As lentes de energia (geração distribuída,
// tarifa, consumo, sol e vento) ficam no grupo "Energia" do menu de lentes e não precisam deste módulo.
import { esc } from "../../format.js";

const COR = { solar: "#f2c230", eolica: "#7fd3f0", hidro: "#3b82d6", termica: "#d9603b", nuclear: "#b45fd6", outra: "#bbbbbb" };
const NOME = { solar: "Solar fotovoltaica", eolica: "Eólica", hidro: "Hidrelétrica", termica: "Termelétrica", nuclear: "Nuclear", outra: "Outra" };
const SIGLA = { UFV: "usina fotovoltaica", EOL: "usina eólica", UHE: "usina hidrelétrica", PCH: "pequena central hidrelétrica",
  CGH: "central geradora hidrelétrica", UTE: "usina termelétrica", UTN: "usina termonuclear" };

const fmtMW = (v) => (v >= 1000 ? `${(v / 1000).toLocaleString("pt-BR", { maximumFractionDigits: 2 })} GW`
  : `${v.toLocaleString("pt-BR", { maximumFractionDigits: v < 10 ? 1 : 0 })} MW`);

export function install(app) {
  const on = { usinas: false };
  let doc = null;
  let state = "idle"; // idle → loading → ready | missing
  let ver = 0;

  function ensure() {
    if (state !== "idle") return;
    state = "loading";
    app.loadData("energia_usinas").then((d) => {
      doc = d;
      state = d ? "ready" : "missing";
      ver++;
      app.requestDraw();
    }, (err) => {
      state = "missing";
      console.warn("energia: falha ao carregar energia_usinas.json", err);
    });
  }

  // raio em px de tela: √MW, limitado, e cresce um pouco com o zoom
  const radiusPx = (u, Rpx) => Math.max(2, Math.min(14, Math.sqrt(u.mw) * 0.28)) * Math.max(0.7, Math.min(1.8, Rpx / 14));

  const layer = {
    id: "energia_usinas", z: 62, minRpx: 1,
    visible: () => {
      if (!on.usinas) return false;
      ensure();
      return !!doc?.usinas?.length;
    },
    sig: () => `u${ver}`,
    draw(ctx, vp, w, o) {
      const s = vp.s;
      const lw = Math.max(1, Math.min(2, o.Rpx * 0.06)) / s;
      // maiores primeiro, para as pequenas ficarem por cima
      for (const u of doc.usinas) {
        const r = radiusPx(u, o.Rpx) / s;
        ctx.beginPath();
        ctx.arc(u.x, u.y, r, 0, Math.PI * 2);
        const cor = COR[u.tipo] || COR.outra;
        if (u.fase === "Construção") {
          ctx.fillStyle = cor;
          ctx.globalAlpha = 0.85;
          ctx.fill();
          ctx.globalAlpha = 1;
        }
        ctx.lineWidth = lw * 1.8;
        ctx.strokeStyle = "rgba(15,15,20,.75)";
        ctx.stroke();
        ctx.lineWidth = lw;
        ctx.strokeStyle = cor;
        ctx.stroke();
      }
    },
    hit(x, y, Rpx) {
      if (!doc?.usinas) return null;
      const s = Rpx / app.w.grid.R;
      for (let k = doc.usinas.length - 1; k >= 0; k--) {
        const u = doc.usinas[k];
        const r = Math.max(radiusPx(u, Rpx), 4) / s;
        if ((u.x - x) ** 2 + (u.y - y) ** 2 <= r * r) return u;
      }
      return null;
    },
    tooltip(u) {
      const fase = u.fase === "Construção" ? "em construção" : "construção não iniciada";
      return [
        `<b>${esc(u.nome)}</b> <span class="muted">${esc(u.mun || "")}</span>`,
        `${esc(NOME[u.tipo] || u.tipo)} · ${esc(SIGLA[u.sigla] || u.sigla)} · <b>${esc(fmtMW(u.mw))}</b> outorgados`,
        `Fase: ${esc(fase)} · fonte: ${esc(u.fonte || "")}`,
        `<span class="muted">Dado oficial: ANEEL, SIGA (${esc(doc?.vintage || "")}). Outorga não garante que a usina será construída.</span>`,
      ].join("<br>");
    },
  };
  app.registerStaticLayer(layer);
  app.ui.addMapToggle({
    id: "usinas", label: "Usinas planejadas", icon: "r-solar", default: false,
    title: "Usinas com outorga da ANEEL ainda não em operação (SIGA): cheio = em construção, vazado = construção não iniciada; cor = fonte, tamanho = potência",
    get: () => on.usinas,
    set: (v) => {
      on.usinas = !!v;
      app.requestDraw();
    },
  });
  app.energia = { on, layer, get doc() { return doc; } };
}
