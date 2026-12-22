"""API falsa em disco (mesmo formato de web/api/v1), servida por file:// — os testes não usam a rede."""

import json
from pathlib import Path

import pytest

import brasilciv as bc

IND = [
    {"id": "income", "nome": "PIB per capita", "descricao": "PIB / população", "nota": None, "unidade": "R$",
     "formato": "usd", "escala": None, "tipo": "numero", "ano": 2023, "sentido": "good", "grupo": "Prosperidade",
     "lente_no_mapa": True, "fonte": "ibge_pib", "fonte_titulo": "PIB dos Municípios", "fonte_publicador": "IBGE",
     "fonte_edicao": "2023", "fonte_url": "https://www.ibge.gov.br", "natureza": "oficial", "n_com_dado": 2},
    {"id": "perfil", "nome": "Perfil econômico", "descricao": "", "nota": None, "unidade": "", "formato": "text",
     "escala": None, "tipo": "texto", "ano": None, "sentido": "neutral", "grupo": None, "lente_no_mapa": True,
     "fonte": "ibge_pib", "fonte_titulo": "PIB dos Municípios", "fonte_publicador": "IBGE", "fonte_edicao": "2023",
     "fonte_url": "https://www.ibge.gov.br", "natureza": "oficial", "n_com_dado": 2},
]
MUN = [["5103403", "Cuiabá", "MT", 55873, "Serviços"], ["5107602", "Rondonópolis", "MT", 70000, "Indústria"]]


def _w(p: Path, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False), "utf-8")


def fake_api(root: Path, versao="v1teste") -> Path:
    _w(root / "index.json", {"api": "1.0.0", "versao_dados": versao, "gerado_em": "2026-12-21T00:00:00Z",
                             "edicao": "teste", "n_municipios": 2, "n_indicadores": 2, "indicadores": IND,
                             "apelidos": {"pib_per_capita": "income"}})
    for j, m in enumerate(IND, start=3):
        _w(root / "indicadores" / f"{m['id']}.json",
           dict(m, colunas=["geoid", "municipio", "uf", "valor"], linhas=[r[:3] + [r[j]] for r in MUN]))
    for r in MUN:
        _w(root / "municipios" / f"{r[0]}.json",
           {"geoid": r[0], "nome": r[1], "uf": r[2], "valores": {"income": r[3], "perfil": r[4]}})
    _w(root / "municipios.json", {"colunas": ["geoid", "nome", "uf"], "linhas": [r[:3] for r in MUN]})
    _w(root / "ufs" / "MT.json", {"uf": "MT", "nome": "Mato Grosso", "n_municipios": 2, "nota": "descritiva",
                                  "municipios": ["5103403", "5107602"],
                                  "estatisticas": {"income": {"n": 2, "n_com_dado": 2, "minimo": 55873,
                                                              "mediana": 62936.5, "maximo": 70000}}})
    _w(root / "fontes.json", [{"id": "ibge_pib", "title": "PIB dos Municípios", "publisher": "IBGE",
                               "vintage": "2023", "homepage": "https://www.ibge.gov.br", "license": "público",
                               "description": "PIB"}])
    try:
        import pandas as pd
        pd.DataFrame({"geoid": [r[0] for r in MUN], "indicador": "income", "valor": [float(r[3]) for r in MUN]}) \
            .to_parquet(root / "brasilciv.parquet")
    except ImportError:
        pass
    return root


@pytest.fixture
def api(tmp_path):
    root = fake_api(tmp_path / "api")
    bc.configurar(url=root.as_uri() + "/", cache=tmp_path / "cache", ttl=3600)
    yield root
    bc.configurar(url=bc._cliente.URL_PADRAO)
