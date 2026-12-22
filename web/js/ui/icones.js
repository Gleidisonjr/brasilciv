// Ícones de linha da casca (menus, navegação do celular, seletor de lentes): 24×24, traço de 1,7 na cor do texto.
// O conjunto de icons.js continua sendo o do mapa (cidades, recursos); aqui ficam só os da interface.
const P = {
  mapa: "M3 6.5 9 4l6 2.5L21 4v13.5L15 20l-6-2.5L3 20zM9 4v13.5M15 6.5V20",
  hexes: "M12 2.8 19.8 7.3v9.4L12 21.2 4.2 16.7V7.3zM12 8.2l3.3 1.9v3.8L12 15.8l-3.3-1.9v-3.8z",
  lentes: "M12 3.5 21 8l-9 4.5L3 8zM3.6 12.3 12 16.5l8.4-4.2M3.6 16.4 12 20.5l8.4-4.1",
  municipio: "M12 21.2s6.8-6.3 6.8-11.4a6.8 6.8 0 1 0-13.6 0C5.2 14.9 12 21.2 12 21.2zM12 12.2a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
  paineis: "M4 20V10M9.3 20V4M14.7 20v-7M20 20V7.5",
  mais: "M5 7h14M5 12h14M5 17h14",
  historias: "M12 6.4C9.6 4.6 6.6 4.2 3.5 4.8v13.4c3.1-.6 6.1-.2 8.5 1.6 2.4-1.8 5.4-2.2 8.5-1.6V4.8c-3.1-.6-6.1-.2-8.5 1.6zM12 6.4v13.4",
  tour: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM15.8 8.2l-2.2 5.4-5.4 2.2 2.2-5.4z",
  tempo: "M4.2 9A8.6 8.6 0 1 1 3.5 13M4 4.4V9h4.6M12 7.8V12l3 2",
  pergunta: "M4 5h16v11.5h-8.6L7 20.4v-3.9H4zM9.9 9a2.2 2.2 0 1 1 3.2 2c-.7.3-1.1.7-1.1 1.4M12 14.4v.1",
  conjuntura: "M3.5 17.5 9 11.6l3.6 3.4 7.4-8.3M15.2 6.2h5v5",
  regional: "M4 4h7v7H4zM13 4h7v4.4h-7zM13 11h7v9h-7zM4 13.6h7V20H4z",
  trabalho: "M3.5 8h17v11.5h-17zM8.8 8V5.2h6.4V8M3.5 12.8h17M12 12v2",
  agro: "M12 21V9M12 13c-3.6 0-5.6-2-5.8-5.4C9.8 7.6 12 9.6 12 13zM12 10.4c0-3.4 2.2-5.6 5.8-5.8 0 3.6-2.2 5.8-5.8 5.8zM12 18.4c-3.4 0-5.2-1.6-5.6-4.6 3.4 0 5.6 1.4 5.6 4.6z",
  comex: "M3 15.4h18l-2.4 4.4H5.8zM5.6 15.2V10h12.8v5.2M9.2 10V5.6h5.6V10M12 5.6V3",
  receitas: "M4 20h16M5.5 17V11M10 17v-6M14 17v-6M18.5 17v-6M3.8 8.4 12 3.8l8.2 4.6z",
  gasto: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 6.6v10.8M14.8 9.2c-.6-.8-1.6-1.2-2.8-1.2-1.6 0-2.8.7-2.8 1.9 0 2.9 5.8 1.3 5.8 4.2 0 1.2-1.3 2-3 2-1.3 0-2.5-.5-3.1-1.4",
  demografia: "M9 11a3.2 3.2 0 1 0 0-6.4A3.2 3.2 0 0 0 9 11zM2.8 19.5c.2-3.6 2.6-5.7 6.2-5.7s6 2.1 6.2 5.7M15.8 5a3 3 0 0 1 0 5.7M17.4 14.2c2.3.6 3.6 2.5 3.8 5.3",
  moradia: "M3.6 11.4 12 4.2l8.4 7.2M6 9.6V20h12V9.6M10 20v-5.6h4V20",
  saude: "M9.3 4h5.4v5.3H20v5.4h-5.3V20H9.3v-5.3H4V9.3h5.3z",
  educacao: "M2.6 9.4 12 5l9.4 4.4L12 13.8zM6.6 11.6v4.6c1.6 1.5 3.4 2.2 5.4 2.2s3.8-.7 5.4-2.2v-4.6M21.4 9.4v5.4",
  social: "M12 20s-7.8-4.6-7.8-10.2A4.3 4.3 0 0 1 12 7.3a4.3 4.3 0 0 1 7.8 2.5C19.8 15.4 12 20 12 20z",
  ambiente: "M5 19C4 11 8.5 5.2 19.5 4.5 20 14.5 14.5 19.4 7.6 17.8M5 20.5c1.2-4.6 4-7.9 8.4-9.9",
  clima: "M7.2 18.5a4.2 4.2 0 0 1-.4-8.4 5.6 5.6 0 0 1 10.8 1 3.8 3.8 0 0 1-.4 7.4z",
  energia: "M13.2 3 5.5 13.6h5.2L9.8 21l8.2-11h-5.4z",
  camadas: "M4 17 8.5 6.5M20 17 15.5 6.5M12 6v2.5M12 11v2.5M12 16v2.5",
  dados: "M4 5h16v14.5H4zM4 9.8h16M4 14.6h16M10 5v14.5",
  cartoes: "M4 5h16v14H4zM4 16l4.6-4.6 3.6 3.4 3-2.8L20 16M15.6 9.6v.1",
  relatorio: "M6 3.5h8.5L19 8v12.5H6zM14.2 3.7V8.3H19M9 12.5h7M9 16h7",
  share: "M12 14.5V4M8 7.6 12 3.7l4 3.9M5.5 12v7.5h13V12",
  help: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.6 9.5a2.5 2.5 0 1 1 3.7 2.2c-.9.5-1.3 1-1.3 1.9M12 16.6v.1",
  pedia: "M5.5 4h11.3c1 0 1.7.7 1.7 1.7V20H7.2c-1 0-1.7-.7-1.7-1.7zM5.5 18.2c0-1 .7-1.7 1.7-1.7h11.3M9 8h6",
  catalogo: "M12 9c4.4 0 7.5-1.2 7.5-2.7S16.4 3.6 12 3.6 4.5 4.8 4.5 6.3 7.6 9 12 9zM4.5 6.3v11.4c0 1.5 3.1 2.7 7.5 2.7s7.5-1.2 7.5-2.7V6.3M4.5 12c0 1.5 3.1 2.7 7.5 2.7s7.5-1.2 7.5-2.7",
  sobre: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5.5M12 7.7v.1",
  busca: "M10.8 17a6.2 6.2 0 1 0 0-12.4 6.2 6.2 0 0 0 0 12.4zM15.4 15.4 20 20",
  fechar: "M6 6l12 12M18 6 6 18",
  seta: "M7 10l5 5 5-5",
  voltar: "M14.5 6 8.5 12l6 6",
  estrela: "M12 3.8l2.6 5.3 5.8.8-4.2 4.1 1 5.8L12 17l-5.2 2.8 1-5.8-4.2-4.1 5.8-.8z",
  economia: "M3.5 17.5 9 11.6l3.6 3.4 7.4-8.3M15.2 6.2h5v5",
  financas: "M4 20h16M5.5 17v-6M10 17v-6M14 17v-6M18.5 17v-6M3.8 8.4 12 3.8l8.2 4.6z",
  territorio: "M3 6.5 9 4l6 2.5L21 4v13.5L15 20l-6-2.5L3 20zM9 4v13.5M15 6.5V20",
  recentes: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5.2l3.4 2",
  geral: "M4 6.5h16M4 12h16M4 17.5h16",
};
const APELIDO = { populacao: "demografia", comercio: "comex", people: "demografia", prosperity: "economia", knowledge: "educacao",
  life: "moradia", economy: "economia", land: "ambiente", recent: "recentes", timeline: "tempo", pergunte: "pergunta", analysis: "paineis" };

export const temIcone = (id) => !!(P[id] || P[APELIDO[id]]);
export function ico(id, tam = 20, cheio = false) {
  const d = P[id] || P[APELIDO[id]] || P.geral;
  return `<svg class="ic" viewBox="0 0 24 24" width="${tam}" height="${tam}" fill="${cheio ? "currentColor" : "none"}" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="${d}"/></svg>`;
}
