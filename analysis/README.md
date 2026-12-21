# analysis/

Análises de ciência de dados do brasilciv. Os resultados estão em [RESULTADOS.md](RESULTADOS.md).

    pip install pandas pyarrow xlrd scikit-learn libpysal esda statsmodels matplotlib nbformat nbconvert ipykernel
    python analysis/build_dataset.py         # raw_analysis/ → analysis/data/pib_municipios_2002_2023.parquet
    python pipeline_br/analysis_br.py        # lentes "Análises" + web/data/timeseries.json (depois do econ_br.py)
    python analysis/make_notebooks.py        # gera e executa os 4 notebooks, figuras em analysis/figures/

- `lib.py`: carregamento, variáveis, k-means, Moran/LISA, convergência.
- `raw_analysis/` (fora do git): `pib_2002_2009.xls` (github.com/danielnrocha/Convergencia_PIB_Municipios), `pib_2010_2023.parquet`
  (github.com/edilton-bs/analise_PIB_municipios), `ipca_sidra_1737.csv` (github.com/santannaf/ipca-sidra-go), todos espelhos de arquivos do IBGE.
