"""Prepara os dados novos (raw_new/) em CSVs simples que econ_br.py e extras_br.py leem.

Saídas em raw_new/:
  pib_municipios_2023.csv   PIB dos Municípios 2023 (IBGE) no formato do arquivo de 2021, população = estimativa 2026
  perfis_vab2021.csv        perfil econômico (VAB 2021): o setor com maior especialização (participação ÷ a do Brasil)
  indicadores_municipios.csv  Censo 2022, CEMPRE 2024 e estimativa 2026 (API de agregados do IBGE, via numeros-publicos)
  rais_2024_setores.csv     vínculos formais ativos em 31/12/2024 (RAIS) por município e seção CNAE (via rafapolo/rais)
"""

from __future__ import annotations

import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RN = ROOT / "raw_new"

# --- IBGE snapshot (Censo 2022, CEMPRE 2024, estimativa 2026, PIB 2023 total) ----------------------------------
snap = json.load(open(RN / "ibge_snapshot_numerospublicos.json", encoding="utf-8"))
cols = snap["colunas"]
ind = {}
for row in snap["municipios"]:
    d = dict(zip(cols, row))
    ind[str(d["codigo"])] = d
print(len(ind), "municípios no snapshot do IBGE;", {i["codigo"]: i["periodo"] for i in snap["indicadores"]}["populacao-estimada"], "= ano da estimativa")

# --- PIB dos Municípios 2023 por setor ----------------------------------------------------------------------------
pib, vab21 = {}, {}
for r in csv.DictReader(open(RN / "pib_municipios_2010_2023.csv", encoding="utf-8-sig")):
    if r["Ano"] == "2023":
        pib[r["Codigo_Municipio"]] = r
    elif r["Ano"] == "2021":  # o espelho só traz a divisão por setor até 2021
        vab21[r["Codigo_Municipio"]] = r
print(len(pib), "municípios com PIB 2023")
uf_of = {r["Codigo_Municipio"]: r["Sigla_UF"] for r in csv.DictReader(open(RN / "dim_municipio_ibge.csv", encoding="utf-8-sig"))}

with open(RN / "pib_municipios_2023.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["cod", "nome", "ano", "impostos", "pib", "vab_adm_publica", "vab_agro", "vab_industria", "vab_servicos",
                "vab_total", "populacao", "pop_ano", "pib_per_capita_ibge"])
    for cod, r in sorted(pib.items()):
        s = ind.get(cod, {})
        pop = s.get("populacao-estimada") or s.get("populacao-censo-2022")
        w.writerow([cod, "", 2023, r["Impostos"], r["PIB"], r["VA_APU"], r["VA_Agropecuaria"], r["VA_Industria"],
                    r["VA_Servicos_exceto_APU"], r["VA_Total"], pop, 2026 if s.get("populacao-estimada") else 2022,
                    r["PIB_per_capita"]])
    # conferência com o total do PIB municipal da API (mesmo número, outra cópia)
diff = [abs(float(pib[c]["PIB"]) - ind[c]["pib-municipal"]) / ind[c]["pib-municipal"] for c in pib if ind.get(c, {}).get("pib-municipal")]
print(f"PIB 2023: diferença máxima entre as duas cópias = {max(diff):.2e}")

# --- perfil: setor mais especializado (quociente locacional do valor adicionado de 2021, o último com setores) ---
keys = {"agro": "VA_Agropecuaria", "ind": "VA_Industria", "serv": "VA_Servicos_exceto_APU", "adm": "VA_APU"}
nat = {k: sum(float(r[v]) for r in vab21.values()) for k, v in keys.items()}
natt = sum(nat.values())
NAME = {"agro": "Agropecuário", "ind": "Industrial", "serv": "Serviços", "adm": "Setor público"}
with open(RN / "perfis_vab2021.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["cod", "perfil"])
    for cod, r in sorted(vab21.items()):
        vt = sum(float(r[v]) for v in keys.values())
        lq = {k: (float(r[v]) / vt) / (nat[k] / natt) for k, v in keys.items()} if vt > 0 else {}
        w.writerow([cod, NAME[max(lq, key=lq.get)] if lq else ""])

# --- RAIS 2024 por município e seção CNAE -------------------------------------------------------------------------
def read_cube(path):
    b = gzip.decompress(open(path, "rb").read())
    n = int(np.frombuffer(b[:4], np.uint32)[0])
    cab = json.loads(b[4:4 + n])
    body = b[4 + n:]
    T = {"u8": np.uint8, "u16": np.uint16, "u32": np.uint32}
    N = cab["n"]
    out = {}
    for c in cab["cols"]:
        t = T[c["t"]]
        raw = body[c["o"]:c["o"] + N * np.dtype(t).itemsize]
        out[c["k"]] = (np.frombuffer(raw, np.uint8).reshape(4, N).T.copy().view(np.uint32).ravel()
                       if c.get("p") else np.frombuffer(raw, t))
    return out


cube = read_cube(RN / "rais_mun_2024.bin.gz")
mlist = json.loads(gzip.decompress(open(RN / "rais_municipios.json.gz", "rb").read()))["mun"]
meta = json.load(open(RN / "rais_meta.json", encoding="utf-8"))
SEC = {  # seção CNAE (índice no cubo) → chave de indústria do usaciv
    0: "agriculture", 1: "mining", 2: "manufacturing", 3: "utilities", 4: "utilities", 5: "construction",
    6: "retail", 7: "transportation", 8: "accommodation", 9: "information", 10: "finance", 11: "real_estate",
    12: "professional", 13: "admin", 14: "public_admin", 15: "education", 16: "health", 17: "arts", 18: "other",
    19: "other", 20: "other",
}
jobs = defaultdict(lambda: defaultdict(int))
for mi, sec, n in zip(cube["mi"], cube["secao"], cube["ativos"]):
    jobs[str(mlist[int(mi)])][SEC.get(int(sec), "other")] += int(n)
total = sum(sum(v.values()) for v in jobs.values())
print(f"RAIS 2024: {total:,} vínculos ativos em {len(jobs)} municípios")
IND = sorted(set(SEC.values()))
with open(RN / "rais_2024_setores.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["cod"] + IND)
    for cod in sorted(jobs):
        w.writerow([cod] + [jobs[cod].get(k, 0) for k in IND])

# --- indicadores do Censo 2022 e CEMPRE 2024 ------------------------------------------------------------------
KEEP = ["populacao-censo-2022", "populacao-estimada", "ocupados-14-mais", "desocupados-14-mais", "forca-de-trabalho-14-mais",
        "rendimento-medio-trabalho", "ocupados-com-rendimento", "superior-completo", "pessoas-18-mais", "internet-domicilio",
        "moradores-10-mais", "esgoto-rede", "agua-rede-geral", "domicilios-total", "alfabetizados-15-mais", "pessoas-15-mais",
        "pessoal-ocupado-empresas", "assalariados-empresas", "salario-medio-empresas", "empresas-atuantes"]
with open(RN / "indicadores_municipios.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["cod"] + [k.replace("-", "_") for k in KEEP])
    for cod in sorted(ind):
        w.writerow([cod] + [ind[cod].get(k) for k in KEEP])
print("ok")
