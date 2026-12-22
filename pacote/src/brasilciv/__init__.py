"""brasilciv: indicadores municipais do Brasil em pandas, lidos da API estática do projeto brasilciv.

    import brasilciv as bc
    bc.indicadores()                # catálogo (id, nome, unidade, ano, fonte, natureza...)
    bc.indicador("pib_per_capita")  # valor por município (aceita id ou apelido)
    bc.municipio("5103403")         # todos os indicadores de Cuiabá
    bc.uf("MT")                     # estatísticas descritivas dos municípios de MT
    bc.fontes()                     # fontes oficiais, edição e URL
    bc.tabela()                     # tabela longa completa (Parquet; precisa de pyarrow)

As respostas ficam em cache local (``~/.cache/brasilciv/<versao_dados>/``); quando os dados da API mudam de
versão, o cache novo é usado automaticamente. A URL da API pode ser trocada com ``bc.configurar(url=...)`` ou com a
variável de ambiente ``BRASILCIV_API_URL`` (aceita ``file://`` para uma cópia local).
"""

from __future__ import annotations

from ._cliente import (
    configurar,
    fontes,
    indicador,
    indicadores,
    limpar_cache,
    municipio,
    municipios,
    resolver,
    tabela,
    uf,
    versao,
)

__version__ = "0.1.0"

__all__ = [
    "configurar", "fontes", "indicador", "indicadores", "limpar_cache", "municipio", "municipios", "resolver",
    "tabela", "uf", "versao", "__version__",
]
