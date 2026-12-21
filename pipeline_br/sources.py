"""Registro das fontes brutas: a única fonte de verdade sobre o que o pipeline baixa.

Cada `Source` diz de onde vem o arquivo (o espelho usado hoje, em geral no GitHub), qual é a fonte oficial
equivalente na edição MAIS RECENTE (quando existe), a licença, o ano de referência (`vintage`) e o sha256
esperado. `fetch()` baixa para raw/ com cache e grava raw/manifest.json (url, sha256, bytes, data), que o
Almanaque e a CI usam como proveniência.

Atualidade: os buscadores oficiais pedem sempre o período mais recente publicado (`p/last` no SIDRA, malha do
ano corrente), e `quality.py` avisa (WARN) quando o `vintage` de uma fonte tem mais de 2 anos.

Sobre os endereços oficiais (`official_url` / `official_fetch`): os hosts do governo (ibge.gov.br, gov.br,
noaa.gov) estão bloqueados no ambiente em que este pipeline foi escrito, então os buscadores oficiais estão
escritos mas NÃO TESTADOS. Rode `python -m pipeline_br fetch --official` numa máquina com acesso para usá-los;
qualquer falha cai de volta no espelho.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"
MANIFEST = RAW / "manifest.json"

GH = "https://raw.githubusercontent.com"
NE = f"{GH}/nvkelso/natural-earth-vector/master/geojson"
PIBREPO = f"{GH}/PedroHM45/composicao-pib-brasil/main/data"
JPL = f"{GH}/JPL-Evapotranspiration-Algorithms"

# Período pedido às APIs oficiais: "last" = o mais recente publicado. Fixe um ano com BRASILCIV_YEAR=2023.
YEAR = os.environ.get("BRASILCIV_YEAR", "last")
MAX_AGE_YEARS = 2  # quality.py avisa quando uma fonte é mais velha que isso


@dataclass(frozen=True)
class Source:
    id: str                 # identificador estável (usado em web/data/sources.json)
    file: str               # nome em raw/
    url: str                # espelho usado (baixável daqui)
    title: str
    publisher: str
    license: str
    kind: str               # csv | xls | geojson | raster | binary
    vintage: int            # ano de referência dos dados no arquivo que o pipeline usa hoje
    sha256: str | None = None   # esperado; None = aceita qualquer (fonte que muda)
    official_url: str | None = None
    official_fetch: Callable[[Path], None] | None = field(default=None, compare=False, repr=False)
    static: bool = False    # dado estrutural que não envelhece (geografia física): sem aviso de idade
    notes: str = ""


# --- buscadores das fontes oficiais, sempre na edição mais recente (NÃO TESTADOS: hosts bloqueados) ---------------

SIDRA = "https://apisidra.ibge.gov.br/values"
MALHAS = "https://servicodados.ibge.gov.br/api/v3/malhas"


def _get(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "brasilciv-pipeline/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _sidra(table: int, variables: str, period: str = YEAR, level: str = "n6/all", extra: str = "") -> list[dict]:
    """Uma consulta SIDRA (JSON). A primeira linha da resposta é o cabeçalho e é descartada."""
    return json.loads(_get(f"{SIDRA}/t/{table}/{level}/v/{variables}/p/{period}{extra}", timeout=600))[1:]


def sidra_pib_municipal(dest: Path, period: str = YEAR) -> None:
    """PIB dos Municípios, edição mais recente (tabela SIDRA 5938, `p/last`), no layout de pib_municipios_2021.csv.

    Variáveis: 37 PIB, 513 VAB agropecuária, 517 VAB indústria, 6575 VAB serviços (exceto adm.), 525 VAB
    administração pública, 543 impostos líquidos (mil reais). População do mesmo ano: estimativas (tabela 6579);
    se o ano for o do Censo, usa a contagem do Censo 2022 (tabela 4709). NÃO TESTADO.
    """
    vars_ = {"37": "pib", "513": "vab_agro", "517": "vab_industria", "6575": "vab_servicos",
             "525": "vab_adm_publica", "543": "impostos"}
    rows: dict[str, dict] = {}
    for d in _sidra(5938, ",".join(vars_), period):
        r = rows.setdefault(d["D1C"], {"cod": d["D1C"], "nome": d["D1N"], "ano": d["D3N"]})
        r[vars_[d["D2C"]]] = d["V"]
    year = next(iter(rows.values()))["ano"]
    try:
        pop = _sidra(6579, "9324", year)
    except Exception:  # noqa: BLE001 - em anos de Censo não há estimativa
        pop = _sidra(4709, "93", "2022")
    for d in pop:
        if d["D1C"] in rows:
            rows[d["D1C"]]["populacao"] = d["V"]
    cols = ["cod", "nome", "ano", "impostos", "pib", "vab_adm_publica", "vab_agro", "vab_industria", "vab_servicos", "populacao"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows.values())
    dest.write_text(buf.getvalue(), encoding="utf-8")


def sidra_populacao(dest: Path, period: str = YEAR) -> None:
    """População mais recente por município: estimativas anuais do IBGE (tabela 6579, `p/last`) e a contagem do
    Censo 2022 (tabela 4709), num CSV cod,nome,ano_estimativa,pop_estimativa,pop_censo_2022. NÃO TESTADO."""
    est = {d["D1C"]: d for d in _sidra(6579, "9324", period)}
    cen = {d["D1C"]: d["V"] for d in _sidra(4709, "93", "2022")}
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["cod", "nome", "ano_estimativa", "pop_estimativa", "pop_censo_2022"])
    for cod, d in sorted(est.items()):
        w.writerow([cod, d["D1N"], d["D3N"], d["V"], cen.get(cod)])
    dest.write_text(buf.getvalue(), encoding="utf-8")


def ibge_malha_municipios(dest: Path, year: str | None = None) -> None:
    """Malha municipal mais recente (API de malhas v3; `periodo` = ano corrente, recuando até achar uma publicada),
    em GeoJSON com o esquema do espelho (properties.id / name). NÃO TESTADO."""
    y0 = int(year) if year and year != "last" else datetime.now().year
    last_err = None
    for y in range(y0, y0 - 4, -1):
        url = (f"{MALHAS}/paises/BR?formato=application/vnd.geo+json&qualidade=intermediaria"
               f"&intrarregiao=municipio&periodo={y}")
        try:
            gj = json.loads(_get(url, timeout=600))
            break
        except Exception as e:  # noqa: BLE001
            last_err = e
    else:
        raise RuntimeError(f"nenhuma malha publicada encontrada: {last_err}")
    names = {str(m["id"]): m["nome"] for m in json.loads(_get("https://servicodados.ibge.gov.br/api/v1/localidades/municipios"))}
    for f in gj["features"]:
        cod = str(f["properties"]["codarea"])
        f["properties"] = {"id": cod, "name": names.get(cod, "")}
    dest.write_text(json.dumps(gj), encoding="utf-8")


def ibge_rm_composicao(dest: Path) -> None:
    """Composição das RMs/RIDEs/AUs: o IBGE publica um XLS por ano em geoftp; tenta do ano corrente para trás. NÃO TESTADO."""
    base = ("https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/"
            "municipios_por_regioes_metropolitanas/Situacao_2020a2029/")
    y0 = datetime.now().year
    for y in range(y0, 2020, -1):
        for v in ("_v2", ""):
            try:
                dest.write_bytes(_get(f"{base}Composicao_RMs_RIDEs_AglomUrbanas_{y}{v}.xlsx"))
                return
            except Exception:  # noqa: BLE001
                continue
    raise RuntimeError("nenhuma composição de RMs encontrada no geoftp")


def noaa_etopo1(dest: Path) -> None:
    """ETOPO1 recortado para a América do Sul a 2' pelo ERDDAP da NOAA. Grava CSV lat,lon,altitude (world_br.py
    ainda lê o binário de 10' do espelho). NÃO TESTADO."""
    url = ("https://coastwatch.pfeg.noaa.gov/erddap/griddap/etopo180.csv?"
           "altitude%5B(-36):2:(8)%5D%5B(-78):2:(-30)%5D")
    dest.write_bytes(_get(url, timeout=900))


SOURCES: list[Source] = [
    Source("ibge_pib", "pib_municipios_2021.csv", f"{PIBREPO}/processed/pib_municipios_2021.csv",
           "PIB dos Municípios", "IBGE (espelho: PedroHM45/composicao-pib-brasil)", "Dados públicos do IBGE", "csv", 2021,
           "a1330996c4e3e8d696a112d993ade222b5520cf517dc7707e9540641e420ee6f",
           official_url=f"{SIDRA}/t/5938/n6/all/v/37,513,517,6575,525,543/p/last", official_fetch=sidra_pib_municipal,
           notes="O IBGE publica o PIB municipal com ~2 anos de defasagem (em dez/2026, a edição mais nova cobre 2023 ou 2024)."),
    Source("ibge_populacao", "populacao_municipios.csv", f"{PIBREPO}/processed/pib_municipios_2021.csv",
           "População: estimativas anuais e Censo 2022", "IBGE", "Dados públicos do IBGE", "csv", 2021, None,
           official_url=f"{SIDRA}/t/6579/n6/all/v/9324/p/last  +  {SIDRA}/t/4709/n6/all/v/93/p/2022",
           official_fetch=sidra_populacao,
           notes="Sem espelho próprio: hoje a população vem da coluna populacao do PIB 2021. Só baixado com --official."),
    Source("ibge_pib_perfis", "perfis_2021.csv", f"{PIBREPO}/processed/perfis_2021.csv",
           "Perfil econômico dos municípios", "PedroHM45/composicao-pib-brasil (derivado do IBGE)", "MIT", "csv", 2021,
           "752b534f6ba46805ded63cdd0288e8b7eb035044b38425a1f4024a1699d50f69",
           notes="Classificação derivada do PIB; pode ser recalculada a partir de qualquer edição do PIB."),
    Source("ibge_rm", "Composicao_RMs_RIDEs_AglomUrbanas_2021_v2.xls",
           f"{PIBREPO}/raw/recortes/Composicao_RMs_RIDEs_AglomUrbanas_2021_v2.xls",
           "Composição das RMs, RIDEs e Aglomerações Urbanas", "IBGE", "Dados públicos do IBGE", "xls", 2021,
           "c1f09b37845c6a217bd782a4680987801249a8aab7db697269ff749f9f33862e",
           official_url="https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/municipios_por_regioes_metropolitanas/Situacao_2020a2029/",
           official_fetch=ibge_rm_composicao),
    Source("ibge_rm_2025", "rm_2025_diff.txt",
           "https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/municipios_por_regioes_metropolitanas/Situacao_2020a2029/Composicao_RM_2025.xlsx",
           "Composição das RMs 2025 (diferença em relação a 2021)", "IBGE", "Dados públicos do IBGE", "txt", 2025, None,
           notes="Calculada no navegador do usuário em 21/12/2026; o econ_br aplica sobre a base de 2021."),
    Source("ibge_malha", "municipios.geojson", f"{GH}/tbrugz/geodata-br/master/geojson/geojs-100-mun.json",
           "Malha municipal (GeoJSON)", "IBGE, via tbrugz/geodata-br", "Dados públicos do IBGE", "geojson", 2010,
           "8dff9ec76216198929c5a8a30d1576df0cd66d572d914c2376528c3849ec8d72",
           official_url=f"{MALHAS}/paises/BR?intrarregiao=municipio&periodo=<ano corrente>",
           official_fetch=ibge_malha_municipios, notes="Espelho = malha 2010 (5.564). O world_br usa a malha IBGE 2025 (5.571) de raw_ambiente/malha_municipios_2025.geojson quando ela existe (coleta no Actions, tools/coleta.py alvo malha)."),
    Source("ibge_sedes", "mun.csv", f"{GH}/kelvins/Municipios-Brasileiros/main/csv/municipios.csv",
           "Coordenadas das sedes municipais", "kelvins/Municipios-Brasileiros (dados IBGE)", "MIT", "csv", 2021,
           "22bd03d004361329f69ddfa3f6c99cd53012aa53972a172e10b141288ad0b1fe", static=True,
           official_url="https://servicodados.ibge.gov.br/api/v1/localidades/municipios",
           notes="Sedes não mudam; a API oficial não traz coordenadas, então o espelho continua necessário."),
    Source("ipea_idhm", "ipea_idh.csv", f"{GH}/GiroZS/analise-municipios/main/ipea_idh.csv",
           "IDHM", "PNUD, Ipea e FJP (via GiroZS/analise-municipios)", "Dados públicos", "csv", 2010,
           "8de1a2e537a43253b63b7abd2c9e68294c8aacf11cd139e40d2b43d31c9a7877",
           official_url="http://www.atlasbrasil.org.br/acervo/biblioteca",
           notes="O IDHM com o Censo 2022 deve substituir o de 2010 quando o Atlas publicar."),
    *[Source(f"ibge_bioma_{k}", f"bioma_{k}.json", f"{GH}/dasprado12/biomas_brasil/main/{k}.json",
             f"Bioma {k}", "IBGE, via dasprado12/biomas_brasil", "Dados públicos do IBGE", "geojson", 2019, h, static=True,
             official_url="https://geoftp.ibge.gov.br/informacoes_ambientais/estudos_ambientais/biomas/vetores/")
      for k, h in (("AMZ", "520a2e2e6f89c6f4692ca92649778c78544cdd797af86bd46ded03b824f1d6d1"),
                   ("CER", "aa3f03637ddead4a88f030ab06dd84d66614a65824521b3f849c5223ccf2ff4b"),
                   ("CAAT", "59e2ed0c4fa384d7b1e4ffcea02b7672c27b080b86e60b40fda2368027bc5ced"),
                   ("MAT", "cc65e302b8d9ee7c7f3e1112cc91040f5d1881137137331b80d3afc524a02d10"),
                   ("PMP", "1953a25a2039f601d59bd8b7df63ac693873ef0dfbd6d6187a9527c744b04e36"),
                   ("PTN", "be6c5860e5cd4bf42893623764d022b0876b10fe6151e1cb3f19d98393d0e32a"))],
    Source("etopo", "etopo10_bed_g_i2.bin", f"{GH}/g2e/etopo10/master/etopo10_bed_g_i2.bin",
           "ETOPO1 reamostrado a 10'", "NOAA NCEI, via g2e/etopo10", "Domínio público / MIT", "binary", 2009,
           "ab29d78af3c8dc24ab884a6aaea07d9d37949838c896c623decc99cfe2c1732f", static=True,
           official_url="https://coastwatch.pfeg.noaa.gov/erddap/griddap/etopo180", official_fetch=noaa_etopo1,
           notes="Relevo não envelhece; o oficial a 2' daria mais detalhe (grava em outro formato)."),
    Source("modis_igbp", "MCD12C1_2019.tif",
           f"{JPL}/MCD12C1-2019-v006/main/MCD12C1_2019_v006/MCD12C1.A2019001.006.2020220162300.tif",
           "MODIS MCD12C1 IGBP 0,05°", "NASA LP DAAC, via JPL-Evapotranspiration-Algorithms", "Uso livre (NASA)", "raster", 2019,
           "a253c7643966d99580dacc890fedbe78417ca0dcb4c45845b41b838369c975ad",
           official_url="https://doi.org/10.5067/MODIS/MCD12C1.061",
           notes="A coleção 6.1 vai até anos recentes, mas exige login Earthdata; MapBiomas é a alternativa brasileira."),
    Source("koppen", "KG_simplified_uint8.tif", f"{JPL}/koppengeiger/main/koppengeiger/KG_simplified_uint8.tif",
           "Köppen-Geiger 1 km (grupos)", "Beck et al. 2018, via JPL-Evapotranspiration-Algorithms", "CC BY 4.0", "raster", 2016,
           "5b76454fd5e12d01fe0882172a0aacd70acb7725e2aa38a07181bb8a1f06ef7d", static=True,
           official_url="https://www.gloh2o.org/koppen/", notes="Normal climatológica 1980–2016."),
    Source("ne_countries", "ne_50m_admin_0_countries.geojson", f"{NE}/ne_50m_admin_0_countries.geojson",
           "Natural Earth países 1:50m", "Natural Earth", "Domínio público", "geojson", 2023,
           "3e458fc036ad0a66411f2c1e6cac49c5d7bfb81cb1123bc513b22511a2b7fdeb", static=True),
    Source("ne_lakes", "ne_10m_lakes.geojson", f"{NE}/ne_10m_lakes.geojson", "Natural Earth lagos 1:10m",
           "Natural Earth", "Domínio público", "geojson", 2023, "2d036f53dedec578001c5c30c2959ee7d4eebc1306900fa4367c49929ec8f2d9", static=True),
    Source("ne_rivers", "ne_10m_rivers_lake_centerlines.geojson", f"{NE}/ne_10m_rivers_lake_centerlines.geojson",
           "Natural Earth rios 1:10m", "Natural Earth", "Domínio público", "geojson", 2023,
           "bb854a900ecbd3b408df46d5e16e3e0f974ba55993f9d8b5c26e855273c0905a", static=True),
    Source("ne_roads", "ne_10m_roads.json", f"{NE}/ne_10m_roads.geojson", "Natural Earth rodovias 1:10m",
           "Natural Earth", "Domínio público", "geojson", 2023, "66a0c7b438e92fd124822cc5921cfa11042f48c294ade5e0f03f2c6640fd0248"),
    Source("ne_rail", "ne_10m_railroads.json", f"{NE}/ne_10m_railroads.geojson", "Natural Earth ferrovias 1:10m",
           "Natural Earth", "Domínio público", "geojson", 2023, "a0962d7866060ae3e24df255f6d662389ac9ba7e0df40cf329c2281190b861e6"),
    Source("ne_ports", "ne_10m_ports.json", f"{NE}/ne_10m_ports.geojson", "Natural Earth portos 1:10m",
           "Natural Earth", "Domínio público", "geojson", 2023, "c5a5028f5187a5e1b9fe7f0fab99804a8be7482099a2365d404fb7e9dd6b5457"),
    Source("ne_airports", "ne_10m_airports.json", f"{NE}/ne_10m_airports.geojson", "Natural Earth aeroportos 1:10m",
           "Natural Earth", "Domínio público", "geojson", 2023, "28892a892f670f1cf654c62253c6169fdc2504b92c956addb4ac8224f50cebe0"),
    Source("aneel_siga", "aneel_siga.txt",
           "https://dadosabertos.aneel.gov.br/dataset/6d90b77c-c5f5-4d81-bdec-7bc619494bb9/resource/2f65a1b0-19b8-4360-8238-b34ab4693d55/download/siga-empreendimentos-geracao-diario.csv",
           "SIGA: Sistema de Informações de Geração da ANEEL", "ANEEL", "ODbL", "txt", 2026, None,
           official_url="https://dadosabertos.aneel.gov.br/dataset/siga-sistema-de-informacoes-de-geracao-da-aneel",
           official_fetch=lambda dest: reduce_siga(_get(SIGA_CSV, timeout=300), dest),
           notes="O CSV diário (~8 MB) é reduzido por reduce_siga(): usinas em operação, as grandes como pontos e eólicas, "
                 "solares e de biomassa somadas em células de ~0,45°. A versão de 21/12/2026 foi baixada pelo navegador do usuário."),
]
BY_ID = {s.id: s for s in SOURCES}

SIGA_CSV = "https://dadosabertos.aneel.gov.br/dataset/6d90b77c-c5f5-4d81-bdec-7bc619494bb9/resource/2f65a1b0-19b8-4360-8238-b34ab4693d55/download/siga-empreendimentos-geracao-diario.csv"
SIGA_FIX = {"Maranhão IV": (-4.822, -44.355), "Maranhão V": (-4.822, -44.355)}  # coordenadas antigas das máquinas no SIGA


def reduce_siga(data: bytes, dest: Path) -> None:
    """CSV do SIGA → raw/aneel_siga.txt (o mesmo formato que o econ_br lê). Mesma regra usada no navegador."""
    import datetime as _dt
    txt = data.decode("utf-8") if b"\xc3" in data[:200000] else data.decode("latin-1")
    rows = list(csv.reader(io.StringIO(txt), delimiter=";"))[1:]
    num = lambda v: float((v or "0").replace(".", "").replace(",", ".") or 0)
    MIN = {"hydro": 300, "nuclear": 0, "gas_plant": 300, "coal_plant": 200, "oil_plant": 200}
    CMIN = {"w": 150, "s": 30, "b": 200}
    sites, grid = [], {}
    for r in rows:
        if len(r) < 23 or r[6] != "Operação":
            continue
        tipo, orig, fonte = r[5], r[7], r[10] or r[8]
        mw = num(r[13] or r[12]) / 1000
        lat, lon = num(r[16]), num(r[17])
        if not lat or not lon:
            continue
        t = {"UHE": "hydro", "UTN": "nuclear"}.get(tipo)
        cell = {"EOL": "w", "UFV": "s"}.get(tipo)
        if tipo == "UTE":
            if "Biomassa" in orig:
                cell = "b"
            elif "Gás Natural" in fonte:
                t = "gas_plant"
            elif "Carvão" in fonte:
                t = "coal_plant"
            elif "Óleo" in fonte or "Diesel" in fonte:
                t = "oil_plant"
        if t and mw >= MIN[t]:
            name = r[1][:45]
            la, lo = SIGA_FIX.get(name, (lat, lon))
            sites.append(f"S|{t}|{name}|{round(mw)}|{la:.3f}|{lo:.3f}|{r[11][:4]}|{r[22][:30]}")
        elif cell:
            k = (cell, round(lat / 0.45), round(lon / 0.45))
            g = grid.setdefault(k, [0.0, 0, "", 0.0, 0.0, 0.0])
            g[0] += mw; g[1] += 1; g[4] += lat * mw; g[5] += lon * mw
            if mw > g[3]:
                g[2], g[3] = r[1][:30], mw
    cells = [f"C|{k[0]}|{round(g[0])}|{g[4] / g[0]:.2f}|{g[5] / g[0]:.2f}|{g[1]}|{g[2]}"
             for k, g in grid.items() if g[0] >= CMIN[k[0]]]
    head = f"# ANEEL SIGA, gerado por reduce_siga() em {_dt.date.today()}; só usinas em operação.\n"
    dest.write_text(head + "\n".join(sites + cells) + "\n", encoding="utf-8")
# Fontes que só existem pela via oficial (sem espelho próprio): fetch() as pula sem --official.
OFFICIAL_ONLY = {"ibge_populacao"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}


def _record(manifest: dict, s: Source, url: str, path: Path) -> None:
    manifest[s.file] = {"source": s.id, "url": url, "sha256": sha256(path), "bytes": path.stat().st_size,
                        "vintage": s.vintage,
                        "retrieved": manifest.get(s.file, {}).get("retrieved")
                        or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def fetch(ids: list[str] | None = None, force: bool = False, official: bool = False, log=print) -> dict:
    """Baixa as fontes (todas, ou `ids`) para raw/, com cache: um arquivo presente com o sha256 esperado não é
    baixado de novo. Com `official=True` tenta antes o buscador oficial na edição mais recente (e cai no espelho
    se falhar). Retorna o manifesto atualizado."""
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    for s in SOURCES:
        if ids and s.id not in ids:
            continue
        if s.id in OFFICIAL_ONLY and not official:
            continue
        path = RAW / s.file
        if path.exists() and not force and not official and (s.sha256 is None or sha256(path) == s.sha256):
            if s.file not in manifest:
                _record(manifest, s, s.url, path)
            log(f"  cache   {s.file}")
            continue
        used = None
        if official and s.official_fetch:
            try:
                tmp = path.with_suffix(path.suffix + ".official")
                s.official_fetch(tmp)
                tmp.replace(path)
                used = s.official_url
                log(f"  oficial {s.file}")
            except Exception as e:  # noqa: BLE001 - qualquer falha cai no espelho
                log(f"  oficial falhou para {s.id} ({type(e).__name__}: {e}); usando o espelho")
        if used is None:
            if s.id in OFFICIAL_ONLY:
                continue
            if path.exists() and not force and (s.sha256 is None or sha256(path) == s.sha256):
                log(f"  cache   {s.file}")
                if s.file not in manifest:
                    _record(manifest, s, s.url, path)
                continue
            t0 = time.time()
            data = _get(s.url, timeout=600)
            got = hashlib.sha256(data).hexdigest()
            if s.sha256 and got != s.sha256:
                raise RuntimeError(f"{s.file}: sha256 {got} ≠ esperado {s.sha256} (a fonte mudou?)")
            tmp = path.with_suffix(path.suffix + ".part")
            tmp.write_bytes(data)
            tmp.replace(path)
            used = s.url
            log(f"  baixado {s.file} ({len(data) / 1e6:.1f} MB, {time.time() - t0:.1f}s)")
        manifest.pop(s.file, None)
        _record(manifest, s, used, path)
    MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    return manifest


def verify(today: datetime | None = None) -> list[tuple[str, str]]:
    """(nível, mensagem) por fonte: presente, com o hash esperado e não velha demais (WARN se o `vintage` tiver
    mais de MAX_AGE_YEARS anos, salvo dados estruturais marcados `static`)."""
    year = (today or datetime.now()).year
    out = []
    for s in SOURCES:
        if s.id in OFFICIAL_ONLY:
            p = RAW / s.file
            out.append(("PASS" if p.exists() else "NOTE", f"{s.id}: {'presente' if p.exists() else 'só pela via oficial (--official)'}"))
            continue
        p = RAW / s.file
        if not p.exists():
            out.append(("FAIL", f"{s.file} ausente (rode `python -m pipeline_br fetch`)"))
            continue
        if s.sha256 and sha256(p) != s.sha256:
            out.append(("WARN", f"{s.file} difere do sha256 registrado"))
        else:
            out.append(("PASS", f"{s.file} íntegro ({p.stat().st_size / 1e6:.1f} MB)"))
        age = year - s.vintage
        if not s.static and age > MAX_AGE_YEARS:
            fix = f"; edição mais nova: {s.official_url}" if s.official_url else ""
            out.append(("WARN", f"{s.id}: dados de {s.vintage}, {age} anos atrás{fix}"))
    return out
