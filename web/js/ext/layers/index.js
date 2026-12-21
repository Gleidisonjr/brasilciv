// Map-art extension: tile improvements (Interstates and major highways, railroads, ports, airports),
// military forts and restricted ground, wonders and protected land, and freight trade routes, each as a static layer
// drawn into the cached map (nothing animates; an idle map draws no frames), with a switch in the "Map" menu.
//
// Data: infrastructure.json, military.json, wonders.json and trade.json (loaded eagerly by main.js right after the
// first frame; app.loadData returns the same promise). A missing file (null) leaves its layers off and their switches
// harmless. Defaults: roads, rail, ports & airports, military and wonders on (roads, rail and hubs only from the region
// view in: see each layer's minRpx), trade routes off.
import { createModel } from "./model.js";
import { makeLayers } from "./layers.js";
import { tips } from "./tips.js";
import { makeTerritorios } from "./territorios.js";

const TOGGLES = [
  { id: "roads", label: "Rodovias", icon: "t-road", def: true, title: "Rodovias federais do SNV/DNIT: duplicadas, pavimentadas e não pavimentadas", layers: ["roads"] },
  { id: "rail", label: "Ferrovias", icon: "t-rail", def: true, title: "Ferrovias do Ministério dos Transportes / Infra S.A., por situação de operação", layers: ["rail"] },
  { id: "hubs", label: "Portos e aeroportos", icon: "d-harbor", def: true, title: "Portos (movimentação ANTAQ) e aeroportos (passageiros ANAC)", layers: ["hubs"] },
  { id: "power", label: "Energia", icon: "i-utilities", def: false, title: "Linhas de transmissão e subestações do Sistema Interligado Nacional (EPE)", layers: ["power"], lazy: "power" },
  { id: "wonders", label: "Maravilhas", icon: "w-landmark", def: true, title: "Parques nacionais mais visitados, melhores universidades e patrimônios mundiais da UNESCO", layers: ["wonders", "protected", "plates"] },
  { id: "territorios", label: "Terras indígenas e UCs", icon: "w-park", def: false, title: "Contornos das terras indígenas (FUNAI, laranja) e das unidades de conservação sem APAs (CNUC, verde)", layers: ["territorios"] },
  // Militar e rotas de comércio do usaciv ainda não têm dados do Brasil.
];

export function install(app) {
  const model = createModel(app.w);
  const on = Object.fromEntries(TOGGLES.map((t) => [t.id, t.def]));
  const layers = makeLayers(model, on, { tips, app });
  for (const l of layers) app.registerStaticLayer(l);
  app.registerStaticLayer(makeTerritorios(app, on));

  for (const t of TOGGLES) {
    app.ui.addMapToggle({
      id: t.id, label: t.label, icon: t.icon, title: t.title, default: t.def,
      get: () => on[t.id],
      set: (v) => {
        on[t.id] = !!v;
        if (t.lazy && v) loadLazy(t.lazy);
        app.requestDraw();
      },
    });
  }

  const apply = (name, data) => {
    model.setData(name, data);
    app.requestDraw();
  };
  // brasilciv: arquivos de camadas opcionais (power.json) só são baixados quando a camada é ligada
  const lazyDone = new Set();
  function loadLazy(name) {
    if (lazyDone.has(name)) return;
    lazyDone.add(name);
    app.loadData(name).then((d) => apply(name, d), (err) => console.warn(`map layers: ${name} failed to load`, err));
  }
  for (const t of TOGGLES) if (t.lazy && on[t.id]) loadLazy(t.lazy);
  for (const name of ["infrastructure", "wonders"]) { // military e trade: ainda sem dados do Brasil
    if (app.data[name] !== undefined) apply(name, app.data[name]);
    else app.loadData(name).then((d) => apply(name, d), (err) => console.warn(`map layers: ${name} failed to load`, err));
  }

  // For debugging and the gallery: the model and switches.
  app.mapArt = { model, on, layers };
}
