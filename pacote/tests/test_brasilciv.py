import json

import pandas as pd
import pytest

import brasilciv as bc
from brasilciv import _cliente


def test_indicadores(api):
    df = bc.indicadores()
    assert list(df["id"]) == ["income", "perfil"]
    assert {"unidade", "ano", "fonte", "natureza"} <= set(df.columns)
    assert list(bc.indicadores("pib")["id"]) == ["income"]


def test_indicador_por_apelido(api):
    df = bc.indicador("pib_per_capita")
    assert list(df.columns) == ["geoid", "municipio", "uf", "valor"]
    assert df.set_index("geoid").at["5103403", "valor"] == 55873
    assert pd.api.types.is_numeric_dtype(df["valor"])
    assert df.attrs["fonte"] == "ibge_pib" and df.attrs["natureza"] == "oficial"
    assert bc.indicador("perfil")["valor"].tolist() == ["Serviços", "Indústria"]


def test_indicador_desconhecido(api):
    with pytest.raises(KeyError, match="parecidos"):
        bc.indicador("inco")


def test_municipio(api):
    df = bc.municipio(5103403).set_index("id")
    assert df.at["income", "valor"] == 55873 and df.at["income", "unidade"] == "R$"
    assert df.attrs["nome"] == "Cuiabá"
    with pytest.raises(ValueError):
        bc.municipio("51034")
    with pytest.raises(KeyError):
        bc.municipio("9999999")


def test_uf_fontes_municipios(api):
    df = bc.uf("mt")
    assert df.loc[0, "id"] == "income" and df.loc[0, "nome"] == "PIB per capita"
    assert df.attrs["n_municipios"] == 2
    f = bc.fontes()
    assert {"id", "titulo", "edicao", "url"} <= set(f.columns)
    assert len(bc.municipios()) == 2


def test_tabela(api):
    pytest.importorskip("pyarrow")
    assert len(bc.tabela()) == 2


def test_versao(api):
    v = bc.versao()
    assert v["versao_dados"] == "v1teste" and v["pacote"] == bc.__version__


def test_cache_e_nova_versao(api, tmp_path, monkeypatch):
    calls = []
    real = _cliente._download
    monkeypatch.setattr(_cliente, "_download", lambda p: (calls.append(p), real(p))[1])
    bc.indicador("income"); bc.indicador("income")
    assert calls.count("indicadores/income.json") == 1          # segunda vez vem do cache
    assert (tmp_path / "cache" / "v1teste" / "indicadores" / "income.json").exists()
    # dados mudam de versão na API: com o índice vencido, o pacote baixa de novo para a pasta da versão nova
    idx = json.loads((api / "index.json").read_text())
    idx["versao_dados"] = "v2teste"
    (api / "index.json").write_text(json.dumps(idx))
    bc.configurar(ttl=0)
    bc.indicador("income")
    assert calls.count("indicadores/income.json") == 2
    assert bc.versao()["versao_dados"] == "v2teste"


def test_sem_rede_usa_indice_em_cache(api, monkeypatch):
    bc.indicador("income")
    bc.configurar(ttl=0)

    def offline(p):
        raise OSError("sem rede")
    monkeypatch.setattr(_cliente, "_download", offline)
    assert bc.versao()["versao_dados"] == "v1teste"
    assert len(bc.indicador("income")) == 2                     # já estava em cache


def test_limpar_cache(api, tmp_path):
    bc.indicadores()
    bc.limpar_cache()
    assert not (tmp_path / "cache").exists()
