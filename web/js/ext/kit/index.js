// Kit dos painéis: moldura (painel.js), peças (pecas.js), gráficos (graficos.js) e formatação (fmt.js).
export * from "./fmt.js";
export * from "./pecas.js";
export * from "./graficos.js";
export * from "./painel.js";

/** docs/metodologia/<nome>.md no GitHub. */
export const metodologia = (nome, texto = "Como cada conta é feita") =>
  `<a href="https://github.com/Gleidisonjr/brasilciv/blob/main/docs/metodologia/${nome}.md" target="_blank" rel="noopener">${texto}</a>`;
export const link = (url, txt) => `<a href="${url}" target="_blank" rel="noopener">${txt}</a>`;
