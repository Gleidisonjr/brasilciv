"""Brasil: API estática (sem servidor) em web/api/v1/, publicada no GitHub Pages.

Tudo sai de web/data/counties.json ("fields" + "rows"), web/data/lenses.json (metadados das lentes de mesmo id) e
web/data/sources.json: não há lista fixa de indicadores, então colunas novas de outros passos entram sozinhas.

Saída (ver docs/API.md e web/api/index.html):
  index.json                 versão da API e dos dados, data de geração, indicadores com metadados e fonte, apelidos
  fontes.json                cópia de sources.json (fonte oficial, edição, URL)
  municipios.json            lista geoid, nome, UF
  indicadores/<id>.json|csv  valor de cada município
  municipios/<geoid>.json    todos os indicadores de um município
  ufs/<UF>.json              estatísticas descritivas por UF (n, mínimo, mediana, máximo; soma só para contagens)
  brasilciv.parquet          tabela longa: geoid, municipio, uf, indicador, ano, valor, valor_texto, unidade, fonte
  openapi.json               especificação OpenAPI 3.1

Uso: python pipeline_br/api_br.py [web_dir]   (padrão: web/ do repositório)
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import shutil
import statistics
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_VERSION = "1.0.0"
BASE_URL = "https://gleidisonjr.github.io/brasilciv/api/v1"

# colunas estruturais do counties.json: identificam o município ou o ligam ao mapa; não são indicadores
ID_COLS = {"geoid", "name", "state"}
MAP_COLS = {"cbsa", "cell"}
# formatos cuja soma por UF faz sentido (contagens e valores em R$ absolutos); o resto (taxas, médias, índices) não soma
ADDITIVE = {"int", "money"}

UF_NOMES = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará",
    "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso",
    "MS": "Mato Grosso do Sul", "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
    "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
    "SE": "Sergipe", "TO": "Tocantins",
}


def slug(s: str) -> str:
    s = re.sub(r"[^\w]+", "_", s or "")  # pontuação (inclusive '–') vira separador antes de tirar os acentos
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def year_of(label: str) -> int | None:
    """Ano de referência citado no rótulo (o maior, ex.: 'jan–out/2026' → 2026); None se o rótulo não cita ano."""
    ys = [int(y) for y in re.findall(r"(?<!\d)(19\d\d|20\d\d)(?!\d)", label or "")]
    return max(ys) if ys else None


def natureza(source: str) -> str:
    if source.startswith("previsao"):
        return "estimativa"      # saída de modelo estatístico do projeto, não é dado observado
    if source.endswith("brasilciv"):
        return "calculo"         # cálculo do projeto sobre dados oficiais
    return "oficial"             # dado (ou razão simples de dados) publicado pela fonte oficial


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _dump(path: Path, obj) -> int:
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    path.write_text(data, encoding="utf-8")
    return len(data.encode())


def indicator_meta(fields: list, lenses: dict, sources: list) -> list[dict]:
    lens_by_id = {l["id"]: l for l in lenses.get("lenses", [])}
    groups = {g["id"]: g["name"] for g in lenses.get("groups", [])}
    src = {s["id"]: s for s in sources}
    out = []
    for f in fields:
        k = f["key"]
        if k in ID_COLS or k in MAP_COLS:
            continue
        lens = lens_by_id.get(k, {})
        # a lente de mesmo id costuma ter a fonte mais precisa (ex.: idhm → ipea_idhm); vale só se existir em sources
        fonte = lens.get("source") if lens.get("source") in src else f.get("source")
        s = src.get(fonte, {})
        fmt = f.get("format") or "float"
        # a coluna pode ser um total e a lente de mesmo id uma taxa (homicídios × homicídios por 100 mil): vale a descrição
        # da coluna; a da lente só entra quando a coluna não tem mais que o próprio rótulo
        desc = f.get("description") or ""
        if desc.strip() in ("", (f.get("label") or "").strip()):
            desc = lens.get("description") or desc
        out.append({
            "id": k,
            "nome": f.get("label") or k,
            "descricao": desc,
            "nota": lens.get("note"),
            "unidade": f.get("unit") or "",
            "formato": fmt,
            "escala": "fração de 0 a 1 (multiplique por 100 para %)" if fmt == "pct" else None,
            "tipo": "texto" if fmt == "text" else "numero",
            "ano": year_of(f.get("label", "")),
            "sentido": f.get("higher_is", "neutral"),
            "grupo": groups.get(lens.get("group")) if lens else None,
            "lente_no_mapa": k in lens_by_id,
            "fonte": fonte,
            "fonte_titulo": s.get("title"),
            "fonte_publicador": s.get("publisher"),
            "fonte_edicao": s.get("vintage"),
            "fonte_url": s.get("homepage"),
            "natureza": natureza(fonte or ""),
        })
    return out


def aliases_for(meta: list[dict], lenses: dict) -> dict:
    """Apelidos legíveis (slug do rótulo e do nome da lente de mesmo id), só os sem ambiguidade."""
    ids = {m["id"] for m in meta}
    nomes = {l["id"]: (l.get("name"), l.get("nome_curto")) for l in lenses.get("lenses", [])}
    cand: dict[str, set] = {}
    for m in meta:
        for name in (m["nome"], *nomes.get(m["id"], ())):
            a = slug(name or "")
            if a and a not in ids:
                cand.setdefault(a, set()).add(m["id"])
    return {a: next(iter(v)) for a, v in sorted(cand.items()) if len(v) == 1}


def describe(vals: list, additive: bool) -> dict:
    nums = [v for v in vals if _num(v) is not None]
    d = {"n": len(vals), "n_com_dado": len(nums)}
    if nums:
        d.update(minimo=min(nums), mediana=statistics.median(nums), maximo=max(nums))
        if additive:
            d["soma"] = sum(nums)
    return d


def openapi(meta: list[dict], ufs: list[str], data_version: str) -> dict:
    ids = [m["id"] for m in meta]
    j = lambda ref: {"description": "OK", "content": {"application/json": {"schema": {"$ref": ref}}}}  # noqa: E731
    p_id = {"name": "id", "in": "path", "required": True, "schema": {"type": "string", "enum": ids},
            "description": "id do indicador (lista em index.json; apelidos em index.json → apelidos)"}
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "API de dados do brasilciv",
            "version": API_VERSION,
            "summary": "Indicadores municipais do Brasil (5.571 municípios) em arquivos estáticos.",
            "description": (
                "API somente leitura servida como arquivos estáticos no GitHub Pages: não há servidor, filtros nem "
                "paginação; cada rota é um arquivo. Valores `pct` são frações de 0 a 1. `null` = sem dado. O campo "
                "`natureza` de cada indicador diz se é dado oficial, cálculo do projeto ou estimativa de modelo. "
                f"Versão dos dados: {data_version}."),
            "license": {"name": "Código MIT; dados conforme a licença de cada fonte (fontes.json)",
                        "identifier": "MIT"},
        },
        "servers": [{"url": BASE_URL}],
        "paths": {
            "/index.json": {"get": {"summary": "Catálogo: versão, indicadores e metadados",
                                    "operationId": "indice", "responses": {"200": j("#/components/schemas/Indice")}}},
            "/fontes.json": {"get": {"summary": "Fontes oficiais (URL, edição, licença)", "operationId": "fontes",
                                     "responses": {"200": {"description": "OK", "content": {"application/json": {
                                         "schema": {"type": "array", "items": {"type": "object"}}}}}}}},
            "/municipios.json": {"get": {"summary": "Lista de municípios", "operationId": "municipios",
                                         "responses": {"200": j("#/components/schemas/Tabela")}}},
            "/indicadores/{id}.json": {"get": {"summary": "Valor de um indicador em todos os municípios",
                                               "operationId": "indicador", "parameters": [p_id],
                                               "responses": {"200": j("#/components/schemas/Indicador")}}},
            "/indicadores/{id}.csv": {"get": {"summary": "O mesmo em CSV (geoid,municipio,uf,valor)",
                                              "operationId": "indicadorCsv", "parameters": [p_id],
                                              "responses": {"200": {"description": "OK",
                                                                    "content": {"text/csv": {}}}}}},
            "/municipios/{geoid}.json": {"get": {
                "summary": "Todos os indicadores de um município", "operationId": "municipio",
                "parameters": [{"name": "geoid", "in": "path", "required": True, "description": "código IBGE de 7 dígitos",
                                "schema": {"type": "string", "pattern": "^[0-9]{7}$"}}],
                "responses": {"200": j("#/components/schemas/Municipio")}}},
            "/ufs/{uf}.json": {"get": {
                "summary": "Estatísticas descritivas dos municípios de uma UF", "operationId": "uf",
                "parameters": [{"name": "uf", "in": "path", "required": True, "schema": {"type": "string", "enum": ufs}}],
                "responses": {"200": j("#/components/schemas/UF")}}},
            "/brasilciv.parquet": {"get": {"summary": "Tabela longa consolidada (Parquet)", "operationId": "parquet",
                                           "responses": {"200": {"description": "OK", "content": {
                                               "application/vnd.apache.parquet": {}}}}}},
        },
        "components": {"schemas": {
            "Meta": {"type": "object", "required": ["id", "nome", "unidade", "formato", "fonte", "natureza"],
                     "properties": {
                         "id": {"type": "string"}, "nome": {"type": "string"}, "descricao": {"type": "string"},
                         "nota": {"type": ["string", "null"]}, "unidade": {"type": "string"},
                         "formato": {"type": "string", "description": "int, float, pct (0–1), usd/money (R$), km2, years, text"},
                         "escala": {"type": ["string", "null"]}, "tipo": {"enum": ["numero", "texto"]},
                         "ano": {"type": ["integer", "null"]}, "sentido": {"enum": ["good", "bad", "neutral"]},
                         "grupo": {"type": ["string", "null"]}, "lente_no_mapa": {"type": "boolean"},
                         "fonte": {"type": "string"}, "fonte_titulo": {"type": ["string", "null"]},
                         "fonte_publicador": {"type": ["string", "null"]}, "fonte_edicao": {"type": ["string", "null"]},
                         "fonte_url": {"type": ["string", "null"]},
                         "natureza": {"enum": ["oficial", "calculo", "estimativa"]},
                         "n_com_dado": {"type": "integer"}}},
            "Indice": {"type": "object", "properties": {
                "api": {"type": "string"}, "versao_dados": {"type": "string"}, "gerado_em": {"type": "string"},
                "edicao": {"type": "string"}, "n_municipios": {"type": "integer"},
                "indicadores": {"type": "array", "items": {"$ref": "#/components/schemas/Meta"}},
                "apelidos": {"type": "object", "additionalProperties": {"type": "string"}},
                "arquivos": {"type": "object"}}},
            "Tabela": {"type": "object", "properties": {
                "colunas": {"type": "array", "items": {"type": "string"}},
                "linhas": {"type": "array", "items": {"type": "array"}}}},
            "Indicador": {"allOf": [{"$ref": "#/components/schemas/Meta"}, {"$ref": "#/components/schemas/Tabela"}]},
            "Municipio": {"type": "object", "properties": {
                "geoid": {"type": "string"}, "nome": {"type": "string"}, "uf": {"type": "string"},
                "versao_dados": {"type": "string"},
                "valores": {"type": "object", "additionalProperties": {"type": ["number", "string", "null"]}}}},
            "UF": {"type": "object", "properties": {
                "uf": {"type": "string"}, "nome": {"type": "string"}, "n_municipios": {"type": "integer"},
                "municipios": {"type": "array", "items": {"type": "string"}},
                "estatisticas": {"type": "object", "additionalProperties": {"type": "object", "properties": {
                    "n": {"type": "integer"}, "n_com_dado": {"type": "integer"}, "minimo": {"type": "number"},
                    "mediana": {"type": "number"}, "maximo": {"type": "number"},
                    "soma": {"type": "number", "description": "só para contagens e valores absolutos"}}}}}},
        }},
    }


def write_parquet(path: Path, rows: list, meta: list[dict], idx: dict) -> int:
    import pyarrow as pa
    import pyarrow.parquet as pq
    cols = {k: [] for k in ("geoid", "municipio", "uf", "indicador", "ano", "valor", "valor_texto", "unidade", "fonte", "natureza")}
    gi, ni, si = idx["geoid"], idx["name"], idx["state"]
    for m in meta:
        j = idx[m["id"]]
        for r in rows:
            v = r[j]
            if v is None:
                continue
            cols["geoid"].append(r[gi]); cols["municipio"].append(r[ni]); cols["uf"].append(r[si])
            cols["indicador"].append(m["id"]); cols["ano"].append(m["ano"])
            cols["valor"].append(float(v) if _num(v) is not None else None)
            cols["valor_texto"].append(None if _num(v) is not None else str(v))
            cols["unidade"].append(m["unidade"]); cols["fonte"].append(m["fonte"]); cols["natureza"].append(m["natureza"])
    schema = pa.schema([("geoid", pa.string()), ("municipio", pa.string()), ("uf", pa.string()),
                        ("indicador", pa.string()), ("ano", pa.int16()), ("valor", pa.float64()),
                        ("valor_texto", pa.string()), ("unidade", pa.string()), ("fonte", pa.string()),
                        ("natureza", pa.string())])
    t = pa.table(cols, schema=schema)
    pq.write_table(t, path, compression="zstd", use_dictionary=True)
    return t.num_rows


def build(web: Path, out: Path | None = None, log=print) -> dict:
    data = web / "data"
    out = out or web / "api" / "v1"
    raw = {n: (data / n).read_bytes() for n in ("counties.json", "lenses.json", "sources.json")}
    cdoc, lenses, sources = (json.loads(raw[n]) for n in ("counties.json", "lenses.json", "sources.json"))
    version = hashlib.sha256(b"".join(raw.values())).hexdigest()[:12]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cols, rows = cdoc["columns"], cdoc["rows"]
    idx = {k: j for j, k in enumerate(cols)}
    fields = cdoc.get("fields") or [{"key": k} for k in cols]
    meta = indicator_meta(fields, lenses, sources)
    alias = aliases_for(meta, lenses)
    gi, ni, si = idx["geoid"], idx["name"], idx["state"]
    rows = sorted(rows, key=lambda r: r[gi])

    for sub in ("indicadores", "municipios", "ufs"):
        shutil.rmtree(out / sub, ignore_errors=True)
        (out / sub).mkdir(parents=True, exist_ok=True)
    size = 0

    for m in meta:
        j = idx[m["id"]]
        vals = [r[j] for r in rows]
        m["n_com_dado"] = sum(v is not None for v in vals)
        nums = [v for v in vals if _num(v) is not None]
        m["minimo"], m["maximo"] = (min(nums), max(nums)) if nums else (None, None)
        doc = dict(m, versao_dados=version, colunas=["geoid", "municipio", "uf", "valor"],
                   linhas=[[r[gi], r[ni], r[si], r[j]] for r in rows])
        size += _dump(out / "indicadores" / f"{m['id']}.json", doc)
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["geoid", "municipio", "uf", "valor"])
        for r in rows:
            w.writerow([r[gi], r[ni], r[si], "" if r[j] is None else r[j]])
        (out / "indicadores" / f"{m['id']}.csv").write_text(buf.getvalue(), encoding="utf-8")
        size += len(buf.getvalue().encode())

    for r in rows:
        doc = {"geoid": r[gi], "nome": r[ni], "uf": r[si], "versao_dados": version,
               "valores": {m["id"]: r[idx[m["id"]]] for m in meta}}
        size += _dump(out / "municipios" / f"{r[gi]}.json", doc)
    size += _dump(out / "municipios.json", {"versao_dados": version, "colunas": ["geoid", "nome", "uf"],
                                           "linhas": [[r[gi], r[ni], r[si]] for r in rows]})

    ufs = sorted({r[si] for r in rows})
    for uf in ufs:
        sel = [r for r in rows if r[si] == uf]
        doc = {"uf": uf, "nome": UF_NOMES.get(uf, uf), "versao_dados": version, "n_municipios": len(sel),
               "nota": ("Estatísticas descritivas dos municípios da UF, sem ponderação. 'soma' só aparece para "
                        "contagens e valores absolutos (formatos int e money) e cobre apenas os municípios com dado "
                        "(compare n_com_dado com n); não é o total oficial da UF."),
               "municipios": [r[gi] for r in sel],
               "estatisticas": {m["id"]: describe([r[idx[m["id"]]] for r in sel], m["formato"] in ADDITIVE)
                                for m in meta if m["tipo"] == "numero"}}
        size += _dump(out / "ufs" / f"{uf}.json", doc)

    size += _dump(out / "fontes.json", sources)
    n_long = write_parquet(out / "brasilciv.parquet", rows, meta, idx)
    size += (out / "brasilciv.parquet").stat().st_size
    index = {
        "api": API_VERSION, "versao_dados": version, "gerado_em": now, "edicao": cdoc.get("vintage", ""),
        "base_url": BASE_URL, "n_municipios": len(rows), "n_indicadores": len(meta), "ufs": ufs,
        "convencoes": {
            "null": "sem dado (não é zero)",
            "pct": "frações de 0 a 1",
            "natureza": {"oficial": "dado publicado pela fonte oficial (ou razão simples entre dados oficiais)",
                         "calculo": "cálculo do projeto sobre dados oficiais (metodologia em docs/)",
                         "estimativa": "saída de modelo estatístico do projeto; não é dado observado"},
            "ano": "ano de referência citado no nome do indicador; null quando o nome não cita (ver fonte_edicao)",
        },
        "indicadores": meta, "apelidos": alias,
        "arquivos": {"fontes": "fontes.json", "municipios": "municipios.json",
                     "indicador": "indicadores/{id}.json", "indicador_csv": "indicadores/{id}.csv",
                     "municipio": "municipios/{geoid}.json", "uf": "ufs/{uf}.json",
                     "parquet": "brasilciv.parquet", "openapi": "openapi.json",
                     "parquet_linhas": n_long},
    }
    size += _dump(out / "index.json", index)
    (out / "openapi.json").write_text(json.dumps(openapi(meta, ufs, version), ensure_ascii=False, indent=1), "utf-8")
    log(f"api: {len(meta)} indicadores, {len(rows)} municípios, {len(ufs)} UFs, parquet {n_long} linhas, "
        f"{size / 1e6:.1f} MB em {out}")
    return index


def check(web: Path) -> list[tuple[str, str]]:
    out = web / "api" / "v1"
    if not (out / "index.json").exists():
        return [("NOTE", "api: web/api/v1 não gerada (python pipeline_br/api_br.py)")]
    idx = json.loads((out / "index.json").read_text("utf-8"))
    res = []
    miss = [m["id"] for m in idx["indicadores"] if not (out / "indicadores" / f"{m['id']}.json").exists()]
    res.append(("FAIL" if miss else "PASS", f"api: {idx['n_indicadores']} indicadores" + (f", faltando {miss}" if miss else "")))
    n = len(list((out / "municipios").glob("*.json")))
    res.append(("PASS" if n == idx["n_municipios"] else "FAIL", f"api: {n} arquivos de município"))
    return res


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "web")
