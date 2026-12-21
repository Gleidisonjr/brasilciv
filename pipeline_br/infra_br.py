"""Brasil: melhorias dos hexes (rodovias, ferrovias, portos, aeroportos e energia) → infrastructure.json e power.json.

Fontes oficiais, coletadas pelo GitHub Actions (tools/coleta_infra.py) em raw_infra/; cada camada cai para a Natural
Earth 1:10m (raw/ne_10m_*.json) quando o arquivo oficial não existe:

* Rodovias: SNV do DNIT (raw_infra/snv_<edição>.geojson ou rod_federais.geojson da Infra S.A.). Classe 0 = duplicada,
  1 = pavimentada (inclui obras de duplicação), 2 = implantada / leito natural / em obras de pavimentação. BRs
  planejadas sobre estaduais existentes entram com a superfície e a sigla da estadual; travessias ficam fora.
* Ferrovias: trechos da BC250 do IBGE (situação física e operacional): tier 0 operacional, 1 sem informação,
  2 sem operação (tracejado).
* Portos: ranking das 15 maiores instalações de 2025 (ANTAQ) + demais portos da Natural Earth sem tonelagem.
* Aeroportos: passageiros embarcados de 2025 (ANAC, Dados Estatísticos do Transporte Aéreo), posição pelo código ICAO
  na base OurAirports; porte pela fatia nacional (critério da FAA: ≥ 1% grande, ≥ 0,25% médio, ≥ 0,05% pequeno).
* Energia (camada opcional, power.json): linhas de transmissão e subestações existentes do WebMap da EPE.

Usa a mesma rasterização do usaciv (pipeline/build/infrastructure.py): cada linha é amostrada a cada 4 km e vira
ligações entre hexes vizinhos.
"""

from __future__ import annotations

import csv
import json
import pickle
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from pipeline.build.infrastructure import sample_cells, links_of  # noqa: E402
from world_br import Albers, MapProj, UF  # noqa: E402

RAW = ROOT / "raw"
RI = ROOT / "raw_infra"
WEB = ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
pj = W["proj"]
proj = MapProj(Albers(**pj["albers"]), pj["min_x"], pj["max_y"], pj["margin"])
owner = W["owner"]
cities = json.load(open(WEB / "cities.json"))
city_of = {}
for c in cities:
    for g in c["counties"]:
        city_of.setdefault(g, c["id"])
COLETA = json.load(open(RI / "coleta.json")) if (RI / "coleta.json").exists() else {}


def P(lon, lat):
    x, y = proj(lon, lat)
    return float(x), float(y)


def lines_of(geom):
    if not geom:
        return []
    t = geom["type"]
    if t == "LineString":
        return [geom["coordinates"]]
    if t == "MultiLineString":
        return geom["coordinates"]
    return []


def in_box(line):
    return any(-76 < lon < -33 and -35 < lat < 7 for lon, lat in (c[:2] for c in line))


def features(path):
    return json.load(open(path))["features"] if path.exists() else None


class Raster:
    """Liga hexes vizinhos ao longo das linhas; cada ligação fica com a melhor classe (menor número) e o nome mais
    frequente entre as linhas dessa classe."""

    def __init__(self):
        self.cls = defaultdict(lambda: 99)
        self.names = defaultdict(Counter)
        self.extra = defaultdict(Counter)

    def add(self, coords, cls, name=None, extra=None, weight=1):
        if not in_box(coords):
            return
        for run in sample_cells(grid, [P(*c[:2]) for c in coords]):
            for a, b in links_of(grid, run):
                if owner[a] < 0 or owner[b] < 0:
                    continue  # só dentro do Brasil
                k = (a, b)
                if cls < self.cls[k]:
                    self.cls[k] = cls
                    self.names[k].clear()
                    self.extra[k].clear()
                if cls == self.cls[k]:
                    if name:
                        self.names[k][name] += weight
                    if extra:
                        self.extra[k][extra] += weight

    def rows(self, with_extra=False):
        out = []
        for k, c in sorted(self.cls.items()):
            nm = self.names[k].most_common(1)[0][0] if self.names[k] else None
            row = [k[0], k[1], c, nm]
            if with_extra:
                row.append(self.extra[k].most_common(1)[0][0] if self.extra[k] else None)
            out.append(row)
        return out


def site(lon, lat):
    x, y = P(lon, lat)
    c = grid.cell_at(x, y)
    if c < 0 or owner[c] < 0:
        best, bd = -1, 1e18
        for n in range(grid.size):
            if owner[n] < 0:
                continue
            cx, cy = grid.center(*grid.col_row(n))
            d = (cx - x) ** 2 + (cy - y) ** 2
            if d < bd:
                best, bd = n, d
        if bd > (2.5 * 2 * grid.radius) ** 2:
            return None
        c = best
    mun = W["mun_ids"][W["county"][c]] if W["county"][c] >= 0 else None
    return {"x": round(x, 1), "y": round(y, 1), "cell": c, "county": mun, "cbsa": city_of.get(mun) if mun else None,
            "state": UF[W["states"][owner[c]]][0]}


def title_pt(s):
    """'SÃO JOSÉ DOS PINHAIS' → 'São José dos Pinhais'."""
    if not s:
        return s
    small = {"de", "da", "do", "das", "dos", "e"}
    ws = str(s).strip().lower().split()
    return " ".join(w if (k and w in small) else w[:1].upper() + w[1:] for k, w in enumerate(ws))


def name_pt(s):
    """Nome do OurAirports (em inglês) → português: 'Recife/Guararapes - Gilberto Freyre International Airport' →
    'Aeroporto Internacional de Recife/Guararapes - Gilberto Freyre'."""
    s = re.sub(r"\s+", " ", s).strip().replace("–", " - ")
    for en, pt in ((r"International Airport", "Aeroporto Internacional de"), (r"Regional Airport", "Aeroporto Regional de"),
                   (r"Airport", "Aeroporto de")):
        m = re.fullmatch(rf"(.+?) {en}", s)
        if m:
            return f"{pt} {m.group(1)}"
    return s


UF_OF_CODE = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO", "21": "MA", "22": "PI",
              "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL", "28": "SE", "29": "BA", "31": "MG", "32": "ES",
              "33": "RJ", "35": "SP", "41": "PR", "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}

vintage, rules, sources = {}, {}, []

# ------------------------------------------------------------------ rodovias
SUP_CLASS = {"DUP": 0, "PAV": 1, "EOD": 1, "EOP": 2, "EOI": 2, "IMP": 2, "LEN": 2}
SNV_FILES = sorted(RI.glob("snv_*.geojson"))  # cópia do arquivo oficial do SNV (ex.: snv_202604A.geojson)
fed = features(RI / "rod_federais.geojson") or (features(SNV_FILES[-1]) if SNV_FILES else None)
SNV_SRC = "rod_federais.geojson" if (RI / "rod_federais.geojson").exists() else (SNV_FILES[-1].name if SNV_FILES else None)
if fed:
    rr = Raster()
    versoes = Counter()
    km = Counter()
    n_coinc = 0
    for f in fed:
        p = f["properties"]
        sup = (p.get("sg_legenda") or p.get("ds_sup_fed") or p.get("ds_superfi") or "").strip().upper()
        br = p.get("vl_br")
        try:
            name = f"BR-{int(float(br)):03d}" if br not in (None, "") else None
        except ValueError:
            name = f"BR-{br}"
        cls = SUP_CLASS.get(sup)
        if cls is None and sup == "PLA":
            # BR planejada sobre uma rodovia estadual existente: vale a superfície e o nome da estadual
            cls = SUP_CLASS.get((p.get("sup_est_co") or "").strip().upper())
            if cls is not None:
                n_coinc += 1
                name = (p.get("est_coinc") or "").split(";")[0].strip() or name
        if cls is None:
            continue
        versoes[str(p.get("versao_snv") or "")] += 1
        try:
            km[cls] += float(p.get("vl_extensa") or 0)
        except ValueError:
            pass
        for line in lines_of(f["geometry"]):
            rr.add(line, cls, name)
    snv = max(versoes, key=versoes.get) if versoes else ""
    est = features(RI / "rod_estaduais.geojson")
    n_est = 0
    if est:
        for f in est:
            p = f["properties"]
            sup = (p.get("superficie") or "").strip().upper()
            cls = {"DUP": 0, "PAV": 1, "EOD": 1}.get(sup)  # estaduais: só as pavimentadas
            if cls is None:
                continue
            n_est += 1
            via = (p.get("via") or "").strip() or None
            for line in lines_of(f["geometry"]):
                rr.add(line, cls, via, weight=0.5)  # onde coincidem, o nome federal prevalece
    roads = rr.rows()
    vintage["roads"] = f"SNV/DNIT {snv}".strip() + (" + rodovias estaduais (Infra S.A.)" if n_est else "")
    rules["roads"] = ("Rodovias do Sistema Nacional de Viação (DNIT), pela superfície: duplicada = classe 0; pavimentada ou em "
                      "obras de duplicação = 1; implantada, leito natural ou em obras de pavimentação = 2 (travessias ficam "
                      "fora). BRs planejadas que coincidem com uma rodovia estadual existente entram com a superfície e a "
                      "sigla da estadual; as demais planejadas ficam fora." + (" Rodovias estaduais pavimentadas e duplicadas da base da Infra S.A. entram "
                                                   "nas classes 1 e 0; onde coincidem com uma BR, vale o nome federal." if n_est else ""))
    road_classes = [{"id": "interstate", "name": "Rodovia duplicada"}, {"id": "major", "name": "Rodovia pavimentada"},
                    {"id": "minor", "name": "Rodovia não pavimentada"}]
    sources.append("dnit_snv")
    print(f"SNV {snv}: {len(fed)} trechos; km por classe {dict((k, round(v)) for k, v in km.items())}; {n_coinc} estaduais coincidentes; {n_est} trechos estaduais")
else:
    rr = Raster()
    for f in json.load(open(RAW / "ne_10m_roads.json"))["features"]:
        p = f["properties"]
        sr = p.get("scalerank") if p.get("scalerank") is not None else 99
        major = p.get("type") == "Major Highway" or sr <= 4
        if not (major or sr <= 6) or p.get("type") == "Ferry Route":
            continue
        for line in lines_of(f["geometry"]):
            rr.add(line, 0 if major else 1, p.get("name"))
    roads = rr.rows()
    vintage["roads"] = "Natural Earth 1:10m"
    rules["roads"] = "Rodovias da Natural Earth 1:10m: 'Major Highway' ou escala ≤ 4 são principais; as outras até a escala 6 são secundárias. É arte de mapa, não estatística."
    road_classes = [{"id": "interstate", "name": "Rodovia principal"}, {"id": "major", "name": "Rodovia secundária"}]
    sources.append("natural_earth_infra")

# ------------------------------------------------------------------ ferrovias
OPER = [  # concessionárias / operadoras, pelo nome ou sigla que aparece no BC250
    (r"rumo malha norte|\bRMN\b", "Rumo Malha Norte"), (r"rumo malha paulista|\bRMP\b|ferroban|bandeirantes", "Rumo Malha Paulista"),
    (r"rumo malha sul|\bRMS\b|\bALL\b|am[eé]rica latina", "Rumo Malha Sul"), (r"rumo malha oeste|\bRMO\b|novoeste", "Rumo Malha Oeste"),
    (r"rumo malha central|\bRMC\b", "Rumo Malha Central"), (r"\bMRS\b", "MRS Logística"),
    (r"centro[- ]?a[tl]+[aâ]ntica|\bFCA\b", "Ferrovia Centro-Atlântica (VLI)"), (r"transnordestina|\bFTL\b|\bTLSA\b", "Transnordestina"),
    (r"carajás|carajas|\bEFC\b", "Estrada de Ferro Carajás (Vale)"), (r"vit[oó]ria[- ]a?\s*minas|\bEFVM\b", "Estrada de Ferro Vitória a Minas (Vale)"),
    (r"norte[- ]sul|\bFNS\b|\bFNSTN\b", "Ferrovia Norte-Sul"), (r"oeste[- ]leste|\bFIOL\b", "Ferrovia de Integração Oeste-Leste"),
    (r"tereza cristina|\bFTC\b", "Ferrovia Tereza Cristina"), (r"ferroeste|\bFEPASA\b", "Ferroeste"),
    (r"\bVale\b|CVRD", "Vale"), (r"metr[oô]|\bCBTU\b|trensurb|CPTM|supervia|metropolit", "Trens urbanos"),
]


def operador(*txt):
    t = " ".join(x for x in txt if x)
    for pat, nm in OPER:
        if re.search(pat, t, re.I):
            return nm
    return None


RAIL_STATUS = Counter()


def rail_bc250(p):
    """(tier, nome, operadora) de um trecho da BC250 do IBGE, ou None (metrô, aeromóvel)."""
    tipo = (p.get("tipotrechoferrov") or "").lower()
    if "metr" in tipo or "aerom" in tipo:
        return None
    sit = (p.get("situacaofisica") or "").lower()
    op = (p.get("operacional") or "").lower()
    RAIL_STATUS[(sit, op)] += 1
    if op == "não" or re.search(r"abandon|destru|constru[cç][aã]o", sit):
        tier = 2
    elif op == "sim":
        tier = 0
    else:
        tier = 1
    cod = (p.get("codtrechoferrov") or "").strip()
    nome = (p.get("nome") or "").strip()
    oper = operador(nome, p.get("concessionaria"))
    label = cod if re.fullmatch(r"EF-\d+", cod) else None
    return tier, label or oper or (nome or None), oper


ferro = features(RI / "ferrovias_ibge.geojson")
if ferro:
    rr = Raster()
    for f in ferro:
        got = rail_bc250(f["properties"])
        if got is None:
            continue
        tier, name, oper = got
        for line in lines_of(f["geometry"]):
            rr.add(line, tier, name, oper)
    rail = rr.rows(with_extra=True)
    print("ferrovias (situação física, operacional):", dict(RAIL_STATUS))
    ed = re.search(r"BC250_(\d{4})", json.dumps(COLETA.get("ibgerail", {})))
    vintage["rail"] = f"IBGE, Base Cartográfica Contínua 1:250.000 (BC250) {ed.group(1) if ed else ''}".strip()
    rules["rail"] = ("Trechos ferroviários da BC250 do IBGE (sem metrô e aeromóvel): tier 0 = operacional; 1 = operação não "
                     "informada; 2 = não operacional, abandonado, destruído ou em construção (tracejado). Nome: código da "
                     "ferrovia (EF-xxx) quando houver; operadora pelo nome ou concessionária do trecho.")
    rail_tiers = [{"id": "main", "name": "Ferrovia em operação"}, {"id": "secondary", "name": "Ferrovia (operação não informada)"},
                  {"id": "idle", "name": "Ferrovia sem operação (abandonada, destruída ou em obras)"}]
    sources.append("ibge_bc250_ferrovias")
else:
    rr = Raster()
    for f in json.load(open(RAW / "ne_10m_railroads.json"))["features"]:
        sr = f["properties"].get("scalerank") or 99
        if sr > 7:
            continue
        for line in lines_of(f["geometry"]):
            rr.add(line, 0 if sr <= 5 else 1)
    rail = [r[:3] for r in rr.rows()]
    vintage["rail"] = "Natural Earth 1:10m"
    rules["rail"] = "Ferrovias da Natural Earth 1:10m: escala ≤ 5 é linha principal, 6 e 7 secundária."
    rail_tiers = [{"id": "main", "name": "Linha principal"}, {"id": "secondary", "name": "Linha secundária"}]
    sources.append("natural_earth_infra")

# ------------------------------------------------------------------ aeroportos
anac = RI / "anac_aeroportos.csv"
oa = RI / "ourairports.csv"
airports = []
if anac.exists() and oa.exists():
    pos = {}
    for r in csv.DictReader(open(oa, encoding="utf-8")):
        if r["iso_country"] != "BR":
            continue
        for k in {r["ident"], r["gps_code"], r["icao_code"]} - {""}:
            pos.setdefault(k, r)
    agg = defaultdict(lambda: defaultdict(float))  # (icao) → {f"{ano}_{lado}": pax, ...}
    meta = {}
    for r in csv.DictReader(open(anac, encoding="utf-8")):
        if (r.get("PAIS") or "").upper() != "BRASIL" or not r.get("SIGLA"):
            continue
        ano = str(int(float(r["ANO"]))) if r.get("ANO") else ""
        agg[r["SIGLA"]][f"{ano}_{r['lado']}"] += float(r["pax"] or 0)
        if r["lado"] == "emb":
            agg[r["SIGLA"]][f"{ano}_carga"] += float(r["carga_kg"] or 0)
        meta[r["SIGLA"]] = (r.get("NOME"), r.get("UF"))
    meses = COLETA.get("anac", {}).get("meses", {})
    m26 = len(meses.get("2026", []))
    YEAR = 2025
    total = sum(v.get(f"{YEAR}_emb", 0) for v in agg.values())
    miss = []
    for icao, v in agg.items():
        emb = v.get(f"{YEAR}_emb", 0)
        if emb < 10000:
            continue
        o = pos.get(icao)
        if not o:
            miss.append(icao)
            continue
        s = site(float(o["longitude_deg"]), float(o["latitude_deg"]))
        if not s:
            continue
        share = emb / total
        hub = "L" if share >= 0.01 else "M" if share >= 0.0025 else "S" if share >= 0.0005 else "N"
        nm = name_pt(o["name"])
        airports.append({"id": o["iata_code"] or icao, "icao": icao, "name": nm,
                         "city": o["municipality"] or title_pt(meta[icao][0]), "hub": hub,
                         "enplanements": int(round(emb)), "enplanements_prev": int(round(v.get(f"{YEAR - 1}_emb", 0))) or None,
                         "deplanements": int(round(v.get(f"{YEAR}_desemb", 0))),
                         "cargo_kg": int(round(v.get(f"{YEAR}_carga", 0))), "cargo_lbs": None, "year": YEAR,
                         "enplanements_next": int(round(v.get(f"{YEAR + 1}_emb", 0))) if m26 else None,
                         "year_next": YEAR + 1 if m26 else None, "months_next": m26 or None, **s})
    airports.sort(key=lambda a: -a["enplanements"])
    vintage["airports"] = f"ANAC, Dados Estatísticos do Transporte Aéreo: passageiros embarcados em {YEAR}" + (f" (e jan–{['', 'jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'][m26]}/{YEAR + 1})" if m26 else "")
    rules["airports"] = (f"Aeroportos com pelo menos 10 mil passageiros embarcados em {YEAR} (voos domésticos e internacionais, "
                         "pagos e grátis; ANAC). Porte pela fatia do total nacional, como a FAA: ≥ 1% grande, ≥ 0,25% médio, "
                         "≥ 0,05% pequeno, abaixo disso regional. Posição pelo código ICAO na base OurAirports.")
    sources += ["anac_estatisticos", "ourairports"]
    print(f"{len(airports)} aeroportos ({sum(a['hub'] == 'L' for a in airports)} grandes); {total / 1e6:.1f} mi embarques em {YEAR}; sem posição: {miss}")
else:
    for f in json.load(open(RAW / "ne_10m_airports.json"))["features"]:
        lon, lat = f["geometry"]["coordinates"][:2]
        if not (-76 < lon < -33 and -35 < lat < 7):
            continue
        s = site(lon, lat)
        if not s:
            continue
        p = f["properties"]
        if p.get("type") == "military":
            continue
        nm = p.get("name_pt") or p.get("name")
        sr = p.get("scalerank") or 9
        airports.append({"id": p.get("iata_code") or p.get("abbrev") or str(p.get("ne_id")), "name": nm,
                         "city": None, "hub": "L" if sr <= 3 else "M" if sr <= 6 else "S",
                         "enplanements": None, "enplanements_prev": None, "cargo_lbs": None, "year": None, "sr": sr, **s})
    airports.sort(key=lambda a: (a["sr"], a["name"]))
    for a in airports:
        del a["sr"]
    vintage["airports"] = "Natural Earth 1:10m"
    rules["airports"] = "Aeroportos civis da Natural Earth 1:10m no Brasil; escala ≤ 3 conta como grande, ≤ 6 médio (sem dados de passageiros)."

# ------------------------------------------------------------------ energia (opcional)
power, substations, power_lines = [], [], []
lt = features(RI / "linhas_transmissao.geojson")
if lt:
    rr = Raster()
    idx = {}
    for f in lt:
        p = f["properties"]
        try:
            kv = int(float(str(p.get("Tensao") or 0).split("/")[0].replace(",", ".")))
        except ValueError:
            continue
        if kv < 230:
            continue
        tier = 0 if kv >= 500 else 1
        nm = (p.get("Nome") or "").strip()
        own = re.split(r"\s+-\s+", (p.get("Concession") or "").strip())[0] or None
        key = (nm, own, kv)
        if key not in idx:
            idx[key] = len(power_lines)
            ano = p.get("Ano_Opera")
            power_lines.append({"name": nm or None, "owner": own, "kv": kv,
                                "since": int(float(ano)) if ano not in (None, "", "0", "-") and str(ano).replace(".", "").isdigit() and float(ano) > 1900 else None})
        for line in lines_of(f["geometry"]):
            rr.add(line, tier, str(idx[key]), weight=kv)
    for a, b, c, nm in rr.rows():
        i = int(nm)
        power.append([a, b, c, power_lines[i]["kv"], i])
    # só as linhas referenciadas (reindexa)
    used = sorted({r[4] for r in power})
    remap = {o: n for n, o in enumerate(used)}
    power_lines = [power_lines[o] for o in used]
    for r in power:
        r[4] = remap[r[4]]
    for f in features(RI / "subestacoes.geojson") or []:
        p = f["properties"]
        g = f["geometry"]
        if not g or g["type"] != "Point":
            continue
        kvs = [float(x.replace(",", ".")) for x in re.findall(r"[\d.,]+", str(p.get("Tensao") or "")) if re.match(r"\d", x)]
        kvmax = int(max(kvs)) if kvs else 0
        if kvmax < 230:
            continue
        s = site(*g["coordinates"][:2])
        if not s:
            continue
        ano = str(p.get("Ano_Opera") or "")
        substations.append({"id": f"se{len(substations)}", "name": (p.get("Nome") or "").strip() or None, "kv": kvmax,
                            "kv_label": str(p.get("Tensao") or "").strip(),
                            "owner": re.split(r"\s+-\s+", (p.get("Concession") or "").strip())[0] or None if (p.get("Concession") or "").strip() not in ("", "-") else None,
                            "since": int(ano) if ano.isdigit() and int(ano) > 1900 else None,
                            "x": s["x"], "y": s["y"], "cell": s["cell"], "state": s["state"]})
    substations.sort(key=lambda x: -x["kv"])
    vintage["power"] = "EPE, WebMap do Sistema Elétrico Existente (linhas de transmissão e subestações da Rede Básica)"
    rules["power"] = ("Linhas de transmissão existentes de 230 kV ou mais (tier 0: ≥ 500 kV; 1: 230–499 kV) rasterizadas como "
                      "as rodovias; subestações existentes de 230 kV ou mais no ponto real. Camada opcional (desligada por padrão).")
    print(f"energia: {len(power)} ligações de LT ({len(power_lines)} linhas), {len(substations)} subestações")

# ------------------------------------------------------------------ portos
NE_PT = {"Belem": "Belém", "Ilheus": "Ilhéus", "Maceio": "Maceió", "Macapa": "Macapá", "Sao Francisco do Sul": "São Francisco do Sul",
         "Vitoria": "Vitória", "Sao Luis": "São Luís", "Paranagua": "Paranaguá", "Itajai": "Itajaí"}


def ne_ports():
    out = []
    for f in json.load(open(RAW / "ne_10m_ports.json"))["features"]:
        lon, lat = f["geometry"]["coordinates"][:2]
        if not (-76 < lon < -33 and -35 < lat < 7):
            continue
        s = site(lon, lat)
        if not s or s["state"] is None:
            continue
        p = f["properties"]
        nm = NE_PT.get(p.get("name"), p.get("name"))
        out.append({"id": str(p.get("ne_id")), "name": f"Porto de {nm}" if nm else None, "type": "coastal", "sr": p.get("scalerank") or 9,
                    "natl": p.get("natlscale") or 0, "tons": None, "domestic": None, "foreign": None, "imports": None,
                    "exports": None, "year": None, **s})
    out.sort(key=lambda p: (p["sr"], -p["natl"], p["name"]))
    for p in out:
        del p["sr"], p["natl"]
    return out


ports = []
mov = RI / "antaq_portos_2025.csv"
if mov.exists():
    # Ranking das 15 maiores instalações portuárias de 2025 (ANTAQ, "Desempenho Aquaviário 2025", p. 5, milhões de t),
    # transcrito para raw_infra/antaq_portos_2025.csv; posição: ponto do terminal na base da Infra S.A. quando houver,
    # senão a sede do município (raw/mun.csv). Os demais portos da Natural Earth entram depois, sem tonelagem.
    mun = {r["codigo_ibge"]: r for r in csv.DictReader(open(RAW / "mun.csv", encoding="utf-8"))}
    term = features(RI / "terminais_portuarios.geojson") or []

    def norm(t):
        import unicodedata
        t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
        return re.sub(r"[^a-z0-9]+", " ", t).strip()

    tpts = [(norm(f["properties"].get("nome")), f["geometry"]["coordinates"][:2]) for f in term
            if f.get("geometry") and f["geometry"]["type"] == "Point"]
    for r in csv.DictReader(open(mov, encoding="utf-8")):
        m = mun[r["municipio_ibge"]]
        lon, lat = float(m["longitude"]), float(m["latitude"])
        key = norm(r["nome"]).replace("t ", "terminal ", 1) if norm(r["nome"]).startswith("t ") else norm(r["nome"])
        hit = next((c for n, c in tpts if key and key in n), None)
        if hit:
            lon, lat = hit
        s = site(lon, lat)
        if not s:
            continue
        s["state"] = UF_OF_CODE[r["municipio_ibge"][:2]]  # a UF do município, não a do dono do hex
        s["county"] = r["municipio_ibge"]
        s["cbsa"] = city_of.get(r["municipio_ibge"])
        tons = float(r["milhoes_t"]) * 1e6
        var = float(r["var_2024_25"]) / 100
        ports.append({"id": f"antaq{int(r['rank']):02d}", "name": r["nome"] if r["tipo"] == "tup" else f"Porto de {r['nome']}",
                      "type": "coastal", "kind": r["tipo"], "city": m["nome"], "rank": int(r["rank"]),
                      "tons": int(round(tons)), "tons_prev": int(round(tons / (1 + var))), "domestic": None, "foreign": None,
                      "imports": None, "exports": None, "year": 2025, **s})
    taken = {p["cell"] for p in ports}
    k = len(ports)
    for p in ne_ports():
        if p["cell"] in taken:
            continue  # o mesmo porto (mesmo hex) já está no ranking da ANTAQ
        taken.add(p["cell"])
        k += 1
        p["rank"] = k
        ports.append(p)
    vintage["ports"] = "ANTAQ, Estatístico Aquaviário 2025 (ranking das 15 maiores instalações); demais portos: Natural Earth"
    rules["ports"] = ("As 15 instalações portuárias que mais movimentaram carga em 2025 (ANTAQ, apresentação 'Desempenho "
                      "Aquaviário 2025', em milhões de toneladas, com a variação sobre 2024), na ordem do ranking; os demais "
                      "portos da Natural Earth 1:10m aparecem depois, sem tonelagem (a base bruta da ANTAQ estava fora do ar).")
    sources += ["antaq_estatistico", "natural_earth_infra"]
else:
    ports = ne_ports()
    for k, p in enumerate(ports, 1):
        p["rank"] = k
    vintage["ports"] = "Natural Earth 1:10m"
    rules["ports"] = "Portos da Natural Earth 1:10m no Brasil, ordenados pela escala do mapa (sem dados de carga)."

# ------------------------------------------------------------------ saída
sources = list(dict.fromkeys(sources))
if "natural_earth_infra" not in sources and (vintage.get("rail") == "Natural Earth 1:10m" or vintage.get("ports") == "Natural Earth 1:10m"
                                             or vintage.get("airports") == "Natural Earth 1:10m"):
    sources.append("natural_earth_infra")
doc = {
    "version": 1,
    "vintage": vintage,
    "sources": sources,
    "rules": rules,
    "road_classes": road_classes,
    "rail_tiers": rail_tiers,
    "hubs": {"L": "Aeroporto grande", "M": "Aeroporto médio", "S": "Aeroporto pequeno", "N": "Aeroporto regional"},
    "roads": roads, "rail": rail, "ports": ports, "airports": airports,
}
if power or substations:
    pdoc = {"version": 1, "vintage": vintage.pop("power"), "sources": ["epe_webmap"], "rule": rules.pop("power"),
            "tiers": [{"id": "ehv", "name": "Extra-alta tensão (≥ 500 kV)"}, {"id": "hv", "name": "Alta tensão (230 a 499 kV)"}],
            "links": power, "lines": power_lines, "substations": substations}
    json.dump(pdoc, open(WEB / "power.json", "w"), ensure_ascii=False, separators=(",", ":"))
    print("power.json:", (WEB / "power.json").stat().st_size // 1024, "kB")
json.dump(doc, open(WEB / "infrastructure.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(len(roads), "ligações de rodovia;", len(rail), "de ferrovia;", len(ports), "portos;", len(airports), "aeroportos;",
      len(power), "de transmissão;", (WEB / "infrastructure.json").stat().st_size // 1024, "kB")

# ------------------------------------------------------------------ fontes (sources.json)
import hashlib  # noqa: E402


def fileinfo(name, url):
    p = RI / name
    if not p.exists():
        return None
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_infra.py"
CAT = {
    "dnit_snv": {"title": f"Sistema Nacional de Viação (SNV) — {vintage.get('roads', '')}",
                 "publisher": "DNIT (arquivo SNV em GeoJSON; o servidor do DNIT não responde fora do Brasil, então a cópia vem do espelho lucaasmeiraf/snv-geojson)" if SNV_SRC and SNV_SRC.startswith("snv_") else "DNIT, via Infra S.A. (ONTL)",
                 "homepage": "https://www.gov.br/dnit/pt-br/assuntos/atlas-e-mapas/pnv-e-snv", "license": "Dados públicos",
                 "vintage": vintage.get("roads"), "description": rules.get("roads"), "used_for": ["Rodovias no mapa"],
                 "files": [fileinfo("rod_federais.geojson", "https://geo.infrasa.gov.br/server/rest/services/Rodovias_Federais/MapServer/0"),
                           fileinfo(SNV_SRC or "-", "https://github.com/lucaasmeiraf/snv-geojson/blob/b36d16beaa85a001523f29c035407913507f52a3/GeoJSON%20-%20SNV_202604A.json"),
                           fileinfo("rod_estaduais.geojson", "https://geo.infrasa.gov.br/server/rest/services/Rodovias_Estaduais/MapServer/0")]},
    "ibge_bc250_ferrovias": {"title": f"Ferrovias da {vintage.get('rail', '')}", "publisher": "IBGE (WFS geoservicos.ibge.gov.br)",
                             "homepage": "https://www.ibge.gov.br/geociencias/cartas-e-mapas/bases-cartograficas-continuas/15759-brasil.html",
                             "license": "Dados públicos (IBGE)", "vintage": vintage.get("rail"), "description": rules.get("rail"),
                             "used_for": ["Ferrovias no mapa"],
                             "files": [fileinfo("ferrovias_ibge.geojson", "https://geoservicos.ibge.gov.br/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=CCAR:BC250_2025_fer_trecho_ferroviario_l&outputFormat=application/json")]},
    "antaq_estatistico": {"title": "Estatístico Aquaviário da ANTAQ 2025 (ranking das instalações portuárias)", "publisher": "ANTAQ (apresentação Desempenho Aquaviário 2025, p. 5)",
                          "homepage": "https://www.gov.br/antaq/pt-br/central-de-conteudos/publicacoes-da-antaq/estatisticos-aquaviarios",
                          "license": "Dados públicos", "vintage": vintage.get("ports"), "description": rules.get("ports"), "used_for": ["Portos no mapa"],
                          "files": [fileinfo("antaq_portos_2025.csv", "https://www.gov.br/antaq/pt-br/central-de-conteudos/publicacoes-da-antaq/arquivos-plone-4-0-publicacoes-da-antaq/Anuario2025.pdf/@@display-file/file"),
                                    fileinfo("terminais_portuarios.geojson", "https://geo.infrasa.gov.br/server/rest/services/Terminais_Portu%C3%A1rias/MapServer/0")]},
    "anac_estatisticos": {"title": "Dados Estatísticos do Transporte Aéreo", "publisher": "ANAC (dados abertos)",
                          "homepage": "https://www.gov.br/anac/pt-br/assuntos/dados-e-estatisticas/dados-estatisticos",
                          "license": "Dados públicos", "vintage": vintage.get("airports"), "description": rules.get("airports"),
                          "used_for": ["Aeroportos no mapa (tamanho e dica)"],
                          "files": [fileinfo("anac_aeroportos.csv", "https://sistemas.anac.gov.br/dadosabertos/Voos%20e%20opera%C3%A7%C3%B5es%20a%C3%A9reas/Dados%20Estat%C3%ADsticos%20do%20Transporte%20A%C3%A9reo/Dados_Estatisticos.csv")]},
    "ourairports": {"title": "OurAirports (posição dos aeroportos pelo código ICAO)", "publisher": "OurAirports (domínio público)",
                    "homepage": "https://ourairports.com/data/", "license": "Domínio público", "vintage": "dez/2026",
                    "description": "Latitude e longitude de cada aeroporto brasileiro, casadas pelo código ICAO da ANAC.",
                    "used_for": ["Posição dos aeroportos"],
                    "files": [fileinfo("ourairports.csv", "https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/airports.csv")]},
    "epe_webmap": {"title": "WebMap EPE — Sistema Elétrico Existente", "publisher": "Empresa de Pesquisa Energética (EPE)",
                   "homepage": "https://gisepeprd2.epe.gov.br/WebMapEPE/", "license": "Dados públicos",
                   "vintage": "dez/2026", "description": "Linhas de transmissão e subestações existentes (≥ 230 kV), na camada opcional Energia (power.json).",
                   "used_for": ["Camada Energia"],
                   "files": [fileinfo("linhas_transmissao.geojson", "https://gisepeprd2.epe.gov.br/arcgis/rest/services/SMA/Webmap_EPE_Sistema_Eletrico_Existente/MapServer/9"),
                             fileinfo("subestacoes.geojson", "https://gisepeprd2.epe.gov.br/arcgis/rest/services/SMA/Webmap_EPE_Sistema_Eletrico_Existente/MapServer/8")]},
    "natural_earth_infra": {"title": "Natural Earth 1:10m (rodovias, ferrovias, portos e aeroportos)", "publisher": "Natural Earth",
                            "homepage": "https://www.naturalearthdata.com/", "license": "Domínio público", "vintage": "v5.1",
                            "description": "Usada como reserva quando a fonte oficial de uma camada de infraestrutura não está em raw_infra/.",
                            "used_for": ["Infraestrutura (reserva)"], "files": []},
}
used = set(sources) | ({"epe_webmap"} if (power or substations) else set())
NEW = []
for sid in used:
    s = dict(CAT[sid])
    s["id"] = sid
    s["files"] = [f for f in s["files"] if f]
    if s["files"]:
        s["description"] = (s["description"] or "") + f" Coleta pelo GitHub Actions: {WF}."
    NEW.append(s)
src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in CAT] + sorted(NEW, key=lambda s: s["id"])
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("fontes:", sorted(used))
