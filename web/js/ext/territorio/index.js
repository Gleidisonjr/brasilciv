// Atalhos do menu Território: as lentes de ambiente, clima e energia que mais se usam e a camada de usinas planejadas.
// Não é um painel. A casca lê app.atalhosTerritorio (lista) e monta o menu:
//   [{id, tema: "ambiente" | "clima" | "energia", nome, dica, icone, lente? , abrir()}]
const LISTA = [
  ["ambiente", "native_veg"], ["ambiente", "prodes_acum"], ["ambiente", "focos_2026"], ["ambiente", "unidades_conservacao"], ["ambiente", "terras_indigenas"],
  ["clima", "climate"], ["clima", "chuva_anomalia_2026"], ["clima", "temp_anomalia_2026"], ["clima", "desastres_reconhecidos"], ["clima", "adapta_estresse_hidrico"],
  ["energia", "gd_kw_mil_hab"], ["energia", "tarifa_residencial"], ["energia", "consumo_mwh_hab_uf"], ["energia", "irradiacao_solar"], ["energia", "vento_100m"],
];

export function install(app) {
  const lista = LISTA.map(([tema, id]) => {
    const l = app.lensById.get(id);
    return l && { id: `lente:${id}`, tema, nome: l.name, dica: l.description || "", icone: l.icon || "layers", lente: id, abrir: () => app.setLens(id) };
  }).filter(Boolean);
  lista.push({ id: "camada:usinas", tema: "energia", nome: "Usinas planejadas", icone: "r-solar",
    dica: "Usinas com outorga da ANEEL que ainda não operam: cheias em construção, vazadas ainda não iniciadas",
    abrir: () => app.ui.setMapToggle("usinas", !app.ui.mapToggles().find((t) => t.id === "usinas")?.on) });
  app.atalhosTerritorio = lista;
  app.emit("atalhos", { tema: "territorio" });
}
