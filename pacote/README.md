# brasilciv (Python)

Indicadores dos <!--n:municipios-->5.571<!--/n--> municípios brasileiros (IBGE, Censo 2022, RAIS, Novo CAGED, SICONFI, INPE, DATASUS, MDS,
Anatel, ComexStat...) em `pandas.DataFrame`, lidos da **API estática** do projeto
[brasilciv](https://gleidisonjr.github.io/brasilciv/) — arquivos JSON/CSV/Parquet publicados no GitHub Pages, sem
servidor e sem chave.

```bash
pip install "git+https://github.com/Gleidisonjr/brasilciv#subdirectory=pacote"            # hoje
pip install "brasilciv[parquet] @ git+https://github.com/Gleidisonjr/brasilciv#subdirectory=pacote"   # com bc.tabela()
```

## Uso

```python
import brasilciv as bc

bc.versao()                      # versão do pacote, da API e dos dados; data de geração
bc.indicadores()                 # catálogo: id, nome, unidade, formato, ano, fonte, natureza, n_com_dado...
bc.indicadores("emprego")        # busca por trecho do id, nome ou descrição

pib = bc.indicador("pib_per_capita")   # aceita o id ("income") ou um apelido legível
pib.attrs["fonte_titulo"], pib.attrs["ano"], pib.attrs["natureza"]
pib.nlargest(10, "valor")

bc.municipio("5103403")          # Cuiabá: todos os indicadores, com unidade, ano e fonte
bc.uf("MT")                      # estatísticas descritivas dos municípios de MT
bc.municipios()                  # geoid, nome, uf
bc.fontes()                      # fonte oficial, edição, URL e licença de cada dado
bc.tabela()                      # tabela longa completa (Parquet, precisa de pyarrow)
```

Ranking de UFs pela mediana municipal do PIB per capita:

```python
df = bc.indicador("pib_per_capita")
df.groupby("uf")["valor"].median().sort_values(ascending=False)
```

Cruzar dois indicadores:

```python
x = bc.indicador("ideb_2023").rename(columns={"valor": "ideb"})
y = bc.indicador("pib_per_capita")[["geoid", "valor"]].rename(columns={"valor": "pib_pc"})
x.merge(y, on="geoid").plot.scatter("pib_pc", "ideb", logx=True)
```

## Convenções dos dados

- `null`/`NaN` = **sem dado**, nunca zero.
- Formato `pct`: **fração de 0 a 1** (multiplique por 100 para ler em %).
- `natureza`: `oficial` (dado publicado pela fonte, ou razão simples entre dados oficiais), `calculo` (cálculo do
  projeto sobre dados oficiais, com metodologia em `docs/`). O valor `estimativa` (saída de modelo) existe no formato, mas
  hoje nenhum indicador publicado é estimativa do projeto.
- `ano`: ano de referência citado no nome do indicador (`None` quando o nome não cita; veja `fonte_edicao`).
- `bc.uf()` é **descritiva** (n, mínimo, mediana, máximo dos municípios; soma só para contagens e valores absolutos),
  não substitui o total oficial da UF publicado pela fonte.
- O PIB per capita é PIB ÷ população: mede onde a produção acontece, não a renda de quem mora ali.

## Cache e configuração

Cada arquivo baixado fica em `~/.cache/brasilciv/<versao_dados>/`. O `index.json` é consultado de novo a cada 24 h;
quando a API publica dados novos (outra `versao_dados`), o pacote passa a usar uma pasta nova automaticamente. Sem
rede, usa o último índice baixado.

```python
bc.configurar(url="https://gleidisonjr.github.io/brasilciv/api/v1/",  # ou file:///caminho/web/api/v1/
              cache="/tmp/brasilciv", ttl=3600, timeout=60)
bc.limpar_cache()
```

Variáveis de ambiente: `BRASILCIV_API_URL`, `BRASILCIV_CACHE`.

## Desenvolvimento

```bash
cd pacote
pip install -e ".[teste]"
pytest -q                 # API falsa em disco, sem rede
python -m build           # wheel e sdist em dist/
```

O workflow `.github/workflows/pacote.yml` roda os testes (Python 3.10 e 3.13), constrói o wheel, instala-o num
ambiente limpo e guarda `dist/` como artefato.

### Publicar no PyPI (não automatizado)

1. Crie a conta no PyPI e configure um *trusted publisher* para o repositório (ou um token de API).
2. Suba a versão em `pyproject.toml` e em `src/brasilciv/__init__.py`.
3. Baixe o artefato `brasilciv-dist` do workflow (ou rode `python -m build`).
4. Teste no TestPyPI: `twine upload --repository testpypi dist/*`, depois `pip install -i https://test.pypi.org/simple/ brasilciv`.
5. Publique: `twine upload dist/*`.

## Licença

Código MIT. Os dados seguem a licença de cada fonte (`bc.fontes()`).
