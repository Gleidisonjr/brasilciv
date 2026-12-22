"""Verificações de qualidade: fontes, warehouse e web/data (contratos de docs/DATA_CONTRACTS.md).

Cada verificação devolve (nível, mensagem) com nível PASS, NOTE, WARN ou FAIL. `main()` imprime o relatório e
sai com código 1 se houver FAIL (ou WARN, com --strict). As funções `check_*` são puras sobre os arquivos, para
os testes em tests_br/ poderem usá-las.

Referências nacionais (IBGE): PIB 2021 = R$ 9,012 tri (Contas Nacionais / PIB dos Municípios);
população estimada 2021 = 213,3 mi.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WEB = ROOT / "web" / "data"
DB = ROOT / "data" / "warehouse" / "brasilciv.duckdb"
sys.path.insert(0, str(HERE))

N_MUNICIPIOS = 5570
N_UF = 27
REF = {2021: {"pib": 9.012e12, "populacao": 213.3e6},
       # nation.json: PIB 2023 e estimativa de população de 2026 (docs/metodologia/numeros-de-referencia.md)
       2025: {"pib": 10_943_345_438_880, "populacao": 214_211_951}}
TOL = 0.01

CORE = ["world", "cities", "nation", "states", "lenses", "counties", "resources", "sources"]
OPTIONAL = ["infrastructure", "power", "military", "wonders", "trade", "citizens", "districts", "disasters"]


def _load(name: str, web: Path = WEB):
    p = web / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


def _neighbours(cols: int, rows: int, i: int) -> set[int]:
    c, r = i % cols, i // cols
    off = ((1, 0), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1)) if r % 2 == 0 else ((1, 0), (1, 1), (0, 1), (-1, 0), (0, -1), (1, -1))
    return {(r + dr) * cols + (c + dc) for dc, dr in off if 0 <= c + dc < cols and 0 <= r + dr < rows}


# --- fontes -------------------------------------------------------------------------------------------------------

def check_sources() -> list[tuple[str, str]]:
    import sources
    return sources.verify()


# --- web/data ----------------------------------------------------------------------------------------------------

def check_world(w: dict) -> list[tuple[str, str]]:
    out = []
    g = w["grid"]
    n = g["cols"] * g["rows"]
    for k in ("owner", "county", "elev", "water", "relief", "cover"):
        if len(w[k]) != n:
            out.append(("FAIL", f"world.{k}: {len(w[k])} valores ≠ {n} hexes"))
    for k, v in w["pct"].items():
        if len(v) != n or any(not 0 <= x <= 100 for x in v):
            out.append(("FAIL", f"world.pct.{k} fora de 0..100 ou tamanho errado"))
    ns = len(w["states"])
    if ns != N_UF:
        out.append(("FAIL", f"world.states: {ns} ≠ {N_UF}"))
    bad = [o for o in w["owner"] if not (o in (-1, -2) or 0 <= o < ns)]
    if bad:
        out.append(("FAIL", f"world.owner: {len(bad)} valores inválidos"))
    land = [i for i, o in enumerate(w["owner"]) if o >= 0]
    if any(w["water"][i] != 0 for i in land):
        out.append(("FAIL", "hex brasileiro marcado como água"))
    nc = len(w["counties"])
    if any(not (-1 <= c < nc) for c in w["county"]):
        out.append(("FAIL", "world.county fora do intervalo"))
    sem_mun = sum(1 for i in land if w["county"][i] < 0)
    out.append(("WARN" if sem_mun else "PASS", f"world: {len(land)} hexes brasileiros, {sem_mun} sem município"))
    by_state = Counter(w["owner"][i] for i in land)
    vazios = [w["states"][s]["abbr"] for s in range(ns) if not by_state[s]]
    out.append(("FAIL" if vazios else "PASS", f"todos os estados têm hexes{': faltam ' + ', '.join(vazios) if vazios else ''}"))
    if not w.get("projection", {}).get("albers"):
        out.append(("FAIL", "world.projection.albers ausente (o frontend precisa dela)"))
    return out


def check_cities(cities: list, w: dict) -> list[tuple[str, str]]:
    out = []
    owner = w["owner"]
    need = {"id", "name", "full", "states", "metro", "capital", "x", "y", "cell", "population", "yields", "gdp", "counties", "footprint", "ranks", "peers"}
    miss = [c.get("id") for c in cities if not need <= c.keys()]
    if miss:
        out.append(("FAIL", f"cities: {len(miss)} sem campos obrigatórios (ex. {miss[:3]})"))
    ids = [c["id"] for c in cities]
    if len(set(ids)) != len(ids):
        out.append(("FAIL", "cities: ids repetidos"))
    if [c["population"] for c in cities] != sorted((c["population"] for c in cities), reverse=True):
        out.append(("FAIL", "cities não está em ordem de população"))
    off = [c["id"] for c in cities if owner[c["cell"]] < 0]
    if off:
        out.append(("FAIL", f"cities: {len(off)} com cell fora da terra brasileira"))
    empty = [c["id"] for c in cities if not c["footprint"] or c["cell"] not in c["footprint"]]
    out.append(("FAIL" if empty else "PASS", f"cities: pegada não vazia e contém o hex do estandarte ({len(cities)} cidades)"))
    cells = Counter(c["cell"] for c in cities)
    dup = sum(1 for v in cells.values() if v > 1)
    out.append(("WARN" if dup else "PASS", f"cities: {dup} hexes com mais de um estandarte"))
    caps = [c["name"] for c in cities if c["capital"]]
    out.append(("PASS" if caps == ["Brasília"] else "FAIL", f"capital federal: {caps}"))
    known = set(ids)
    if any(p not in known for c in cities for p in c["peers"]):
        out.append(("FAIL", "cities: peers apontam para ids inexistentes"))
    for k in ("population", "gdp"):
        r = sorted(c["ranks"][k] for c in cities if c["ranks"][k] is not None)
        if r != list(range(1, len(r) + 1)):
            out.append(("FAIL", f"cities.ranks.{k} não é uma permutação 1..N"))
    return out


def check_states_nation(states: list, nation: dict, w: dict) -> list[tuple[str, str]]:
    out = []
    if [s["abbr"] for s in states] != [s["abbr"] for s in w["states"]]:
        out.append(("FAIL", "states.json fora da ordem de world.states"))
    n = nation["nation"]
    for k in ("population", "gdp"):
        tot = sum(s[k] for s in states)
        ok = math.isclose(tot, n[k], rel_tol=1e-9)
        out.append(("PASS" if ok else "FAIL", f"soma dos estados = Brasil em {k} ({tot:,.0f})"))
    ref = REF.get(nation.get("year"))
    if ref:
        for k, key in (("pib", "gdp"), ("populacao", "population")):
            dev = n[key] / ref[k] - 1
            out.append(("PASS" if abs(dev) <= TOL else "FAIL",
                        f"{k} nacional {n[key]:,.0f} vs IBGE {ref[k]:,.0f} ({dev:+.2%}, tolerância {TOL:.0%})"))
    else:
        out.append(("NOTE", f"sem referência nacional cadastrada para {nation.get('year')}"))
    keys = [y["key"] for y in nation["yields"]]
    if any(k not in n["yields"] for k in keys):
        out.append(("FAIL", "nation.yields sem valor nacional"))
    labels = [s.get("label") for s in states]
    out.append(("PASS" if all(labels) else "WARN", f"rótulos de estado: {sum(1 for l in labels if l)}/{len(states)}"))
    return out


def check_lenses(lenses: dict, w: dict, sources: list | None) -> list[tuple[str, str]]:
    out = []
    n = w["grid"]["cols"] * w["grid"]["rows"]
    src_ids = {s["id"] for s in sources or []}
    groups = {g["id"] for g in lenses["groups"]}
    ids = [l["id"] for l in lenses["lenses"]]
    if len(set(ids)) != len(ids):
        out.append(("FAIL", "lentes com id repetido"))
    for l in lenses["lenses"]:
        vals = l["values"]
        if len(vals) != n:
            out.append(("FAIL", f"lente {l['id']}: {len(vals)} valores ≠ {n}"))
            continue
        if l["group"] not in groups:
            out.append(("FAIL", f"lente {l['id']}: grupo {l['group']} inexistente"))
        if sources is not None and l.get("source") not in src_ids:
            out.append(("WARN", f"lente {l['id']}: fonte {l.get('source')} não está em sources.json"))
        foreign = sum(1 for i, v in enumerate(vals) if v is not None and w["owner"][i] < 0)
        if foreign:
            out.append(("FAIL", f"lente {l['id']}: {foreign} valores fora do Brasil"))
        nums = [v for v in vals if v is not None]
        if l["format"] == "category":
            nc = len(l["categories"])
            if any(not (isinstance(v, int) and 0 <= v < nc) for v in nums) or len(l["ramp"]) != nc:
                out.append(("FAIL", f"lente {l['id']}: categoria fora do intervalo"))
        else:
            d0, d1 = l["domain"]
            if not d0 < d1:
                out.append(("FAIL", f"lente {l['id']}: domínio invertido {l['domain']}"))
            if l["scale"] == "log" and d0 <= 0:
                out.append(("FAIL", f"lente {l['id']}: escala log com domínio ≤ 0"))
            # variações (crescimento) podem passar de 100% ou ser negativas; participações não
            growth = "growth" in l["id"] or "cresc" in l.get("name", "").lower()
            if l["format"] == "pct" and not growth and any(not -1e-9 <= v <= 1 + 1e-9 for v in nums):
                out.append(("FAIL", f"lente {l['id']}: percentual fora de 0..1"))
        land = sum(1 for o in w["owner"] if o >= 0)
        out.append(("PASS", f"lente {l['id']}: {len(nums)}/{land} hexes com valor"))
    return out


def check_counties(cdoc: dict, w: dict) -> list[tuple[str, str]]:
    out = []
    cols = cdoc["columns"]
    if [f["key"] for f in cdoc["fields"]] != cols:
        out.append(("FAIL", "counties.fields fora da ordem de columns"))
    if len(cdoc["rows"]) != len(w["counties"]):
        out.append(("FAIL", f"counties: {len(cdoc['rows'])} linhas ≠ {len(w['counties'])} municípios no mapa"))
    gi = cols.index("geoid")
    if [r[gi] for r in cdoc["rows"]] != [c["geoid"] for c in w["counties"]]:
        out.append(("FAIL", "counties fora da ordem de world.counties"))
    if any(len(r) != len(cols) for r in cdoc["rows"]):
        out.append(("FAIL", "counties: linha com número errado de colunas"))
    pi = cols.index("population")
    neg = [r[gi] for r in cdoc["rows"] if r[pi] is not None and r[pi] <= 0]
    out.append(("FAIL" if neg else "PASS", f"counties: população positiva ({len(cdoc['rows'])} municípios)"))
    return out


def check_resources(res: dict, w: dict) -> list[tuple[str, str]]:
    types = {t["id"] for t in res["types"]}
    OFFSHORE = {"platform"}  # plataformas de petróleo ficam no mar
    bad = [it for it in res["items"] if it["type"] not in types or (w["owner"][it["cell"]] < 0 and it["type"] not in OFFSHORE)]
    off = sum(1 for it in res["items"] if it["type"] in OFFSHORE)
    out = [("FAIL" if bad else "PASS", f"resources: {len(res['items'])} itens de tipos conhecidos, em terra ou no mar ({off} plataformas)")]
    neg = [it for it in res["items"] if it.get("value") is not None and it["value"] < 0]
    if neg:
        out.append(("FAIL", f"resources: {len(neg)} valores negativos"))
    return out


def check_infrastructure(doc: dict, w: dict) -> list[tuple[str, str]]:
    cols, rows = w["grid"]["cols"], w["grid"]["rows"]
    bad = [l for l in doc.get("roads", []) + doc.get("rail", []) if not (l[0] < l[1] and l[1] in _neighbours(cols, rows, l[0]))]
    return [("FAIL" if bad else "PASS", f"infrastructure: {len(doc.get('roads', []))} rodovias e {len(doc.get('rail', []))} ferrovias ligam hexes vizinhos")]


def check_power(doc: dict, w: dict) -> list[tuple[str, str]]:
    """power.json (camada opcional de energia): ligações entre vizinhos, índices de linha válidos, subestações em hexes."""
    cols, rows = w["grid"]["cols"], w["grid"]["rows"]
    links, lines = doc.get("links", []), doc.get("lines", [])
    bad = [l for l in links if not (l[0] < l[1] and l[1] in _neighbours(cols, rows, l[0])) or not (0 <= l[4] < len(lines))]
    n = cols * rows
    bad_se = [x for x in doc.get("substations", []) if not (0 <= x.get("cell", -1) < n)]
    return [("FAIL" if bad or bad_se else "PASS",
             f"power: {len(links)} ligações de transmissão entre vizinhos, {len(doc.get('substations', []))} subestações em hexes válidos")]


def check_web(web: Path = WEB) -> list[tuple[str, str]]:
    out = []
    data = {n: _load(n, web) for n in CORE}
    for n in CORE:
        if data[n] is None:
            out.append(("FAIL", f"web/data/{n}.json ausente"))
    if data["world"] is None:
        return out
    w = data["world"]
    out += check_world(w)
    if data["cities"] is not None:
        out += check_cities(data["cities"], w)
    if data["states"] is not None and data["nation"] is not None:
        out += check_states_nation(data["states"], data["nation"], w)
    if data["lenses"] is not None:
        out += check_lenses(data["lenses"], w, data["sources"])
    if data["counties"] is not None:
        out += check_counties(data["counties"], w)
    if data["resources"] is not None:
        out += check_resources(data["resources"], w)
    infra = _load("infrastructure", web)
    if infra is not None:
        out += check_infrastructure(infra, w)
    power = _load("power", web)
    if power is not None:
        out += check_power(power, w)
    known = set(CORE) | set(OPTIONAL)
    for p in sorted(web.glob("*.json")):
        if p.stem not in known:
            out.append(("NOTE", f"web/data/{p.name}: arquivo sem verificação dedicada (só JSON válido)"))
        try:
            json.loads(p.read_text())
        except json.JSONDecodeError as e:
            out.append(("FAIL", f"{p.name}: JSON inválido ({e})"))
    return out


def check_pack(web: Path = WEB) -> list[tuple[str, str]]:
    """web/data/pack/ (pipeline_br/empacota_br.py): cada arquivo decodifica para o JSON original, sem sobras."""
    pack = web / "pack"
    man = pack / "manifest.json"
    if not man.exists():
        return [("NOTE", "pacote do site não gerado (python pipeline_br/empacota_br.py; o deploy do Pages gera)")]
    import empacota_br as E
    m = json.loads(man.read_text())
    out, bad = [], []
    lendo = lambda f: E.decodifica(json.loads((pack / f).read_text())["dados"])  # noqa: E731
    originais = {p.stem for p in web.glob("*.json")}
    faltam = sorted(originais - set(m["arquivos"]))
    if faltam:
        out.append(("FAIL", f"pacote desatualizado: sem {', '.join(faltam)} (rode python pipeline_br/empacota_br.py)"))
    for nome, f in m["arquivos"].items():
        orig = _load(nome, web)
        if not (pack / f).exists() or orig is None:
            bad.append(nome)
            continue
        obj = lendo(f)
        if nome == "lenses":
            obj.pop("_pack", None)
            grupos = {g: lendo(gf) for g, gf in m.get("lentes", {}).items() if (pack / gf).exists()}
            obj = E.junta_lentes(obj, grupos)
        if obj != orig:
            bad.append(nome)
    out.append(("FAIL" if bad else "PASS",
                f"pacote do site: {len(m['arquivos'])} arquivos e {len(m.get('lentes', {}))} grupos de lentes "
                + (f"diferentes dos JSON: {', '.join(bad)} (rode python pipeline_br/empacota_br.py)" if bad
                   else "iguais aos JSON de web/data")))
    return out


# --- warehouse ---------------------------------------------------------------------------------------------------

def check_warehouse(db: Path = DB) -> list[tuple[str, str]]:
    if not db.exists():
        return [("NOTE", "warehouse ainda não construído (python -m pipeline_br warehouse)")]
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    q = lambda s: con.execute(s).fetchone()  # noqa: E731
    out = []
    n, nu = q("SELECT count(*), count(DISTINCT cod_municipio) FROM dim_municipio")
    out.append(("PASS" if n == nu == N_MUNICIPIOS else "FAIL", f"dim_municipio: {n} linhas, {nu} códigos únicos (esperado {N_MUNICIPIOS})"))
    (nf,) = q("SELECT count(*) FROM fct_pib_municipal f ANTI JOIN dim_municipio d USING (cod_municipio)")
    out.append(("PASS" if nf == 0 else "FAIL", f"fct_pib_municipal: {nf} linhas sem município (integridade referencial)"))
    neg, negvab, nullpop = q("SELECT count(*) FILTER (WHERE pib <= 0), count(*) FILTER (WHERE vab_agro < 0 OR vab_industria < 0 OR vab_servicos < 0), count(*) FILTER (WHERE populacao IS NULL OR populacao <= 0) FROM fct_pib_municipal")
    out.append(("PASS" if neg == 0 and nullpop == 0 else "FAIL", f"PIB e população positivos ({neg} PIB ≤ 0, {nullpop} sem população)"))
    out.append(("WARN" if negvab else "PASS", f"{negvab} município(s) com VAB setorial negativo (o IBGE publica assim; os totais ficam corretos)"))
    ano, pib, pop = q("SELECT any_value(ano), sum(pib), sum(populacao) FROM fct_pib_municipal")
    ref = REF.get(ano)
    if ref:
        for k, v in (("pib", pib), ("populacao", pop)):
            dev = v / ref[k] - 1
            out.append(("PASS" if abs(dev) <= TOL else "FAIL", f"warehouse: {k} {ano} soma {v:,.0f} ({dev:+.2%} vs IBGE)"))
    (nuf,) = q("SELECT count(*) FROM dim_uf")
    out.append(("PASS" if nuf == N_UF else "FAIL", f"dim_uf: {nuf} unidades"))
    (sem_uf,) = q("SELECT count(*) FROM dim_municipio WHERE uf IS NULL OR lat IS NULL")
    out.append(("PASS" if sem_uf == 0 else "FAIL", f"dim_municipio: {sem_uf} sem UF ou coordenadas"))
    (bad_share,) = q("SELECT count(*) FROM (SELECT cod_municipio, sum(parcela_do_municipio) s FROM bridge_municipio_hex GROUP BY 1) WHERE abs(s - 1) > 1e-9")
    out.append(("PASS" if bad_share == 0 else "FAIL", f"bridge_municipio_hex: parcelas somam 1 por município ({bad_share} erros)"))
    (dup_rm,) = q("SELECT count(*) FROM (SELECT cod_municipio, count(DISTINCT id_rm) n FROM bridge_municipio_rm GROUP BY 1) WHERE n > 1")
    out.append(("NOTE" if dup_rm else "PASS", f"{dup_rm} município(s) em mais de um recorte metropolitano"))
    (sem_hex,) = q("SELECT count(*) FROM fct_usina WHERE cell IS NULL")
    out.append(("PASS" if sem_hex == 0 else "FAIL", f"fct_usina: {sem_hex} usinas sem hex"))
    con.close()
    return out


def main(strict: bool = False, sem_raw: bool = False) -> int:
    """sem_raw: ambiente sem raw/ (CI de PR) — arquivo-fonte ausente vira NOTE; o resto continua valendo."""
    import contratos
    fontes = check_sources()
    if sem_raw:
        fontes = [("NOTE" if lvl == "FAIL" and "ausente" in m else lvl, m) for lvl, m in fontes]
    report = [("fontes", fontes), ("web/data", check_web()), ("pacote do site", check_pack()), ("contratos (Pandera)", contratos.validar()),
              ("warehouse", check_warehouse())]
    counts = Counter()
    for title, lines in report:
        print(f"== {title}")
        for lvl, msg in lines:
            counts[lvl] += 1
            if lvl != "PASS" or len(lines) < 40:
                print(f"  {lvl:<4} {msg}")
    print("== resumo: " + ", ".join(f"{counts[k]} {k}" for k in ("PASS", "NOTE", "WARN", "FAIL")))
    if counts["FAIL"] or (strict and counts["WARN"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main("--strict" in sys.argv, "--sem-raw" in sys.argv))
