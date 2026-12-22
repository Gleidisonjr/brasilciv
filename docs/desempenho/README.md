# Desempenho de carregamento do site

Este documento mostra **quanto o site demorava para abrir, quanto baixava e quanta memória usava antes e depois** da
otimização dos dados, e explica cada escolha. Os números brutos estão em [`antes.json`](antes.json) e
[`depois.json`](depois.json) (5 rodadas por cenário; as tabelas mostram a **mediana**).

## Resumo

* O mapa aparece **40% mais rápido no 4G** (3,8 s → 2,3 s no computador; 3,7 s → 2,1 s no celular) e 20% mais rápido
  numa rede sem limite (1,1 s → 0,9 s).
* Até o mapa aparecer o site baixa **69% menos** (1,8 MB → 0,55 MB) e usa **65% menos memória** (21,5 MB → 7,5 MB).
* Nenhum número mudou: o resto do código recebe exatamente os mesmos objetos de antes (conferido pelo `check` e pelo
  teste no navegador, que compara tudo o que está em memória com os JSON originais).
* Custo: a **primeira** vez que se escolhe uma lente de um grupo, o navegador baixa os valores daquele grupo
  (no 4G, +0,2 a 0,4 s nessa troca; as outras lentes do mesmo grupo já ficam prontas). O painel Dados, que usa todas
  as lentes, abre no mesmo tempo de antes.

## Como foi medido

* **Ferramenta:** Playwright + Google Chrome, perfil limpo a cada rodada (nada em cache), roteiro em
  [`tools/desempenho/mede.py`](../../tools/desempenho/mede.py); `rodar_medicao.py` intercala as versões (rodada 1 antes,
  rodada 1 depois, rodada 2 antes…) para que a carga da máquina pese igual nas duas.
* **Servidor:** [`servidor_pages.py`](../../tools/desempenho/servidor_pages.py) imita o GitHub Pages: comprime com gzip
  HTML, CSS, JS e JSON (não comprime binários como Parquet), manda ETag e `Cache-Control: max-age=600`.
* **Redes:** sem limite e "4G rápido" (9 Mbit/s de descida, 1,5 Mbit/s de subida, 170 ms de latência, pela CDP
  `Network.emulateNetworkConditions`). Celular = tela de 390×844.
* **Medidas:**
  * *tempo até o mapa*: do início da navegação até o aviso "Explorando o território…" sumir e o canvas ser desenhado
    (dois quadros de animação depois);
  * *transferido* e *requisições*: até o mapa, pela Resource Timing da página; depois, contados pelo servidor de teste;
  * *memória JS*: heap usado (CDP `Runtime.getHeapUsage`, depois de coleta de lixo);
  * *tempo de um painel/lente*: do clique até a última resposta de rede ou tarefa longa causada por ele;
  * *visita repetida*: recarregar a página no mesmo perfil (dentro dos 10 minutos de cache do Pages);
  * *revisita com cache vencido*: limpa o cache HTTP (como se tivessem passado os 10 minutos e o navegador
    descartado tudo), recarrega e abre o painel Dados. Só aqui o Service Worker está ligado; nas outras medidas ele
    fica bloqueado, porque a limitação de rede da CDP não vale para ele e a comparação ficaria injusta.
* "Antes" = commit `f3b426d` (main); "depois" = este branch com o pacote gerado (`python pipeline_br/empacota_br.py`).
  Medição em 22/12/2026, máquina de 2 CPUs compartilhada com outros processos (por isso a mediana de 5).
* Depois da medição só entrou o pré-carregamento da lente ao passar o mouse (veja abaixo), que não muda a abertura.

## Resultados

| Cenário | Medida | Antes | Depois | Variação |
|---|---|---:|---:|---:|
| Computador, rede sem limite | Tempo até o mapa | 1,12 s | 0,90 s | -20% |
|  | Transferido até o mapa | 1,88 MB | 0,62 MB | -67% |
|  | Requisições até o mapa | 60 | 62 | +3% |
|  | Transferido na abertura (rede parada) | 2,10 MB | 0,84 MB | -60% |
|  | Memória JS com o mapa pronto | 21,5 MB | 7,5 MB | -65% |
|  | Memória JS parado | 22,4 MB | 8,2 MB | -63% |
|  | Transferido depois de abrir todos os painéis | 8,71 MB | 7,58 MB | -13% |
|  | Memória JS com todos os painéis | 66,4 MB | 66,9 MB | +1% |
|  | Visita repetida (recarregar), tempo até o mapa | 0,81 s | 0,64 s | -21% |
|  | Revisita com cache HTTP vencido + painel Dados: transferido | 5,83 MB | 0,81 MB | -86% |
|  | Revisita com cache HTTP vencido: abrir Dados | 0,67 s | 0,56 s | -17% |
| Computador, 4G rápido | Tempo até o mapa | 3,77 s | 2,27 s | -40% |
|  | Transferido até o mapa | 1,81 MB | 0,55 MB | -69% |
|  | Requisições até o mapa | 49 | 51 | +4% |
|  | Transferido na abertura (rede parada) | 2,10 MB | 0,84 MB | -60% |
|  | Memória JS com o mapa pronto | 21,6 MB | 6,9 MB | -68% |
|  | Memória JS parado | 22,4 MB | 8,2 MB | -63% |
|  | Transferido depois de abrir todos os painéis | 8,71 MB | 7,58 MB | -13% |
|  | Memória JS com todos os painéis | 66,4 MB | 67,0 MB | +1% |
|  | Visita repetida (recarregar), tempo até o mapa | 1,07 s | 0,79 s | -26% |
| Celular (390×844), 4G rápido | Tempo até o mapa | 3,74 s | 2,13 s | -43% |
|  | Transferido até o mapa | 1,81 MB | 0,55 MB | -69% |
|  | Requisições até o mapa | 49 | 51 | +4% |
|  | Transferido na abertura (rede parada) | 2,10 MB | 0,84 MB | -60% |
|  | Memória JS com o mapa pronto | 21,0 MB | 6,8 MB | -68% |
|  | Memória JS parado | 22,2 MB | 8,1 MB | -64% |
|  | Visita repetida (recarregar), tempo até o mapa | 0,92 s | 0,67 s | -27% |

**Tempo para abrir cada painel e trocar de lente (mediana, ms)**

| Painel / lente | Computador sem limite: antes | depois | Computador 4G: antes | depois |
|---|---:|---:|---:|---:|
| timeline | 325 | 292 | 672 | 725 |
| dados | 631 | 748 | 3752 | 3872 |
| pergunte | 418 | 445 | 478 | 460 |
| cartoes | 282 | 282 | 292 | 286 |
| conjuntura | 599 | 580 | 616 | 599 |
| regional | 444 | 452 | 524 | 463 |
| trabalho | 571 | 572 | 597 | 578 |
| demografia | 8 | 11 | 191 | 195 |
| receitas | 436 | 466 | 494 | 469 |
| gasto | 601 | 559 | 610 | 598 |
| agro | 479 | 468 | 946 | 822 |
| comex | 597 | 610 | 943 | 944 |
| moradia | 428 | 487 | 474 | 493 |
| relatorio | 233 | 233 | 201 | 206 |
| lente idhm | 159 | 192 | 149 | 402 |
| lente forest | 124 | 148 | 135 | 340 |
| lente ideb_2023 | 142 | 193 | 160 | 553 |

Leitura das tabelas:

* **Abertura.** Antes, o site baixava `lenses.json` inteiro (1,25 MB com gzip) para mostrar o terreno, que não usa
  nenhuma lente. Agora baixa só os metadados das lentes (19 KB). É daí que vem a maior parte do ganho de tempo, de
  bytes e de memória.
* **Requisições até o mapa** sobem de 49–60 para 51–62: entram o `manifest.json` do pacote e o módulo `pack.js`.
  Como eles são pré-carregados junto com o HTML, não atrasam nada.
* **Painéis.** Os tempos ficam iguais dentro do ruído. O painel Dados no 4G continua perto de 3,8 s: o `counties.json`
  ficou 22% menor (3,7 → 2,9 MB), mas agora o painel também baixa os valores das lentes (1,2 MB), que antes já tinham
  vindo na abertura. A memória com todos os painéis abertos é a mesma (os mesmos dados estão em memória).
* **Lentes.** A primeira troca para uma lente de um grupo ainda não baixado espera o arquivo do grupo (no 4G,
  idhm +0,25 s, forest +0,2 s, ideb_2023 +0,4 s, que é o grupo maior). Para esconder isso, o site começa a baixar o
  grupo quando o mouse (ou o foco do teclado) chega ao botão da lente, antes do clique.
* **Revisita com cache vencido.** Sem Service Worker o navegador baixa tudo de novo (5,8 MB para abrir o mapa e o
  painel Dados). Com ele, os arquivos com hash no nome saem do cache local: só 0,8 MB.

### Tamanho dos arquivos de dados

| Arquivo | Bruto | Enviado pelo Pages (gzip) | No pacote (gzip) | Quando é baixado |
|---|---:|---:|---:|---|
| lenses.json | 10,3 MB | 1,25 MB | metadados 19 KB + 18 grupos 1,17 MB | metadados na abertura; cada grupo quando uma lente dele é escolhida |
| counties.json | 9,93 MB | 3,73 MB | 2,91 MB | quando um painel precisa (Dados, Pergunte, Cartões…) |
| agro.json | 2,61 MB | 0,84 MB | 0,70 MB | painel Agro |
| comex.json | 2,33 MB | 0,81 MB | 0,81 MB | painel Comércio |
| demografia_piramides.json | 1,80 MB | 0,72 MB | 0,72 MB | pirâmide de um município |
| timeseries.json | 0,91 MB | 0,38 MB | 0,38 MB | Linha do tempo |
| world.json | 0,86 MB | 0,18 MB | 0,18 MB | abertura |
| receitas.json | 0,73 MB | 0,32 MB | 0,30 MB | painel Receitas |
| regional_mun.json | 0,73 MB | 0,27 MB | 0,24 MB | painel Regional |
| gasto.json | 0,72 MB | 0,27 MB | 0,22 MB | painel Gasto |
| cities.json | 0,36 MB | 0,07 MB | 0,05 MB | abertura |
| sources.json | 0,11 MB | 0,03 MB | 0,03 MB | abertura |

A lista completa (todos os arquivos, bruto e com gzip) está em `antes.json` e `depois.json`, campo `arquivos_data`.

## O que foi feito e por quê

### 1. Lentes sob demanda (o maior ganho)

`lenses.json` tem 142 lentes; cada uma traz um valor para cada um dos 13.843 hexes do mapa (10 MB). O passo
`empacota` separa o arquivo em:

* `pack/lenses.json`: só os metadados (nome, unidade, cores, domínio, fonte), lido na abertura;
* `pack/lentes-<grupo>.<hash>.json`: os valores de cada **grupo** (Pessoas, Prosperidade, Economia, Clima…).

Quando alguém escolhe uma lente (botão, URL `#lens=<id>`, painel), `app.setLens` baixa o grupo dela e só então troca
o mapa. Arquivo por grupo, e não por lente, porque um grupo costuma ser explorado junto e porque 142 arquivos
pequenos custariam 142 idas e voltas na rede (no 4G, 170 ms cada). Painéis que leem valores de várias lentes
chamam `await app.ensureLenses()` antes (Dados) ou pedem a que precisam (City View: `density`).

### 2. JSON colunar (e não Parquet)

Tabelas como `counties.json` (5.571 municípios × 229 colunas) foram regravadas **por coluna**: em vez de cada linha
`["1100015", "Alta Floresta D'Oeste", "RO", 22724, …]`, uma lista com todos os códigos, outra com todos os nomes etc.
Valores parecidos ficam lado a lado e o gzip encontra mais repetições. O navegador remonta as linhas em
`web/js/app/pack.js`, então quem usa os dados recebe o mesmo objeto de antes.

A tarefa sugeria Parquet. Medimos antes de escolher (mesmos dados):

| Formato | counties | valores das lentes |
|---|---:|---:|
| JSON original, gzip do Pages | 3,73 MB | 1,25 MB |
| **JSON colunar, gzip do Pages (escolhido)** | **2,91 MB** | **1,17 MB** |
| Parquet zstd (Pages não comprime) | 3,91 MB | 1,43 MB |
| Parquet gzip | 3,82 MB | – |
| Parquet snappy | 4,78 MB | 1,69 MB |

O Parquet ficou **maior**, porque o GitHub Pages já comprime JSON com gzip e não comprime `.parquet`, e ainda exigiria
uma biblioteca de leitura no navegador (mais um download e uma dependência externa). O JSON colunar ganhou nos dois
casos e não precisa de nada novo. Também testamos guardar as lentes por município em vez de por hex: só 1 das 142
lentes permitiria isso sem perder informação, então não compensou. Brotli pré-comprimido não serve: o Pages não envia
`.br` com o cabeçalho certo.

### 3. Pré-carregamento (`index.html`)

O passo `empacota` escreve no `index.html`, entre `<!-- empacota:inicio -->` e `<!-- empacota:fim -->`:

* `<link rel="preload">` do `manifest.json` e dos 7 arquivos da abertura: o download começa junto com o HTML, sem
  esperar os módulos JavaScript;
* `<link rel="modulepreload">` dos 35 módulos que o mapa usa (lista tirada dos `import` a partir de `main.js`): o
  navegador pede todos de uma vez em vez de descobrir um por um. Medido à parte no 4G (5 rodadas): mediana 2,32 s com e
  2,38 s sem, ganho pequeno, dentro do ruído; fica porque não custa nada.

No repositório o bloco fica **vazio** e o site lê `web/data/*.json` como antes (assim ninguém vê erro 404 rodando o
site sem gerar o pacote). O deploy do Pages (`.github/workflows/pages.yml`) roda o passo e publica com o pacote.

### 4. Cache

* **Nomes com hash** (`counties.a4ab6a3e61.json`): o conteúdo muda, o nome muda. Os arquivos da abertura têm nome fixo
  (o `index.html` precisa saber o nome) e são revalidados pelo **ETag** do Pages (resposta 304, sem corpo, quando nada
  mudou).
* **Service Worker** (`web/sw.js`, ~30 linhas): guarda só os arquivos com hash no nome e os entrega do cache para
  sempre (um nome nunca muda de conteúdo). Todo o resto (HTML, JS, CSS) segue o cache normal do navegador, então uma
  versão nova do código aparece como antes. A página avisa o worker de quais arquivos estão em uso e ele apaga as
  versões velhas.

## Como usar e conferir

```bash
python -m pipeline_br build empacota      # ou: python pipeline_br/empacota_br.py
python -m pipeline_br check               # "pacote do site": cada arquivo decodifica igual ao JSON original
python -m pytest -q tests_br/test_empacota.py
python pipeline_br/empacota_br.py --limpa-html   # esvazia o bloco do index.html antes de commitar

# medir (servidor que imita o Pages; uma pasta com links antes/ e depois/)
python tools/desempenho/servidor_pages.py /tmp/medicao 8831 &
python tools/desempenho/rodar_medicao.py http://127.0.0.1:8831/antes/ /tmp/medicao/antes \
       http://127.0.0.1:8831/depois/ /tmp/medicao/depois --runs 5
python tools/desempenho/tabela.py           # tabelas deste README
python tools/desempenho/testa_site.py http://127.0.0.1:8831/depois/   # todas as lentes e botões, sem erros
```

`web/data/pack/` não vai para o git (é gerado, como a API em `web/api/v1/`). Os JSON de `web/data/` continuam
iguais: API, pacote Python, dbt, catálogo e quem baixa os dados usam eles.

## Limitações

* A rede foi simulada (CDP) num servidor local de HTTP/1.1; o Pages usa HTTP/2 e CDN, então os tempos absolutos no
  site publicado serão outros. A comparação antes × depois é justa porque as duas versões foram medidas igual.
* Os tempos dos painéis variam bastante de uma rodada para outra (alguns abrem em poucos ms porque não baixam nada);
  olhe as diferenças grandes, não as de dezenas de ms.
* O painel Pergunte usa o DuckDB do jsDelivr, bloqueado neste ambiente de teste: o erro dele aparece nas duas versões
  e foi descontado.
