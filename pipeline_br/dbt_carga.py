"""Carga das fontes do projeto dbt (dbt/) no DuckDB data/warehouse/dbt.duckdb.

O dbt não lê JSON aninhado nem XLS/pickle com conforto, então esta etapa faz só o "EL" do ELT: copia os dados
sem regra de negócio para dois esquemas, e todo o "T" fica nos modelos dbt.

  web     sempre: os JSON versionados em web/data/ (municípios, campos, cidades, UFs, fontes, lentes, recursos,
          hexes). É o que roda na CI, onde raw/ não existe.
  bruto   opcional: as tabelas raw_* do warehouse.py (PIB 2021 com VAB por setor, SIGA completo, RMs, partes de
          cada município em cada hex), só quando raw/ e pipeline_br/_cache/world.pkl existem. Os modelos que
          dependem dele são ligados pela variável dbt `com_brutos`.

Uso: python -m pipeline_br dbt [build|docs|carga] (ver __main__.py), ou importe `carregar()` e `rodar_dbt()`.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
import pyarrow as pa

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WEB = ROOT / "web" / "data"
RAW = ROOT / "raw"
DBT_DIR = ROOT / "dbt"
DB = Path(os.environ.get("BRASILCIV_DUCKDB", ROOT / "data" / "warehouse" / "dbt.duckdb")).resolve()
sys.path.insert(0, str(HERE))


def _load(name: str):
    return json.loads((WEB / f"{name}.json").read_text())


def _tabela(con: duckdb.DuckDBPyConnection, nome: str, t: pa.Table) -> None:
    con.register("_t", t)
    con.execute(f"CREATE OR REPLACE TABLE {nome} AS SELECT * FROM _t")
    con.unregister("_t")


def _linhas(con, nome: str, rows: list[dict], schema: pa.Schema | None = None) -> None:
    _tabela(con, nome, pa.Table.from_pylist(rows, schema=schema))


def carregar_web(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    con.execute("CREATE SCHEMA IF NOT EXISTS web")
    out = {}

    # counties.json: largo (uma coluna por campo, tipada pelo `format` do campo) + catálogo dos campos.
    c = _load("counties")
    fields = c["fields"]
    tipo = {f["key"]: (pa.string() if f["format"] == "text" else pa.float64()) for f in fields}
    cols = c["columns"]
    data = {k: [] for k in cols}
    for r in c["rows"]:
        for k, v in zip(cols, r):
            if v is not None and tipo[k] == pa.string():
                v = str(v)
            elif v is not None:
                v = float(v)
            data[k].append(v)
    _tabela(con, "web.municipios", pa.table({k: pa.array(data[k], type=tipo[k]) for k in cols}))
    _linhas(con, "web.municipios_campos", [
        {"ordem": i, "chave": f["key"], "rotulo": f.get("label"), "formato": f.get("format"), "unidade": f.get("unit"),
         "sentido": f.get("higher_is"), "fonte": f.get("source"), "descricao": f.get("description")}
        for i, f in enumerate(fields)])
    out["municipios"] = len(c["rows"])

    cities = _load("cities")
    _linhas(con, "web.cidades", [{
        "id_cidade": x["id"], "nome": x["name"], "nome_completo": x["full"], "metropolitana": x["metro"],
        "capital_federal": x["capital"], "capital_estadual": x.get("state_capital", False), "ufs": ",".join(x["states"]),
        "populacao": x.get("population"), "pib": x.get("gdp"), "idhm_2010": x.get("idhm"), "cell": x["cell"],
        "rank_populacao": x["ranks"]["population"], "rank_pib": x["ranks"]["gdp"]} for x in cities])
    _linhas(con, "web.cidades_municipios", [{"id_cidade": x["id"], "cod_municipio": g, "ordem": i}
                                             for x in cities for i, g in enumerate(x["counties"])])
    out["cidades"] = len(cities)

    states = _load("states")
    _linhas(con, "web.ufs", [{"cod_uf": s["fips"], "sigla": s["abbr"], "nome": s["name"], "populacao": s.get("population"),
                              "pib": s.get("gdp"), "idhm_2010": s.get("idhm")} for s in states])
    out["ufs"] = len(states)

    sources = _load("sources")
    _linhas(con, "web.fontes", [{
        "id_fonte": s["id"], "titulo": s.get("title"), "publicador": s.get("publisher"), "pagina": s.get("homepage"),
        "licenca": s.get("license"), "edicao": s.get("vintage"), "descricao": s.get("description"),
        "usada_em": "; ".join(s.get("used_for") or []), "n_arquivos": len(s.get("files") or [])} for s in sources])
    out["fontes"] = len(sources)

    lenses = _load("lenses")
    _linhas(con, "web.lentes", [{
        "id_lente": x["id"], "grupo": x.get("group"), "nome": x.get("name"), "unidade": x.get("unit"),
        "formato": x.get("format"), "escala": x.get("scale"), "sentido": x.get("higher_is"), "fonte": x.get("source"),
        "rampa": x.get("ramp"), "n_valores": len(x.get("values") or [])} for x in lenses["lenses"]])
    out["lentes"] = len(lenses["lenses"])

    res = _load("resources")
    _linhas(con, "web.recursos_tipos", [{"tipo": t["id"], "nome": t["name"], "categoria": t["category"], "unidade": t["unit"],
                                         "fonte": t.get("source"), "descricao": t.get("description")} for t in res["types"]])
    _linhas(con, "web.recursos", [{"ordem": i, "tipo": it["type"], "nome": it.get("name"), "cell": it["cell"],
                                   "valor": it.get("value"), "detalhe": it.get("detail"), "uf": it.get("state"),
                                   "id_cidade": it.get("cbsa")} for i, it in enumerate(res["items"])])
    out["recursos"] = len(res["items"])

    w = _load("world")
    cols_g = w["grid"]["cols"]
    states_w = w["states"]
    hexes = []
    for i, o in enumerate(w["owner"]):
        cty = w["county"][i]
        hexes.append({"cell": i, "col": i % cols_g, "row": i // cols_g,
                      "uf": states_w[o]["abbr"] if o >= 0 else None, "estrangeiro": o == -2,
                      "cod_municipio": w["counties"][cty]["geoid"] if cty >= 0 else None,
                      "agua": w["water"][i], "elevacao_m": w["elev"][i], "relevo": w["relief"][i], "cobertura": w["cover"][i],
                      **{f"pct_{k}": v[i] for k, v in w["pct"].items()}})
    _linhas(con, "web.hexes", hexes)
    out["hexes"] = len(hexes)
    return out


def tem_brutos() -> bool:
    return (RAW / "pib_municipios_2021.csv").exists() and (HERE / "_cache" / "world.pkl").exists()


def tem_esquema_bruto() -> bool:
    con = duckdb.connect(str(DB), read_only=True)
    try:
        return bool(con.execute("SELECT count(*) FROM information_schema.schemata WHERE schema_name = 'bruto'").fetchone()[0])
    finally:
        con.close()


def carregar_brutos(con: duckdb.DuckDBPyConnection) -> bool:
    """Reaproveita warehouse.register_raw, criando as tabelas raw_* no esquema `bruto`."""
    if not tem_brutos():
        return False
    if str(HERE) not in sys.path:  # processos filhos (ex. executor do Dagster) podem não herdar o sys.path
        sys.path.insert(0, str(HERE))
    import warehouse
    con.execute("CREATE SCHEMA IF NOT EXISTS bruto")
    con.execute("USE bruto")
    try:
        warehouse.register_raw(con)
    finally:
        con.execute("USE main")
    return True


def carregar(log=print, brutos: bool | None = None) -> bool:
    """Recria o DuckDB do dbt com as fontes. Devolve True se o esquema `bruto` foi carregado."""
    DB.parent.mkdir(parents=True, exist_ok=True)
    for p in (DB, DB.with_suffix(".duckdb.wal")):
        if p.exists():
            p.unlink()
    con = duckdb.connect(str(DB))
    n = carregar_web(con)
    log("  web: " + ", ".join(f"{k} {v}" for k, v in n.items()))
    ok = False
    if brutos is not False:
        ok = carregar_brutos(con)
        log("  bruto: " + ("raw_* carregadas" if ok else "raw/ ausente, modelos de bruto ficam desligados"))
    con.close()
    return ok


def dbt_exe() -> str:
    exe = shutil.which("dbt") or str(Path(sys.executable).with_name("dbt"))
    return exe


def rodar_dbt(args: list[str], com_brutos: bool, log=print) -> int:
    env = {**os.environ, "BRASILCIV_DUCKDB": str(DB), "DBT_PROFILES_DIR": str(DBT_DIR)}
    if not (DBT_DIR / "dbt_packages" / "dbt_utils").exists():
        r = subprocess.run([dbt_exe(), "deps"], cwd=DBT_DIR, env=env)
        if r.returncode:
            return r.returncode
    full = [dbt_exe(), *args, "--vars", json.dumps({"com_brutos": com_brutos})]
    log("  " + " ".join(full[1:]))
    return subprocess.run(full, cwd=DBT_DIR, env=env).returncode


def publicar_docs(log=print) -> Path:
    """Copia o site de documentação gerado (target/) para web/dbt/, sem caminhos absolutos da máquina."""
    dest = ROOT / "web" / "dbt"
    dest.mkdir(parents=True, exist_ok=True)
    tgt = DBT_DIR / "target"
    for f in ("index.html", "manifest.json", "catalog.json"):
        txt = (tgt / f).read_text()
        if f != "index.html":
            txt = (txt.replace(str(DB), "data/warehouse/dbt.duckdb").replace(str(ROOT) + "/", "")
                   .replace(str(ROOT), "."))
        (dest / f).write_text(txt)
    log(f"  docs → {dest.relative_to(ROOT)}")
    return dest
