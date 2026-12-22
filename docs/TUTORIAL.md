# Tutorial de primeiro acesso e Histórias guiadas

Módulo: `web/js/ext/tutorial/` (registrado com uma linha em `web/js/ext/index.js`), estilos em `web/css/tutorial.css`.

| Arquivo | O que faz |
|---|---|
| `index.js` | instala os botões **Tour** e **Histórias**, os links (`#tour`, `#historia`, `#passo`) e a abertura automática na primeira visita |
| `tour.js` | motor do tour: escurece a tela, recorta o elemento destacado (spotlight) e mostra o balão com Anterior / Próximo / Pular |
| `passos.js` | os passos do tour; os botões do topo são descobertos na hora |
| `historias.js` | **as histórias** (arquivo de dados declarativo: é aqui que se escreve uma história nova) |
| `player.js` | toca uma história: câmera, lente, camadas, painel e texto |
| `dados.js` | funções descritivas (soma, mediana, razão, ranking) sobre a tabela de municípios do app |

## O tour

- Abre sozinho na **primeira visita** (lembrada em `localStorage`, chave `brasilciv.tour.v1`; se o navegador não
  deixa gravar, o tour não abre sozinho). Não abre sozinho quando o link já tem um `#` (quem chega por um link
  compartilhado vai direto ao que pediu) nem em navegador automatizado (`navigator.webdriver`, para não cobrir os
  testes dos outros módulos).
- Botão **Tour** no topo para rever; link `#tour=1` (ou `#tour=<n>` para começar no passo n).
- Teclado: → e Enter avançam, ← volta, Esc fecha. No celular (≤ 700 px) o balão vira uma faixa embaixo, ou em cima
  quando o elemento destacado está na metade de baixo da tela.
- Botões novos no topo entram no tour sem mexer em nada: o texto vem do `title` do botão. Para um texto melhor,
  acrescente o id em `PAINEIS` de `passos.js` (`[nome, o que mostra, de onde vêm os dados]`).

## Como escrever uma história

Abra `web/js/ext/tutorial/historias.js` e acrescente um objeto à lista `HISTORIAS`:

```js
{
  id: "nordeste-agua",                 // vai no link: #historia=nordeste-agua&passo=1
  titulo: "Água no Semiárido",
  icone: "💧",
  resumo: "Uma frase que aparece no menu.",
  valores: (D) => ({                   // números comuns a todos os passos (opcional)
    pop_ne: D.F.compacto(D.soma("population", { regiao: "NE" })),
  }),
  passos: [
    {
      titulo: "Onde falta chuva",
      camera: { regiao: "NE" },        // "brasil" | {uf} | {ufs: [...]} | {regiao} | {municipio: "<código IBGE>"}
      lente: "chuva_anomalia_2026",    // id de uma lente; null = só o terreno; omitido = mantém a atual
      camadas: { territorios: false }, // opcional: liga/desliga camadas do menu Mapa
      painel: { id: "agro", arg: "ranking" }, // opcional: abre app.agro.open("ranking")
      valores: (D, V) => ({            // números deste passo
        n: D.F.int(D.contar({ regiao: "NE" }, (v) => v("desastres_seca") > 0)),
      }),
      texto: "O Nordeste tem <b>{pop_ne}</b> moradores; <b>{n}</b> municípios registraram seca.",
      fonte: "MIDR: Atlas Digital de Desastres; IBGE",
    },
    // … de 5 a 8 passos
  ],
}
```

Regras:

1. **Nenhum número escrito à mão no texto.** Todo número vem de `valores` e entra pelo marcador `{nome}`. Assim a
   história continua certa quando os dados forem atualizados. (Critérios de corte, como “cidades com 50 mil
   habitantes ou mais”, podem ficar no texto, desde que sejam os mesmos usados na conta.)
2. **Só estatística descritiva**: somas, parcelas, razões, medianas, contagens e rankings. Nada de previsão, modelo
   ou inferência. Quando comparar coisas de anos diferentes, diga isso no texto.
3. Cada passo tem `fonte` (de onde vêm os dados). O cartão já avisa que os números são calculados na hora a partir dos
   dados do mapa (cálculo do projeto sobre dado oficial).
4. Textos curtos (2 a 3 frases) e em linguagem simples.
5. `camera` também pode ser uma função, para ir ao primeiro de um ranking:
   `camera: (D) => ({ municipio: D.top("vpa_2025", "MT", 1)[0]?.geoid })`.
6. Para painéis que precisam de algo especial antes de abrir, use `painel: { id, abrir: (app) => … }`; ao sair do
   passo o painel é fechado com `app[id].close()` (ou clicando de novo no botão `#btn-<id>`).

### O contexto `D`

Filtros aceitos: `null` (Brasil), `"MT"` (uma UF), `["MT", "GO"]`, `{ regiao: "CO" }` (N, NE, SE, S, CO) ou uma função
`(linha, get) => bool`. As colunas são as da tabela de municípios (as mesmas do painel **Dados → Baixar CSV**).
No lugar de uma coluna pode ir uma função `(linha, get) => número`, por exemplo famílias por 100 habitantes.

| Função | Resultado |
|---|---|
| `D.soma(col, filtro)` | soma da coluna |
| `D.mediana(col, filtro)` | mediana entre os municípios (“o município típico”) |
| `D.razao(num, den, filtro, mult)` | Σ num ÷ Σ den × mult (ex.: famílias por 100 hab.) |
| `D.parcela(col, filtro)` | soma no filtro ÷ soma no Brasil |
| `D.mediaPonderada(col, peso, filtro)` | média de `col` ponderada por `peso` (ex.: parcela para a China ponderada pelo valor exportado) |
| `D.top(col, filtro, n, { min: [col, valor], asc })` | os n maiores: `[{ geoid, nome, uf, valor }]` |
| `D.contar(filtro, (v, raw) => cond)` | quantos municípios cumprem a condição (`v(col)` dá o número) |
| `D.porRegiao(fn)` / `D.extremo(obj, maior)` | um valor por região / a região com o maior (ou menor) |
| `D.muni(geoid)` | um município: `{ nome, uf, v(col), raw(col) }` |
| `D.nomeUf("MT")` | “Mato Grosso” |
| `D.F.int`, `compacto`, `reais`, `reaisInt`, `dolares`, `pct` (fração → %), `dec`, `km2` | formatação em português; valor ausente vira “–” |

### Testar

Abra `index.html#historia=<id>&passo=1` com `python -m http.server` em `web/`. O console avisa quando uma lente não
existe ou quando um `valores()` falha; um marcador sem valor aparece como “–” no texto. No console do navegador:
`__app.tutorial.historias.iniciar("<id>")`, `__app.tutorial.tour.abrir()` e `__app.tutorial.resetar()` (esquece que o
tour já foi visto).
