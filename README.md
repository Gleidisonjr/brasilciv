# brasilciv

[English](README.en.md) · **[Abrir o mapa](https://gleidisonjr.github.io/brasilciv/)** · [Sobre](https://gleidisonjr.github.io/brasilciv/sobre.html) · [Catálogo dos dados](https://gleidisonjr.github.io/brasilciv/catalogo.html) · [API](https://gleidisonjr.github.io/brasilciv/api/)

**Um dataset interativo do Brasil.** Economia, trabalho, saúde, moradia, clima e território dos
<!--n:municipios-->5.571<!--/n--> municípios, de <!--n:fontes-->94<!--/n--> fontes públicas, num mapa de hexágonos com cara de jogo de
estratégia. Cada número diz de onde veio, de que ano é e se é dado oficial ou conta feita aqui. O site é estático: abre no
celular, sem cadastro e sem servidor.

[![O mapa do Brasil em hexágonos, com as cidades e a barra de indicadores](docs/media/mapa.jpg)](https://gleidisonjr.github.io/brasilciv/)

## O que dá para fazer

- **Colorir o mapa** com <!--n:lentes-->143<!--/n--> lentes organizadas por tema. A legenda é um histograma e serve de filtro.
- **Abrir um município** e ver a ficha completa, comparar com outros, cruzar dois indicadores e baixar tudo em CSV.
- **Explorar por assunto** em painéis próprios: conjuntura, economia regional, trabalho, agro, comércio exterior, finanças das
  prefeituras, população e previdência, moradia.
- **Voltar no tempo** com o PIB de cada município de 2002 a 2023, já descontada a inflação.
- **Perguntar em SQL** aos dados, no próprio navegador, com perguntas prontas para começar.
- **Seguir histórias guiadas** de poucos passos, com os números calculados na hora.
- **Usar os dados fora do site**: [API estática](https://gleidisonjr.github.io/brasilciv/api/) em JSON, CSV e Parquet,
  [pacote Python](pacote/README.md) e [cinco notebooks](notebooks/) de Python e SQL.

| Uma lente | Uma cidade | No celular |
|---|---|---|
| ![Lente de PIB per capita com a legenda em histograma](docs/media/lente.jpg) | ![Painel de uma cidade](docs/media/cidade.jpg) | ![O mapa no celular](docs/media/celular.jpg) |

## De onde vêm os dados

| Assunto | Principais fontes |
|---|---|
| Economia e trabalho | IBGE (PIB dos Municípios, Censo 2022, PNAD Contínua), MTE (RAIS e Novo CAGED), Banco Central |
| Agro e comércio exterior | IBGE (PAM, PPM, PEVS), Banco Central (Sicor), CEPEA, Conab, MDIC (Comex Stat) |
| Finanças públicas e proteção social | Tesouro Nacional (Siconfi), MDS (Bolsa Família, CadÚnico), Previdência (INSS) |
| Saúde e educação | DATASUS (SIM, Sinasc, Sinan, CNES), INEP (IDEB, Censo Escolar) |
| Ambiente, clima e energia | INPE (PRODES, DETER, Queimadas), MapBiomas, FUNAI, MMA, CHIRPS, NOAA, ANEEL, EPE |
| Terreno e infraestrutura | IBGE (malha de 2025, biomas), NOAA (ETOPO1), NASA (MODIS), DNIT, ANAC, ANTAQ, Natural Earth |

O [catálogo](https://gleidisonjr.github.io/brasilciv/catalogo.html) lista todas, com edição, licença, link oficial e o sha256 de cada
arquivo. A conta por trás de cada indicador está em [docs/metodologia/](docs/metodologia/).

## Como funciona

```mermaid
flowchart LR
  F[Fontes públicas] -->|coleta mensal<br/>GitHub Actions| R[(arquivos brutos)]
  R -->|pipeline_br<br/>Python e pandas| J[(web/data<br/>JSON)]
  J --> Q{qualidade<br/>e contratos}
  Q --> S[site estático<br/>Canvas 2D]
  Q --> A[API e<br/>pacote Python]
  J --> D[DuckDB + dbt<br/>modelo dimensional]
```

O pipeline leva cada dado municipal para uma grade de <!--n:hexes-->5.254<!--/n--> hexágonos de 25 km de raio que cobre o país. O site lê
JSON pronto e desenha tudo em Canvas, sem framework nem etapa de build. Em paralelo, os mesmos dados viram um modelo dimensional em
DuckDB, com testes e documentação do dbt ([linhagem](https://gleidisonjr.github.io/brasilciv/dbt/)). Detalhes em
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) e [docs/ENGENHARIA.md](docs/ENGENHARIA.md).

## Como rodar

O site, com os dados que já vêm no repositório:

```bash
cd web && python3 -m http.server 8765      # http://127.0.0.1:8765
```

O pipeline (Python 3.12):

```bash
pip install -r requirements-br.txt
python -m pipeline_br fetch                # baixa fontes para raw/
python -m pipeline_br build                # ou um passo só: build agro
python -m pipeline_br check                # qualidade e contratos
python -m pytest -q tests_br
```

O `build` completo precisa também das pastas `raw_*`, geradas pelas coletas de `tools/coleta_*.py`. Várias fontes do governo só
respondem a partir do GitHub Actions; por isso a coleta roda lá.

## Qualidade e testes

- **Totais conferidos com o oficial.** A soma dos municípios é comparada com o número que o órgão divulgou: população do
  Censo, vínculos da RAIS, PIB, exportações.
- **Contratos de dados** (Pandera): formato, chaves únicas, fonte registrada e faixas válidas de cada arquivo.
- **Testes** em pytest e no dbt, a cada pull request. Um deles falha se um número deste README ficar diferente dos dados.
- **Atualização mensal** por pull request automático, que só vai ao ar depois de revisado.

## Decisões e limitações

- **Só estatística descritiva.** Somas, razões, medianas, rankings e índices clássicos. Não há previsão, modelo nem afirmação de causa.
- **PIB per capita não é renda.** Mede onde a produção acontece: uma refinaria ou uma mina o faz disparar.
- **Emprego formal não é todo o emprego.** A RAIS não vê o trabalho informal, que pesa muito no campo e em cidades pequenas.
- **As datas variam.** O IDHM ainda é o do Censo 2010 e a divisão do PIB por setor é de 2021. O ano está sempre no rótulo.
- **O hexágono é um resumo.** O valor de um município é repartido pela área; para o número exato, abra a ficha do município.
- **Sem dado é sem dado.** Aparece como vazio, nunca como zero.
- Algumas fontes chegam por espelhos públicos no GitHub, com o arquivo original identificado no catálogo.

## Créditos

A ideia, a arte desenhada em código e a base do site são do [usaciv](https://karpathy.ai/usaciv/), de Andrej Karpathy (licença MIT), que
faz o mesmo com os Estados Unidos. Aqui mudaram os dados, todo o pipeline, a projeção do mapa, os painéis temáticos, a API, a
camada de engenharia de dados e o idioma. Da versão americana ficaram o desenho do mapa e a
[geometria dos hexágonos](pipeline/).

Projeto de [Gleidison](https://github.com/Gleidisonjr), analista de dados e estudante de Ciências Econômicas na UFMT. O código foi
desenvolvido com um assistente de IA (Claude), sob direção, escolhas e revisão do autor.

Código sob licença [MIT](LICENSE). Os dados seguem a licença de cada fonte. Para citar: [CITATION.cff](CITATION.cff). Para
contribuir: [CONTRIBUTING.md](CONTRIBUTING.md).
