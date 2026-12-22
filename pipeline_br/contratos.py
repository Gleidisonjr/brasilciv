"""Contratos de dados (Pandera) para os JSON de web/data/ que o site e o dbt consomem.

docs/DATA_CONTRACTS.md descreve os arquivos em texto; aqui o contrato vira código executável. Cada JSON é
achatado em DataFrames (uma linha por município, campo, lente, fonte ou cidade) e validado com `lazy=True`, para o
relatório listar todas as violações de uma vez. Os contratos checam estrutura, tipos, chaves e faixas que não
podem ser violadas por nenhum dado novo (código IBGE de 7 dígitos, UF válida, população positiva, URL oficial,
fonte registrada em sources.json...). Faixas por indicador ficam nos testes do dbt (dbt/), que conhecem as exceções.

Rodado por `python -m pipeline_br check` (seção "contratos"). Sem pandera instalado, a seção vira NOTE.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "web" / "data"

UFS = ["AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR",
       "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"]
N_MUNICIPIOS = 5571  # malha 2022 do IBGE + Boa Esperança do Norte (MT)
FORMATOS_CAMPO = ["text", "int", "float", "pct", "usd", "money", "km2"]
FORMATOS_LENTE = ["pct", "float", "int", "usd", "money", "category", "years"]
SENTIDOS = ["good", "bad", "neutral"]
ESCALAS = ["linear", "log"]


def _load(nome: str, web: Path):
    p = web / f"{nome}.json"
    return json.loads(p.read_text()) if p.exists() else None


def schemas(fontes: set[str], n_hexes: int | None = None, grupos: set[str] | None = None) -> dict:
    """Schemas Pandera. `fontes`, `n_hexes` e `grupos` vêm dos próprios arquivos (integridade referencial)."""
    import pandera.pandas as pa
    from pandera.pandas import Check, Column, DataFrameSchema

    em_fontes = Check.isin(sorted(fontes), error="fonte fora de sources.json")

    municipios = DataFrameSchema(
        {
            "geoid": Column(str, Check.str_matches(r"^[1-5]\d{6}$"), unique=True, nullable=False),
            "name": Column(str, Check.str_length(min_value=2), nullable=False),
            "state": Column(str, Check.isin(UFS), nullable=False),
            "population": Column(float, Check.gt(0), nullable=True),
            "land_km2": Column(float, Check.gt(0), nullable=True),
            # demais colunas: só a regra de tipo que vale para qualquer campo (texto ou número finito)
        },
        checks=[
            Check(lambda df: len(df) == N_MUNICIPIOS, error=f"counties.json deve ter {N_MUNICIPIOS} municípios"),
            Check(lambda df: df["population"].notna().all(), error="município sem população"),
            Check(lambda df: df["geoid"].str[:2].map(lambda c: c in COD_UF).all(), error="código IBGE com UF inexistente"),
        ],
        strict=False,
        coerce=False,
        name="counties.rows",
    )
    campos = DataFrameSchema(
        {
            "key": Column(str, Check.str_matches(r"^[a-z][a-z0-9_]*$"), unique=True),
            "label": Column(str, nullable=False),
            "format": Column(str, Check.isin(FORMATOS_CAMPO)),
            "higher_is": Column(str, Check.isin(SENTIDOS)),
            "source": Column(str, em_fontes),
        },
        checks=[Check(lambda df: df["key"].iloc[:3].tolist() == ["geoid", "name", "state"],
                      error="as três primeiras colunas devem ser geoid, name, state")],
        name="counties.fields",
    )
    lentes = DataFrameSchema(
        {
            "id": Column(str, unique=True),
            "group": Column(str, Check.isin(sorted(grupos or [])) if grupos else None),
            "name": Column(str, nullable=False),
            # passo temas: toda lente diz o que é, a conta, o período e a fonte
            "description": Column(str, [Check.str_contains(p, error=f"descrição sem '{p}'") for p in ("Conta", "Período:", "Fonte:")]),
            "periodo": Column(str, nullable=False),
            "format": Column(str, Check.isin(FORMATOS_LENTE)),
            "scale": Column(str, Check.isin(ESCALAS)),
            "higher_is": Column(str, Check.isin(SENTIDOS)),
            "source": Column(str, em_fontes),
            "n_values": Column(int, Check.eq(n_hexes) if n_hexes else None),
            "domain_min": Column(float, nullable=True),
        },
        checks=[Check(lambda df: ((df["scale"] != "log") | (df["domain_min"] > 0)).all(),
                      error="lente em escala log precisa de domínio > 0")],
        name="lenses.lenses",
    )
    fontes_s = DataFrameSchema(
        {
            "id": Column(str, Check.str_matches(r"^[a-z0-9_]+$"), unique=True),
            "title": Column(str, nullable=False),
            "publisher": Column(str, nullable=False),
            "homepage": Column(str, Check.str_matches(r"^https?://\S+$")),
            "license": Column(str, nullable=False),
            "vintage": Column(str, Check.str_length(min_value=2)),
            "description": Column(str, Check.str_length(min_value=10)),
            "n_files": Column(int, Check.ge(0)),
        },
        name="sources",
    )
    cidades = DataFrameSchema(
        {
            "id": Column(str, unique=True),
            "name": Column(str, nullable=False),
            "population": Column(float, Check.gt(0)),
            "gdp": Column(float, Check.ge(0), nullable=True),
            "cell": Column(int, Check.in_range(0, (n_hexes or 10**9) - 1)),
            "n_counties": Column(int, Check.ge(1)),
            "states_ok": Column(bool, Check.eq(True), required=True),
            "rank_population": Column(int, Check.ge(1)),
        },
        checks=[Check(lambda df: df["rank_population"].is_unique, error="ranks de população repetidos")],
        name="cities",
    )
    _ = pa  # módulo importado para falhar cedo se pandera não estiver instalado
    return {"municipios": municipios, "campos": campos, "lentes": lentes, "fontes": fontes_s, "cidades": cidades}


COD_UF = {"11", "12", "13", "14", "15", "16", "17", "21", "22", "23", "24", "25", "26", "27", "28", "29", "31", "32",
          "33", "35", "41", "42", "43", "50", "51", "52", "53"}


def frames(web: Path = WEB) -> dict[str, pd.DataFrame]:
    """Achata os JSON em DataFrames com tipos estáveis (números como float, contagens como int)."""
    out = {}
    c = _load("counties", web)
    if c is not None:
        df = pd.DataFrame(c["rows"], columns=c["columns"])
        for f in c["fields"]:
            k = f["key"]
            if f["format"] == "text":
                df[k] = df[k].map(lambda v: None if v is None else str(v))
            else:
                df[k] = pd.to_numeric(df[k], errors="coerce").astype(float)
        out["municipios"] = df
        out["campos"] = pd.DataFrame(c["fields"])
    lj = _load("lenses", web)
    if lj is not None:
        out["lentes"] = pd.DataFrame([{
            "id": x["id"], "group": x.get("group"), "name": x.get("name"), "format": x.get("format"),
            "description": x.get("description"), "periodo": x.get("periodo"),
            "scale": x.get("scale"), "higher_is": x.get("higher_is"), "source": x.get("source"),
            "n_values": len(x.get("values") or []),
            "domain_min": float(x["domain"][0]) if x.get("domain") else None} for x in lj["lenses"]])
    s = _load("sources", web)
    if s is not None:
        out["fontes"] = pd.DataFrame([{**{k: x.get(k) for k in ("id", "title", "publisher", "homepage", "license", "vintage",
                                                             "description")}, "n_files": len(x.get("files") or [])}
                                      for x in s])
    ci = _load("cities", web)
    if ci is not None:
        out["cidades"] = pd.DataFrame([{
            "id": x["id"], "name": x["name"], "population": float(x["population"]),
            "gdp": float(x["gdp"]) if x.get("gdp") is not None else None, "cell": int(x["cell"]),
            "n_counties": len(x.get("counties") or []), "states_ok": all(u in UFS for u in x.get("states") or [None]),
            "rank_population": int(x["ranks"]["population"])} for x in ci])
    return out


def validar(web: Path = WEB) -> list[tuple[str, str]]:
    """Valida os contratos e devolve linhas (nível, mensagem) no formato do quality.py."""
    try:
        import pandera.pandas as pa  # noqa: F401
        from pandera.errors import SchemaErrors
    except ImportError:
        return [("NOTE", "pandera não instalado: contratos de web/data não verificados (pip install pandera)")]
    dfs = frames(web)
    fontes = set(dfs["fontes"]["id"]) if "fontes" in dfs else set()
    w = _load("world", web)
    n_hexes = w["grid"]["cols"] * w["grid"]["rows"] if w else None
    lj = _load("lenses", web)
    grupos = {g["id"] for g in lj["groups"]} if lj else None
    sch = schemas(fontes, n_hexes, grupos)
    out = []
    for nome, df in dfs.items():
        s = sch[nome]
        try:
            s.validate(df, lazy=True)
            out.append(("PASS", f"contrato {s.name}: {len(df)} linhas, {len(s.columns)} colunas verificadas"))
        except SchemaErrors as e:
            fc = e.failure_cases
            amostra = "; ".join(f"{r.column}: {r.check} ({r.failure_case})" for r in fc.head(5).itertuples())
            out.append(("FAIL", f"contrato {s.name}: {len(fc)} violações. {amostra}"))
    for nome in ("municipios", "campos", "lentes", "fontes", "cidades"):
        if nome not in dfs:
            out.append(("FAIL", f"contrato {nome}: arquivo ausente em web/data"))
    return out


if __name__ == "__main__":
    for lvl, msg in validar():
        print(f"{lvl:<4} {msg}")
