# API estática e pacote Python: como os dados são derivados

A API (`web/api/v1/`, publicada em https://gleidisonjr.github.io/brasilciv/api/v1/) **não cria dados novos**: é uma
reorganização de `web/data/counties.json` (uma linha por município, uma coluna por indicador), com metadados de
`web/data/lenses.json` e `web/data/sources.json`. Gerada pelo passo `api` (`pipeline_br/api_br.py`), no fim do
pipeline e de novo no deploy do Pages (`.github/workflows/pages.yml`), então nunca fica atrás do mapa.

## Quais indicadores

Todas as colunas de `counties.json` → `fields`, menos as estruturais (`geoid`, `name`, `state`, que identificam o
município, e `cbsa`, `cell`, que o ligam ao mapa). Não há lista fixa: coluna nova de qualquer passo entra sozinha.
O município é a unidade; os valores das lentes por hexágono do mapa **não** entram (são redistribuições espaciais).

## Metadados de cada indicador

| campo | regra |
|---|---|
| `nome`, `unidade`, `formato`, `sentido` | do `fields` do counties.json |
| `descricao`, `nota`, `grupo` | da lente de mesmo id em lenses.json, se houver; senão a descrição do `fields` |
| `fonte` | a fonte da lente de mesmo id, se existir em sources.json (é a mais específica, ex.: `idhm` → `ipea_idhm`); senão a do `fields` |
| `fonte_titulo`, `fonte_publicador`, `fonte_edicao`, `fonte_url` | sources.json |
| `ano` | o maior ano (19xx/20xx) citado no rótulo (ex.: "jan–out/2026" → 2026); `null` se o rótulo não cita ano — nesse caso a referência temporal está em `fonte_edicao` |
| `natureza` | `estimativa` se a fonte é um modelo do projeto (`previsao_*`); `calculo` se a fonte é análise do projeto (`*_brasilciv`); `oficial` nos demais |
| `n_com_dado`, `minimo`, `maximo` | contagem de não nulos e extremos entre os municípios |
| apelidos | slug (minúsculas, sem acento, `_`) do rótulo e do nome da lente; descartados se ambíguos ou iguais a um id |

`oficial` inclui razões simples entre dados oficiais feitas no pipeline (ex.: densidade = população ÷ área); a
fórmula de cada uma está na `descricao` e na documentação do passo que a criou.

## Estatísticas por UF (`ufs/{UF}.json`)

Para cada indicador numérico, sobre os municípios da UF: `n` (municípios), `n_com_dado`, mínimo, mediana e máximo
(estatística descritiva sem ponderação: a mediana municipal descreve o município típico, não a UF como um todo).
`soma` só para os formatos `int` (contagens: pessoas, vínculos, óbitos...) e `money` (valores absolutos em R$), e só
dos municípios com dado; taxas, médias, índices e frações não são somáveis e não têm soma. **Não é o total oficial da
UF**: a fonte pode ter valores não atribuídos a município (ex.: "ignorado"), e as edições diferem entre indicadores.
Para um agregado ponderado correto de uma razão, some numerador e denominador (ex.: PIB ÷ população), nunca faça a
média das razões municipais.

## Tabela longa (`brasilciv.parquet`)

`geoid, municipio, uf, indicador, ano, valor (float64), valor_texto (indicadores categóricos), unidade, fonte,
natureza`, só linhas com dado (formato longo/"tidy", Wickham 2014), compressão zstd.

## Versão e cache

`versao_dados` = 12 primeiros hexadecimais do SHA-256 de counties.json + lenses.json + sources.json. Muda quando
qualquer dado muda; o pacote Python guarda o cache em `~/.cache/brasilciv/<versao_dados>/`, então nunca mistura
edições.

## Limitações

- O número de municípios segue o counties.json (5.571: inclui Boa Esperança do Norte/MT, instalado depois da malha
  e das estimativas usadas, por isso sem dados em vários indicadores).
- As edições diferem entre indicadores (Censo 2022, RAIS 2024/2025, CAGED 2026...): compare sempre `ano` e
  `fonte_edicao` antes de cruzar.
- O ano é extraído do rótulo; quando o rótulo não cita ano, consulte a edição da fonte.

## Referências

- WICKHAM, H. Tidy data. *Journal of Statistical Software*, v. 59, n. 10, p. 1–23, 2014.
- OPENAPI INITIATIVE. *OpenAPI Specification v3.1.0*. 2021. Disponível em: https://spec.openapis.org/oas/v3.1.0.
- APACHE SOFTWARE FOUNDATION. *Apache Parquet format*. Disponível em: https://parquet.apache.org/docs/.
