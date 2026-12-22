# analysis/

A série do PIB dos Municípios de 2002 a 2023, corrigida pela inflação, que alimenta a linha do tempo do site. O resumo do que ela
mostra está em [RESULTADOS.md](RESULTADOS.md). Só estatística descritiva.

    pip install pandas pyarrow xlrd matplotlib nbformat nbconvert ipykernel
    python analysis/build_dataset.py      # raw_analysis/ → data/pib_municipios_2002_2023.parquet e data/ipca_anual.csv
    python pipeline_br/analysis_br.py     # → web/data/timeseries.json e lentes (depois do passo econ)
    python analysis/make_notebooks.py     # gera e executa o notebook, figuras em figures/

- `lib.py`: carregamento da série e das variáveis. As funções de agrupamento e de estatística espacial que ainda estão lá só rodam
  com `BRASILCIV_AVANCADO=1` e não entram no site.
- `raw_analysis/` (fora do git): `pib_2002_2009.xls` (github.com/danielnrocha/Convergencia_PIB_Municipios), `pib_2010_2023.parquet`
  (github.com/edilton-bs/analise_PIB_municipios) e `ipca_sidra_1737.csv` (github.com/santannaf/ipca-sidra-go), espelhos de arquivos do IBGE.

As análises com modelo que o projeto já teve (previsão, agrupamento, autocorrelação espacial, convergência) saíram do produto e estão
guardadas na branch `arquivo/analises-avancadas`.
