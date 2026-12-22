"""Brasil: dados municipais mais recentes (2023–2026) como lentes e colunas de municípios. Roda depois de extras_br.py.

Fontes (espelhos públicos no GitHub, com commit fixo; arquivos em raw_more/):
- IDEB 2023, anos iniciais da rede municipal (INEP), via Clarareis03/app-ideb-2023.
- SINISA 2025, ano de referência 2024 (resíduos sólidos: cobertura da coleta e da coleta seletiva), via
  herbarth/a3-saneamento-inteligente.
- Frota de veículos da SENATRAN, outubro de 2026, via MatheusJulidori/frota-senatran (arquivo mensal completo).
- RAIS 2025, vínculos formais ativos em 31/12 por município, via rafapolo/trampos.
- Eleitorado do TSE (perfil do eleitorado atual, junho de 2026), via pablonora/transparencia-eleitoral-municipios.
- População por idade 2025 (IBGE) e nascidos vivos 2024 (SINASC/DATASUS), via Dev-Cenarios/painel-demografico-brasil.

Cada medida municipal vira uma lente: numerador e denominador são espalhados pelos hexes com as mesmas parcelas da
treliça de 4 km que o econ_br usa, e a lente é a razão das duas somas (uma média ponderada correta).
"""

from __future__ import annotations

import csv
import hashlib
import json
import pickle
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from world_br import UF  # noqa: E402
import comum  # noqa: E402

RAW, RM, WEB = ROOT / "raw", ROOT / "raw_more", ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]
GH = "https://raw.githubusercontent.com"

# --- parcelas município → hex (as mesmas do econ_br) ---------------------------------------------------------------
tot = defaultdict(int)
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        tot[m] += n
share = defaultdict(list)
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        share[mun_ids[m]].append((cell, n / tot[m]))
cdoc = json.load(open(WEB / "counties.json"))
ci = {k: j for j, k in enumerate(cdoc["columns"])}
for r in cdoc["rows"]:  # municípios pequenos demais para a treliça: hex da sede (coluna cell do counties.json)
    if not share.get(r[ci["geoid"]]) and r[ci["cell"]] is not None:
        share[r[ci["geoid"]]] = [(r[ci["cell"]], 1.0)]
pop_mun = {r[ci["geoid"]]: r[ci["population"]] for r in cdoc["rows"] if r[ci["population"]]}


def spread(values: dict) -> list:
    out = [0.0] * grid.size
    for cod, v in values.items():
        if v is None:
            continue
        for cell, f in share.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, scale=1.0, digits=3, min_den=0.0):
    a, b = spread(num), spread({k: den[k] for k in num if k in den})
    return [round(a[i] / b[i] * scale, digits) if owner[i] >= 0 and b[i] > min_den else None for i in range(grid.size)]


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]] if v else [0, 1]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().upper()
    return "".join(ch for ch in s if ch.isalnum())


def fileinfo(name, url):
    p = RM / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


cols = {}   # nova coluna do counties.json → {geoid: valor}
fields = []  # descrição das colunas novas
lenses = []
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}


def add_col(key, label, fmt, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source, "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None):
    d = domain or pct_rank(vals)
    L = {"id": id_, "group": "recent", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": scale,
         "higher_is": higher, "source": source, "ramp": US[ramp], "domain": [round(d[0], 4), round(d[1], 4)],
         "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)


# --- 1. IDEB 2023 (anos iniciais, rede municipal) ----------------------------------------------------------------
import pandas as pd  # noqa: E402

ideb = pd.read_parquet(RM / "ideb_2023_rede_municipal.parquet")
ideb = ideb[ideb["ideb_2023"].notna()]
ideb_v = {str(int(c)): float(v) for c, v in zip(ideb["co_municipio"], ideb["ideb_2023"])}
mat_v = {str(int(c)): float(m) for c, m in zip(ideb["co_municipio"], ideb["matriculas_5ano"]) if m == m and m > 0}
add_col("ideb_2023", "IDEB 2023 (anos iniciais)", "float", "nota 0–10", "inep_ideb",
        "IDEB 2023 dos anos iniciais (1º ao 5º ano) da rede municipal, publicado pelo INEP.", ideb_v, "good")
add_lens("ideb_2023", "IDEB 2023 (anos iniciais)", "📚", "l-bachelors", "nota de 0 a 10", "float", "bachelors", "good", "inep_ideb",
         "IDEB 2023 dos anos iniciais da rede municipal (INEP), média dos municípios do hex ponderada pelas matrículas do 5º ano.",
         ratio_lens({k: ideb_v[k] * mat_v[k] for k in ideb_v if k in mat_v}, mat_v, digits=2),
         note=f"Rede municipal, anos iniciais; {len(ideb_v)} municípios com nota divulgada (sem nota quando a rede não teve avaliação suficiente).")

# --- 2. SINISA 2025 (referência 2024): resíduos sólidos -----------------------------------------------------------
cov, sel, popb = {}, {}, {}
for r in csv.DictReader(open(RM / "sinisa_residuos_2024.csv", encoding="utf-8-sig")):
    if r["respondeu_sinisa"] != "Sim":
        continue
    try:
        p = float(r["populacao_base_sinisa"])
        c = float(r["populacao_coberta_coleta_sinisa"]) if r["populacao_coberta_coleta_sinisa"] else None
        s = float(r["populacao_coberta_seletiva_sinisa"]) if r["populacao_coberta_seletiva_sinisa"] else None
    except ValueError:
        continue
    if p <= 0:
        continue
    popb[r["cod_ibge"]] = p
    if c is not None:
        cov[r["cod_ibge"]] = min(c, p)
    if s is not None:
        sel[r["cod_ibge"]] = min(s, p)
add_col("coleta_lixo_2024", "Coleta de lixo (2024)", "pct", "da população", "sinisa_2025",
        "População atendida pela coleta de resíduos domiciliares ÷ população (SINISA 2025, ano de referência 2024).",
        {k: round(cov[k] / popb[k], 4) for k in cov}, "good")
add_col("coleta_seletiva_2024", "Coleta seletiva (2024)", "pct", "da população", "sinisa_2025",
        "População atendida pela coleta seletiva ÷ população (SINISA 2025, ano de referência 2024).",
        {k: round(sel[k] / popb[k], 4) for k in sel}, "good")
add_lens("coleta_lixo_2024", "Coleta de lixo (2024)", "🗑️", "l-developed", "da população atendida", "pct", "broadband", "good", "sinisa_2025",
         "Parcela da população atendida pela coleta de resíduos domiciliares (SINISA 2025, referência 2024), somando os municípios do hex.",
         ratio_lens({k: cov[k] for k in cov}, popb, digits=3), domain=[0.4, 1],
         note=f"{len(cov)} municípios responderam ao SINISA; os outros ficam sem dado.")
add_lens("coleta_seletiva_2024", "Coleta seletiva (2024)", "♻️", "l-forest", "da população atendida", "pct", "forest", "good", "sinisa_2025",
         "Parcela da população atendida pela coleta seletiva (SINISA 2025, referência 2024).",
         ratio_lens({k: sel[k] for k in sel}, popb, digits=3), domain=[0, 1],
         note="Coleta seletiva declarada pelos municípios ao SINISA; não mede quanto é de fato reciclado.")

# --- 3. Frota SENATRAN, outubro de 2026 --------------------------------------------------------------------------
UFN = {norm(n): s for s, n in UF.values()}
key_of = {}
for r in cdoc["rows"]:
    key_of[(r[ci["state"]], norm(r[ci["name"]]))] = r[ci["geoid"]]
fr = json.load(open(RM / "frota_municipios_out2026.json", encoding="utf-8"))
# nomes da SENATRAN que mudaram em relação à malha de 2010 usada no mapa
ALIAS = {("GO", "BOMJESUS"): "BOMJESUSDEGOIAS", ("RN", "ASSU"): "ACU", ("RN", "CAMPOGRANDE"): "AUGUSTOSEVERO",
         ("RN", "BOASAUDE"): "JANUARIOCICCO", ("PB", "SANTAREM"): "JOCACLAUDINO", ("PB", "SAODOMINGOSDEPOMBAL"): "SAODOMINGOS",
         ("TO", "SAOVALERIODANATIVIDADE"): "SAOVALERIO", ("PI", "NAZARIA"): "NAZARIA"}
import difflib  # noqa: E402

by_uf = defaultdict(list)
for (uf, nm) in key_of:
    by_uf[uf].append(nm)


def find(uf, nm):
    nm = ALIAS.get((uf, nm), nm)
    if (uf, nm) in key_of:
        return key_of[(uf, nm)]
    c = difflib.get_close_matches(nm, by_uf.get(uf, []), 1, 0.85)
    return key_of[(uf, c[0])] if c else None


frota, idade, miss = {}, {}, 0
for k, (n, a) in fr.items():
    ufn, mun = k.split("|")
    g = find(UFN.get(norm(ufn)), norm(mun))
    if not g:
        miss += 1
        continue
    frota[g] = n
    if a is not None:
        idade[g] = a
print(f"frota: {len(frota)} municípios casados, {miss} sem par (nomes antigos ou 'sem informação')")
add_col("veiculos_2026", "Veículos (out/2026)", "int", "veículos", "senatran_frota", "Frota registrada no município (SENATRAN, outubro de 2026).", frota)
add_col("idade_frota_2026", "Idade média da frota", "float", "anos", "senatran_frota",
        "Idade média dos veículos pelo ano de fabricação (SENATRAN, outubro de 2026).", idade)
add_lens("veiculos_hab_2026", "Veículos por habitante (2026)", "🚗", "t-road", "veículos por 100 hab.", "float", "commute", "neutral", "senatran_frota",
         "Frota registrada (SENATRAN, outubro de 2026) por 100 habitantes, somando os municípios do hex.",
         ratio_lens(frota, pop_mun, scale=100, digits=1),
         note="Veículo conta onde está registrado; frotas de locadoras inflam algumas cidades.")
add_lens("idade_frota_2026", "Idade da frota (2026)", "🔧", "t-road", "anos", "years", "age", "neutral", "senatran_frota",
         "Idade média dos veículos registrados, pelo ano de fabricação (SENATRAN, outubro de 2026).",
         ratio_lens({k: idade[k] * frota[k] for k in idade}, frota, digits=1))

# --- 4. RAIS 2025 -------------------------------------------------------------------------------------------------
_r25 = comum.rais_oficial_2025()
rais = {r[ci["geoid"]]: sum(_r25[r[ci["geoid"]][:6]].values()) for r in cdoc["rows"] if r[ci["geoid"]][:6] in _r25}
add_col("vinculos_rais_2025", "Empregos formais (RAIS 2025)", "int", "vínculos", "rais_2025",
        "Vínculos formais ativos em 31/12/2025 nos estabelecimentos do município, pela definição oficial do MTE (sem os vínculos abandonados). Brasil: 59.967.880 nos municípios, mais 3.065 sem município informado = 59.970.945.", rais)
add_lens("empregos_hab_2025", "Empregos formais (2025)", "💼", "i-management", "vínculos por 100 hab.", "float", "income", "good", "rais_2025",
         "Vínculos formais ativos em 31/12/2025 (RAIS 2025) por 100 habitantes, contados onde fica o estabelecimento.",
         ratio_lens(rais, pop_mun, scale=100, digits=1),
         note="Emprego formal é contado no endereço do estabelecimento, não onde o trabalhador mora.")

# --- 5. Eleitorado TSE (junho de 2026) ----------------------------------------------------------------------------
tse = json.load(open(RM / "tse_eleitorado_2026.json", encoding="utf-8"))
munis = tse.get("municipios") or [v for v in tse.values() if isinstance(v, list) and v and isinstance(v[0], dict) and "cd_ibge" in v[0]][0]
eleit = {m["cd_ibge"]: m["eleitores"] for m in munis if m.get("cd_ibge")}
add_col("eleitores_2026", "Eleitores (TSE, jun/2026)", "int", "eleitores", "tse_eleitorado",
        "Eleitorado registrado no município (TSE, perfil do eleitorado atual, junho de 2026).", eleit)

# --- 6. Idade e fecundidade (IBGE 2025, SINASC 2024) --------------------------------------------------------------
pop = pd.read_parquet(RM / "pop_idade_ibge_2010_2025.parquet", filters=[("ano", "in", [2024, 2025])])
pop["idade"] = pop["idade"].astype(int)
p25 = pop[pop["ano"] == 2025]
tot25 = p25.groupby("cod_mun")["populacao"].sum()
old = p25[p25["idade"] >= 65].groupby("cod_mun")["populacao"].sum()
idosos = {k: float(old.get(k, 0)) for k in tot25.index}
add_col("idosos_65_2025", "Pessoas de 65+ (2025)", "pct", "da população", "ibge_pop_idade",
        "Parcela da população com 65 anos ou mais em 2025 (IBGE, população por idade).",
        {k: round(idosos[k] / tot25[k], 4) for k in tot25.index if tot25[k] > 0})
add_lens("idosos_65_2025", "Idosos 65+ (2025)", "🧓", "l-age", "da população", "pct", "age", "neutral", "ibge_pop_idade",
         "Parcela da população com 65 anos ou mais em 2025, somando os municípios do hex.",
         ratio_lens(idosos, {k: float(v) for k, v in tot25.items()}, digits=3))
# fecundidade 2024: soma, por idade da mãe (15–49), de nascidos ÷ mulheres daquela idade
nasc = pd.read_parquet(RM / "sinasc_nascimentos_2010_2024.parquet", filters=[("ano", "==", 2024)])
w24 = pop[(pop["ano"] == 2024) & (pop["sexo"] == "2") & (pop["idade"].between(15, 49))]
w24 = w24.assign(cod6=w24["cod_mun"].str[:6]).groupby(["cod6", "idade"])["populacao"].sum()
nb = nasc[nasc["idade_mae"].between(15, 49)].groupby(["cod6", "idade_mae"])["n"].sum()
full = {c[:6]: c for c in tot25.index}
tft, births = {}, {}
for cod6, grp in nb.groupby(level=0):
    if cod6 not in full:
        continue
    s = 0.0
    for (_, a), n in grp.items():
        w = w24.get((cod6, a), 0)
        if w > 0:
            s += n / w
    tft[full[cod6]] = round(s, 3)
    births[full[cod6]] = float(grp.sum())
add_col("fecundidade_2024", "Filhos por mulher (2024)", "float", "filhos por mulher", "sinasc_2024",
        "Taxa de fecundidade total de 2024: soma, de 15 a 49 anos, dos nascidos vivos (SINASC) ÷ mulheres de cada idade (IBGE).", tft)
women = w24.groupby(level=0).sum()
wom = {full[c]: float(v) for c, v in women.items() if c in full}
# hex: TFT aproximada pela razão nascimentos ÷ mulheres 15–49 × 35 anos (mesma ordem de grandeza da TFT, estável em hex)
add_lens("fecundidade_2024", "Fecundidade (2024)", "👶", "l-people", "filhos por mulher (aprox.)", "float", "foreign_born", "neutral",
         "sinasc_2024",
         "Nascidos vivos em 2024 (SINASC, pela residência da mãe) ÷ mulheres de 15 a 49 anos (IBGE) × 35: aproxima a taxa de fecundidade total no hex. A tabela de municípios traz a taxa calculada idade a idade.",
         ratio_lens(births, wom, scale=35, digits=2, min_den=200),
         note="Nascimentos pela residência da mãe; em hexes pouco povoados o número oscila de um ano para o outro.")

# --- gravar ------------------------------------------------------------------------------------------------------
ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
if not any(g["id"] == "recent" for g in ld["groups"]):
    ld["groups"].append({"id": "recent", "name": "Dados recentes (2023–2026)"})
json.dump(ld, open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))

for f in fields:
    if f["key"] in cdoc["columns"]:
        j = cdoc["columns"].index(f["key"])
        for r in cdoc["rows"]:
            r[j] = cols[f["key"]].get(r[ci["geoid"]])
        continue
    cdoc["columns"].append(f["key"])
    cdoc["fields"].append(f)
    for r in cdoc["rows"]:
        r.append(cols[f["key"]].get(r[ci["geoid"]]))
json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

PIN = {
    "ideb": f"{GH}/Clarareis03/app-ideb-2023/44fad4aa84e862932553ffce3b367e2ff66f669c/data/processed/ideb_tratado.parquet",
    "sinisa": f"{GH}/herbarth/a3-saneamento-inteligente/fa7bad0eb6f08823611d731e0386c5ebe37ebb04/data/processed/saneamento_municipios_2024_parcial.csv",
    "frota": "https://github.com/MatheusJulidori/frota-senatran/tree/abf6e988a111587d4d0aa6242da1e4845f887163/data",
    "tse": f"{GH}/pablonora/transparencia-eleitoral-municipios/00dd1d0f27b48d2ebf1eaec73685e973ab85a5d6/docs/data/brasil.json",
    "pop": f"{GH}/Dev-Cenarios/painel-demografico-brasil/e392982cd149ae4655c127dafa078aa2d1883df7/data/pop_ibge.parquet",
    "sinasc": f"{GH}/Dev-Cenarios/painel-demografico-brasil/e392982cd149ae4655c127dafa078aa2d1883df7/data/nascimentos.parquet",
}
NEW = [
    {"id": "inep_ideb", "title": "IDEB 2023 por município (anos iniciais, rede municipal)", "publisher": "INEP, via Clarareis03/app-ideb-2023",
     "homepage": "https://www.gov.br/inep/pt-br/areas-de-atuacao/pesquisas-estatisticas-e-indicadores/ideb/resultados",
     "license": "Dados públicos (INEP)", "vintage": "2023 (o IDEB 2025 sai em 2026–2027)",
     "description": "Nota do IDEB 2023 e matrículas do 5º ano da rede municipal de cada município.", "used_for": ["Lente IDEB 2023"],
     "files": [fileinfo("ideb_2023_rede_municipal.parquet", PIN["ideb"])]},
    {"id": "sinisa_2025", "title": "SINISA 2025 (referência 2024): resíduos sólidos urbanos", "publisher": "Ministério das Cidades, via herbarth/a3-saneamento-inteligente",
     "homepage": "https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/saneamento/sinisa",
     "license": "Dados públicos", "vintage": "2024 (divulgado em 2025)",
     "description": "População atendida pela coleta de lixo e pela coleta seletiva, por município que respondeu ao SINISA.",
     "used_for": ["Lentes de coleta de lixo e coleta seletiva"], "files": [fileinfo("sinisa_residuos_2024.csv", PIN["sinisa"])]},
    {"id": "senatran_frota", "title": "Frota de veículos por município, outubro de 2026", "publisher": "SENATRAN (RENAVAM), via MatheusJulidori/frota-senatran",
     "homepage": "https://www.gov.br/transportes/pt-br/assuntos/transito/conteudo-Senatran/frota-de-veiculos-2026",
     "license": "Dados públicos", "vintage": "outubro de 2026",
     "description": "Arquivo mensal completo (marca, modelo, ano por município), reduzido aqui a total de veículos e idade média por município.",
     "used_for": ["Lentes de veículos e idade da frota"], "files": [fileinfo("frota_out2026.txt.zst", PIN["frota"])]},
    {"id": "rais_2025", "title": "RAIS 2025: vínculos formais ativos por município e setor (total oficial)", "publisher": "Ministério do Trabalho e Emprego (PDET)",
     "homepage": "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/rais",
     "license": "Dados públicos", "vintage": "31/12/2025",
     "description": "Microdados da RAIS 2025 somados por município e divisão da CNAE no GitHub Actions, sem os 720.825 vínculos marcados como abandonados: 59.970.945, igual ao Sumário Executivo do MTE. Outra cópia pública, com os abandonados, soma 60,69 milhões e não é usada nos totais.",
     "used_for": ["Barra do topo", "Empregos por setor", "Lente de empregos formais 2025"],
     "files": [comum.fileinfo(p, "ftp://ftp.mtps.gov.br/pdet/microdados/RAIS/2025/", "2026-12-22") for p in sorted((ROOT / "raw_regional2").glob("rais_2025_*.csv"))]},
    {"id": "tse_eleitorado", "title": "Perfil do eleitorado atual (junho de 2026)", "publisher": "TSE, via pablonora/transparencia-eleitoral-municipios",
     "homepage": "https://dadosabertos.tse.jus.br/dataset/eleitorado-atual", "license": "Dados públicos", "vintage": "junho de 2026",
     "description": "Eleitores registrados por município (só a contagem; nada sobre votos).", "used_for": ["Tabela de municípios"],
     "files": [fileinfo("tse_eleitorado_2026.json", PIN["tse"])]},
    {"id": "ibge_pop_idade", "title": "População por município, sexo e idade simples, 2010–2025", "publisher": "IBGE, via Dev-Cenarios/painel-demografico-brasil",
     "homepage": "https://www.ibge.gov.br/estatisticas/sociais/populacao.html", "license": "Dados públicos (IBGE)", "vintage": "2025",
     "description": "População por idade em 2024 e 2025 (o repositório não mostra o tratamento; o total de 2025, 213,4 milhões, bate com a estimativa do IBGE).",
     "used_for": ["Lentes de idosos e fecundidade"], "files": [fileinfo("pop_idade_ibge_2010_2025.parquet", PIN["pop"])]},
    {"id": "sinasc_2024", "title": "Nascidos vivos por município e idade da mãe (SINASC)", "publisher": "DATASUS, via Dev-Cenarios/painel-demografico-brasil",
     "homepage": "https://opendatasus.saude.gov.br/dataset/sistema-de-informacao-sobre-nascidos-vivos-sinasc", "license": "Dados públicos",
     "vintage": "2024 (o DATASUS fecha cada ano com atraso)", "description": "Nascidos vivos de 2024 pela residência da mãe.",
     "used_for": ["Lente de fecundidade"], "files": [fileinfo("sinasc_nascimentos_2010_2024.parquet", PIN["sinasc"])]},
]
src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(lenses)} lentes novas, {len(fields)} colunas de municípios, {len(NEW)} fontes")
