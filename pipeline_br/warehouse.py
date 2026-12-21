"""Warehouse DuckDB: raw/ e web/data/ → staging → marts (data/warehouse/brasilciv.duckdb) e Parquet (data/marts/).

Camadas (nomes no estilo dbt):
  raw_*   tabelas registradas aqui, sem transformação (CSV lido direto pelo DuckDB; XLS, GeoJSON, pickle e
          JSON do build via Python/Arrow)
  stg_*   sql/01_staging.sql: tipos, códigos com 7 dígitos, nomes limpos, valores em reais (não em mil)
  dim_*, fct_*, bridge_*, vw_*   sql/02_marts.sql: o modelo dimensional
"""

from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import duckdb
import pyarrow as pa
import xlrd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RAW = ROOT / "raw"
WEB = ROOT / "web" / "data"
DB = ROOT / "data" / "warehouse" / "brasilciv.duckdb"
MARTS = ROOT / "data" / "marts"
sys.path.insert(0, str(HERE))

REGIAO = {"1": "Norte", "2": "Nordeste", "3": "Sudeste", "4": "Sul", "5": "Centro-Oeste"}
MART_PREFIXES = ("dim_", "fct_", "bridge_")


def _arrow(rows: list[dict]) -> pa.Table:
    return pa.Table.from_pylist(rows)


def register_raw(con: duckdb.DuckDBPyConnection) -> None:
    from world_br import UF
    csv = lambda f, **o: con.read_csv(str(RAW / f), **o)  # noqa: E731
    con.register("raw_pib_csv", csv("pib_municipios_2021.csv", all_varchar=True))
    con.execute("CREATE OR REPLACE TABLE raw_pib_municipal AS SELECT * FROM raw_pib_csv")
    con.register("raw_perfil_csv", csv("perfis_2021.csv", all_varchar=True))
    con.execute("CREATE OR REPLACE TABLE raw_perfil AS SELECT * FROM raw_perfil_csv")
    con.execute(f"CREATE OR REPLACE TABLE raw_idhm AS SELECT * FROM read_csv('{RAW / 'ipea_idh.csv'}', all_varchar=true)")
    con.register("raw_sede_csv", csv("mun.csv", all_varchar=True))
    con.execute("CREATE OR REPLACE TABLE raw_sede AS SELECT * FROM raw_sede_csv")
    siga = []
    for ln in open(RAW / "aneel_siga.txt", encoding="utf-8"):
        f = ln.rstrip("\n").split("|")
        if f[0] == "S":
            siga.append({"id_usina": f"S{len(siga)}", "nome": f[2], "tipo": f[1], "capacidade_mw": float(f[3]), "lat": float(f[4]),
                         "lon": float(f[5]), "ano_inicio": int(f[6]) if f[6].isdigit() else None, "municipios": f[7], "n_usinas": 1})
        elif f[0] == "C":
            siga.append({"id_usina": f"C{len(siga)}", "nome": f[6], "tipo": {"w": "wind", "s": "solar", "b": "biomass"}[f[1]],
                         "capacidade_mw": float(f[2]), "lat": float(f[3]), "lon": float(f[4]), "ano_inicio": None,
                         "municipios": None, "n_usinas": int(f[5])})
    if siga:
        con.register("t", _arrow(siga))
        con.execute("CREATE OR REPLACE TABLE raw_siga AS SELECT * FROM t")
        con.unregister("t")
    else:  # arquivo não reduzido (CSV bruto da ANEEL baixado pelo espelho): tabela vazia com o mesmo esquema
        con.execute("CREATE OR REPLACE TABLE raw_siga (id_usina VARCHAR, nome VARCHAR, tipo VARCHAR, capacidade_mw DOUBLE, "
                    "lat DOUBLE, lon DOUBLE, ano_inicio BIGINT, municipios VARCHAR, n_usinas BIGINT)")

    con.register("t", _arrow([{"cod_uf": c, "sigla": s, "nome": n, "regiao": REGIAO[c[0]]} for c, (s, n) in UF.items()]))
    con.execute("CREATE OR REPLACE TABLE raw_uf AS SELECT * FROM t")

    rows = []
    book = xlrd.open_workbook(RAW / "Composicao_RMs_RIDEs_AglomUrbanas_2021_v2.xls")
    for sh, tipo in ((0, "RM"), (1, "AU")):
        s = book.sheet_by_index(sh)
        for r in range(1, s.nrows):
            v = s.row_values(r)
            rows.append({"tipo": tipo, "cod_categoria": str(v[6]), "nome_categoria": str(v[7]), "cod_municipio": str(v[12])[:7]})
    con.register("t", _arrow(rows))
    con.execute("CREATE OR REPLACE TABLE raw_rm AS SELECT * FROM t")

    W = pickle.load(open(HERE / "_cache" / "world.pkl", "rb"))
    con.register("t", _arrow([{"cod_municipio": g, "nome": n, "area_km2": round(a, 3)}
                              for g, n, a in zip(W["mun_ids"], W["mun_names"], W["mun_area"])]))
    con.execute("CREATE OR REPLACE TABLE raw_malha AS SELECT * FROM t")
    con.register("t", _arrow([{"cod_municipio": W["mun_ids"][m], "cell": int(cell), "n_pontos": int(n)}
                              for cell, cnt in W["cell_mun_pts"].items() for m, n in cnt.items()]))
    con.execute("CREATE OR REPLACE TABLE raw_municipio_hex AS SELECT * FROM t")

    world = json.load(open(WEB / "world.json"))
    states = world["states"]
    hexes = []
    for i, o in enumerate(world["owner"]):
        if o == -1 and world["water"][i] == 1:
            continue  # oceano aberto fica de fora
        c = world["county"][i]
        hexes.append({"cell": i, "col": i % world["grid"]["cols"], "row": i // world["grid"]["cols"],
                      "uf": states[o]["abbr"] if o >= 0 else None, "estrangeiro": o == -2,
                      "cod_municipio": world["counties"][c]["geoid"] if c >= 0 else None,
                      "agua": world["water"][i], "elevacao_m": world["elev"][i], "relevo": world["relief"][i],
                      "cobertura": world["cover"][i],
                      **{f"pct_{k}": v[i] for k, v in world["pct"].items()}})
    con.register("t", _arrow(hexes))
    con.execute("CREATE OR REPLACE TABLE raw_hex AS SELECT * FROM t")

    cities = json.load(open(WEB / "cities.json"))
    con.register("t", _arrow([{
        "id_cidade": c["id"], "nome": c["name"], "nome_completo": c["full"], "metropolitana": c["metro"],
        "capital_federal": c["capital"], "capital_estadual": c.get("state_capital", False), "ufs": ",".join(c["states"]),
        "populacao": c["population"], "pib": c["gdp"], "idhm_2010": c.get("idhm"), "cell": c["cell"],
        "n_municipios": len(c["counties"]), "n_hexes": len(c["footprint"]),
        "rank_populacao": c["ranks"]["population"], "rank_pib": c["ranks"]["gdp"]} for c in cities]))
    con.execute("CREATE OR REPLACE TABLE raw_cidade AS SELECT * FROM t")
    seen, rows = set(), []
    for c in cities:
        for g in c["counties"]:
            if g not in seen:
                seen.add(g)
                rows.append({"cod_municipio": g, "id_cidade": c["id"]})
    con.register("t", _arrow(rows))
    con.execute("CREATE OR REPLACE TABLE raw_cidade_municipio AS SELECT * FROM t")

    # usina → hex/município pela mesma regra do econ_br (hex de terra mais próximo da coordenada)
    from econ_geo import locate_points
    plants = con.execute("SELECT id_usina, lon, lat FROM raw_siga").fetchall()
    loc = locate_points([(lon, lat) for _, lon, lat in plants])
    con.register("t", _arrow([{"id_usina": pid, "cell": cell, "cod_municipio": mun} for (pid, _, _), (cell, mun) in zip(plants, loc)]))
    con.execute("CREATE OR REPLACE TABLE raw_usina_hex AS SELECT * FROM t")
    con.unregister("t")


def build(log=print, export: bool = True) -> Path:
    DB.parent.mkdir(parents=True, exist_ok=True)
    if DB.exists():
        DB.unlink()
    con = duckdb.connect(str(DB))
    register_raw(con)
    for sql in sorted((HERE / "sql").glob("*.sql")):
        con.execute(sql.read_text())
        log(f"  sql {sql.name}")
    tables = [r[0] for r in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='main' ORDER BY 1").fetchall()]
    for t in tables:
        if t.startswith(("stg_",) + MART_PREFIXES):
            n = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            log(f"  {t:<28} {n:>8} linhas")
    if export:
        MARTS.mkdir(parents=True, exist_ok=True)
        for t in tables:
            if t.startswith(MART_PREFIXES):
                con.execute(f"COPY {t} TO '{MARTS / (t + '.parquet')}' (FORMAT parquet)")
        log(f"  marts em Parquet → {MARTS.relative_to(ROOT)}")
    con.close()
    return DB


if __name__ == "__main__":
    build()
