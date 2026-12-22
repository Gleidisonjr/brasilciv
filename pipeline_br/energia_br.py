"""Brasil: energia elétrica, coletada das fontes oficiais pelo GitHub Actions (tools/coleta_energia.py).

Tudo aqui é DESCRITIVO: somas, razões, taxas e médias simples. Nada é estimado ou modelado.
Metodologia, fórmulas e limitações: docs/metodologia/energia.md.

- ANEEL, micro e minigeração distribuída (GD): potência instalada (kW) e nº de sistemas por município, classe de
  consumo e tipo de geração; ano da data cadastral → estoque até 31/12/2024 e crescimento até dez/2026.
- ANEEL, tarifas homologadas: tarifa residencial B1 convencional (TUSD + TE, sem impostos nem bandeira) vigente em
  21/12/2026, atribuída ao município pela distribuidora que atende a maior parte dos sistemas de GD dele.
- EPE, consumo mensal de energia elétrica por classe e UF: consumo de 2025 por habitante e por consumidor residencial
  (não há série oficial aberta por município; o valor da UF é pintado em todos os hexes dela).
- INPE/LABREN, Atlas Brasileiro de Energia Solar (2017): irradiação global horizontal média, grade de 0,1° → média por hex.
- Global Wind Atlas 3 (DTU/Banco Mundial): velocidade média do vento a 100 m, reamostrada a 0,1° → média por hex.
- ANEEL SIGA: usinas em construção ou com construção não iniciada → web/data/energia_usinas.json (camada desligada
  por padrão no mapa).

Arquivos em raw_energia/ (branch coleta-energia). Lentes no grupo "Energia"; colunas novas no counties.json.
"""

from __future__ import annotations

import hashlib
import json
import pickle
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from world_br import UF, Albers, MapProj  # noqa: E402

RE, WEB = ROOT / "raw_energia", ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]
P = W["proj"]
proj = MapProj(Albers(**P["albers"]), P["min_x"], P["max_y"], P["margin"])
WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_energia.py"
HOJE = "2026-12-21"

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
for r in cdoc["rows"]:  # municípios pequenos demais para a treliça: hex da sede
    if not share.get(r[ci["geoid"]]) and r[ci["cell"]] is not None:
        share[r[ci["geoid"]]] = [(r[ci["cell"]], 1.0)]
pop_mun = {r[ci["geoid"]]: r[ci["population"]] for r in cdoc["rows"] if r[ci["population"]]}
uf_mun = {r[ci["geoid"]]: r[ci["state"]] for r in cdoc["rows"]}
GEOS = set(uf_mun)  # inclui Boa Esperança do Norte (MT, instalado em 2025), que ainda não tem população no mapa
geo6 = {g[:6]: g for g in GEOS}


def spread(values: dict) -> list:
    out = [0.0] * grid.size
    for cod, v in values.items():
        if v is None:
            continue
        for cell, f in share.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, scale=1.0, digits=3, min_den=0.0):
    """num/den por hex, só com os municípios presentes em num (os demais ficam sem dado, não zero)."""
    a, b = spread(num), spread({k: den[k] for k in num if k in den})
    return [round(a[i] / b[i] * scale, digits) if owner[i] >= 0 and b[i] > min_den else None for i in range(grid.size)]


def mean_lens(values: dict, digits=3):
    """Média dos municípios do hex ponderada pela parcela de cada um no hex (para valores que não se somam, como tarifas)."""
    return ratio_lens({k: v * pop_mun.get(k, 0) for k, v in values.items()}, pop_mun, digits=digits)


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]] if v else [0, 1]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().upper()
    return "".join(ch for ch in s if ch.isalnum())


def fileinfo(name, url):
    p = RE / name
    return {"file": name, "url": url, "retrieved": HOJE, "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


def report():
    st = {}
    for f in ("coleta.json", "coleta_gd.json", "coleta_siga.json"):
        if (RE / f).exists():
            st.update(json.load(open(RE / f)))
    return st


REP = report()
cols, fields, lenses, NEW = {}, [], [], []
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}


def add_col(key, label, fmt, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source, "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None):
    d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
    L = {"id": id_, "group": "energia", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": scale,
         "higher_is": higher, "source": source, "ramp": US[ramp], "domain": [round(d[0], 4), round(d[1], 4)],
         "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)


AN = "https://dadosabertos.aneel.gov.br/dataset"
CONF = {}  # conferências contra totais oficiais (vão para o log e para docs/metodologia/energia.md)

# --- 1. Geração distribuída (ANEEL) -------------------------------------------------------------------------------
dist_principal = {}
if (RE / "gd_mun.csv").exists():
    gd = pd.read_csv(RE / "gd_mun.csv", dtype={"cod_ibge": str, "ano_conexao": int})
    tt = json.load(open(RE / "gd_totais.json"))
    gd["geo"] = gd["cod_ibge"].map(lambda c: c if c in GEOS else geo6.get(str(c)[:6]))
    fora = gd[gd.geo.isna()]
    gd = gd[gd.geo.notna()]
    gd["classe"] = gd["classe"].str.strip()
    # conferência 1: soma dos municípios = total da base (por tipo de geração)
    base_kw = sum(v["kw"] for v in tt["por_tipo"].values())
    base_n = sum(v["n"] for v in tt["por_tipo"].values())
    CONF["gd_soma_municipios_kw"] = (round(gd.kw.sum() / 1e6, 3), round(base_kw / 1e6, 3))
    CONF["gd_soma_municipios_n"] = (int(gd.n.sum()), base_n)
    CONF["gd_fora_do_mapa"] = (int(fora.n.sum()), round(fora.kw.sum() / 1e3, 1))
    sol = gd[gd.tipo == "UFV"]
    ate24 = gd[gd.ano_conexao <= 2024]
    kw_all = gd.groupby("geo").kw.sum().to_dict()
    n_all = gd.groupby("geo").n.sum().to_dict()
    kw_sol = sol.groupby("geo").kw.sum().to_dict()
    n_sol = sol.groupby("geo").n.sum().to_dict()
    kw24 = ate24.groupby("geo").kw.sum().to_dict()
    kw_novo = gd[gd.ano_conexao >= 2025].groupby("geo").kw.sum().to_dict()
    CONF["gd_ate_2024_kw"] = round(ate24.kw.sum() / 1e6, 2)
    CONF["gd_2024_kw"] = round(gd[gd.ano_conexao == 2024].kw.sum() / 1e6, 2)
    CONF["gd_2024_n"] = int(gd[gd.ano_conexao == 2024].n.sum())
    DMAX = tt.get("data_max", "")
    DLAB = f"{DMAX[8:10]}/{DMAX[5:7]}/{DMAX[:4]}" if len(DMAX) >= 10 else "dez/2026"
    CL = {"Residencial": "residencial", "Comercial": "comercial", "Rural": "rural", "Industrial": "industrial"}
    by_cl = sol.assign(cl=sol.classe.map(lambda c: CL.get(c, "outras"))).groupby(["geo", "cl"]).kw.sum()
    kw_mw = lambda d: {k: round(v / 1000, 3) for k, v in d.items()}  # noqa: E731
    add_col("gd_kw", f"Geração distribuída: potência total (kW, até {DLAB})", "float", "kW", "aneel_gd",
            f"Soma da potência instalada (kW) de todos os sistemas de micro e minigeração distribuída do município "
            f"(solar, térmica, hídrica e eólica), base da ANEEL com dados até {DLAB}.", {k: round(v, 1) for k, v in kw_all.items()})
    add_col("gd_sistemas", f"Geração distribuída: nº de sistemas (até {DLAB})", "int", "sistemas", "aneel_gd",
            "Número de empreendimentos de micro e minigeração distribuída conectados no município (ANEEL).", {k: int(v) for k, v in n_all.items()})
    add_col("gd_solar_kw", f"GD solar: potência (kW, até {DLAB})", "float", "kW", "aneel_gd",
            "Potência (kW) dos sistemas fotovoltaicos (UFV) de geração distribuída do município (ANEEL).", {k: round(v, 1) for k, v in kw_sol.items()})
    for cl in ("residencial", "comercial", "rural", "industrial", "outras"):
        v = {g: round(x, 1) for (g, c), x in by_cl.items() if c == cl}
        lab = "outras classes (poder público, serviço público, iluminação…)" if cl == "outras" else f"classe {cl}"
        add_col(f"gd_solar_kw_{cl}", f"GD solar, {lab.split(' (')[0]} (kW)", "float", "kW", "aneel_gd",
                f"Potência (kW) dos sistemas solares de GD da {lab} no município (ANEEL).", v)
    add_col("gd_kw_ate_2024", "Geração distribuída: potência até 31/12/2024 (kW)", "float", "kW", "aneel_gd",
            "Potência (kW) dos sistemas de GD do município com data cadastral até 31/12/2024 (ANEEL).", {k: round(v, 1) for k, v in kw24.items()})
    cres = {k: kw_novo.get(k, 0.0) / v for k, v in kw24.items() if v >= 50}
    add_col("gd_crescimento", f"Crescimento da GD (fim de 2024 → {DLAB})", "pct", None, "aneel_gd",
            "(potência com data cadastral em 2025–2026) ÷ (potência com data até 31/12/2024). Só municípios com pelo menos 50 kW em 2024.",
            {k: round(v, 4) for k, v in cres.items()})
    add_col("gd_kw_por_mil_hab", "GD: kW por mil habitantes", "float", "kW por mil hab.", "aneel_gd",
            "Potência total de geração distribuída (kW) ÷ população estimada 2026 × 1.000.",
            {k: round(v / pop_mun[k] * 1000, 1) for k, v in kw_all.items() if pop_mun.get(k)})

    add_lens("gd_kw_mil_hab", "Geração distribuída por habitante", "☀️", "r-solar", "kW por mil hab.", "float", "income", "neutral",
             "aneel_gd", f"Potência de micro e minigeração distribuída (quase toda solar) por mil habitantes, até {DLAB} (ANEEL). "
             "É a geração no telhado de casas, comércios e propriedades rurais.",
             ratio_lens(kw_all, pop_mun, scale=1000, digits=1), scale="log",
             note="Conta onde o sistema está instalado. Fazendas solares de minigeração (até 5 MW) que compensam créditos em outros "
                  "endereços (geração compartilhada, autoconsumo remoto) elevam municípios pequenos.")
    add_lens("gd_sistemas_mil_hab", "Sistemas de geração distribuída por mil habitantes", "🏠", "r-solar", "sistemas por mil hab.", "float",
             "broadband", "neutral", "aneel_gd", f"Número de sistemas de micro e minigeração distribuída por mil habitantes, até {DLAB} (ANEEL). "
             "Mede quantos pontos geram, não quanto geram: muitos sistemas pequenos = adoção pelas famílias.",
             ratio_lens(n_all, pop_mun, scale=1000, digits=2), scale="log")
    add_lens("gd_crescimento", f"Crescimento da geração distribuída (2024 → {DMAX[:4] or '2026'})", "📈", "r-solar", "da potência de 2024",
             "pct", "income", "neutral", "aneel_gd",
             f"Quanto a potência de GD cresceu de 31/12/2024 até {DLAB}: potência nova (2025–2026) ÷ potência existente no fim de 2024. "
             "100% = dobrou.", ratio_lens({k: kw_novo.get(k, 0.0) for k in kw24}, kw24, digits=3, min_den=50),
             domain=[0.1, 1.0], note="Ano pela data cadastral do empreendimento na base da ANEEL (não há coluna de data de conexão). "
                                     "Hexes com menos de 50 kW em 2024 ficam sem dado.")
    res_kw = {g: x for (g, c), x in by_cl.items() if c == "residencial"}
    add_lens("gd_parcela_residencial", "Parcela residencial da GD solar", "🏡", "l-home", "da potência solar", "pct", "home", "neutral",
             "aneel_gd", "Parcela da potência solar de geração distribuída que está em unidades residenciais (o resto é comércio, "
             "propriedades rurais, indústria e poder público).", ratio_lens({k: res_kw.get(k, 0.0) for k in kw_sol}, kw_sol, digits=3, min_den=10),
             domain=[0.1, 0.8])
    # distribuidora que atende o município: a com mais sistemas de GD nele
    dd = pd.read_csv(RE / "gd_distrib_mun.csv", dtype={"cod_ibge": str})
    dd["geo"] = dd["cod_ibge"].map(lambda c: c if c in GEOS else geo6.get(str(c)[:6]))
    dd = dd[dd.geo.notna() & (dd.distribuidora != "?")]
    dd["distribuidora"] = dd["distribuidora"].str.strip()
    top = dd.sort_values("n").groupby("geo").tail(1).set_index("geo")
    tot_d = dd.groupby("geo").n.sum()
    dist_principal = top["distribuidora"].to_dict()
    dist_share = (top["n"] / tot_d).to_dict()
    CONF["municipios_mais_de_uma_distribuidora"] = int((dd.groupby("geo").size() > 1).sum())
    add_col("distribuidora", "Distribuidora de energia", "text", None, "aneel_gd",
            "Distribuidora que atende a maior parte dos sistemas de GD do município (proxy da área de concessão; ANEEL).",
            dist_principal)
    print(f"GD: {gd.n.sum():,} sistemas, {gd.kw.sum() / 1e6:.2f} GW em {gd.geo.nunique()} municípios "
          f"(solar {sol.kw.sum() / 1e6:.2f} GW); até 2024 {CONF['gd_ate_2024_kw']} GW; fora do mapa {CONF['gd_fora_do_mapa']}")
    NEW.append({"id": "aneel_gd", "title": f"Micro e minigeração distribuída (ANEEL), até {DLAB}", "publisher": "Agência Nacional de Energia Elétrica (ANEEL)",
                "homepage": f"{AN}/relacao-de-empreendimentos-de-geracao-distribuida", "license": "Dados abertos (ODbL)",
                "vintage": f"base gerada em {tt.get('gerado')}; última data cadastral {DLAB}",
                "description": "Relação de empreendimentos de micro e minigeração distribuída (parquet, ~4,9 milhões de linhas), somada por "
                               "município (código IBGE), classe de consumo, tipo de geração e ano da data cadastral; nome e CPF/CNPJ dos "
                               "titulares são descartados na coleta.",
                "used_for": ["Lentes de GD por habitante, sistemas, crescimento e parcela residencial", "Colunas de GD e distribuidora"],
                "files": [fileinfo("gd_mun.csv", REP.get("gd", {}).get("url", f"{AN}/relacao-de-empreendimentos-de-geracao-distribuida")),
                          fileinfo("gd_distrib_mun.csv", REP.get("gd", {}).get("url", "")), fileinfo("gd_totais.json", "")]})
else:
    print("GD: raw_energia/gd_mun.csv ausente, pulando")

# --- 2. Tarifa residencial (ANEEL) --------------------------------------------------------------------------------
if (RE / "tarifas_b1.csv").exists() and dist_principal:
    t = pd.read_csv(RE / "tarifas_b1.csv", dtype=str)
    t = t[(t.DscBaseTarifaria == "Tarifa de Aplicação") & (t.DscSubClasse == "Residencial") & (t.DscModalidadeTarifaria == "Convencional")
          & (t.DscDetalhe == "Não se aplica") & (t.NomPostoTarifario == "Não se aplica") & (t.DscUnidadeTerciaria == "MWh")
          & (t.DatInicioVigencia <= HOJE)]
    for c in ("VlrTUSD", "VlrTE"):
        t[c] = pd.to_numeric(t[c].str.replace(".", "", regex=False).str.replace(",", ".", regex=False), errors="coerce")
    t["agente"] = t.SigAgente.str.strip()
    t = t.sort_values("DatInicioVigencia").groupby("agente").tail(1)
    t["rs_kwh"] = (t.VlrTUSD + t.VlrTE) / 1000
    # nomes que mudaram por incorporação entre a base de GD e a de tarifas
    ALIAS_D = {"CPFL JAGUARI": "CPFL Santa Cruz", "RGE SUL": "RGE"}
    tar = t.set_index("agente")
    tarifa = {}
    for g, d in dist_principal.items():
        d = ALIAS_D.get(d, d)
        if d in tar.index:
            tarifa[g] = round(float(tar.loc[d, "rs_kwh"]), 4)
    sem = sorted({ALIAS_D.get(d, d) for d in dist_principal.values()} - set(tar.index))
    vig = {r.agente: (r.DatInicioVigencia, r.DatFimVigencia) for r in t.itertuples()}
    velhas = [a for a, (i, f) in vig.items() if f < HOJE]
    add_col("tarifa_residencial", "Tarifa residencial B1 (R$/kWh, sem impostos)", "float", "R$/kWh", "aneel_tarifas",
            f"TUSD + TE da tarifa de aplicação residencial B1 convencional da distribuidora do município, vigente em {HOJE[8:]}/{HOJE[5:7]}/{HOJE[:4]} "
            "(ANEEL). Sem ICMS, PIS/COFINS, CIP e bandeira tarifária.", tarifa, higher="bad")
    add_lens("tarifa_residencial", "Tarifa residencial de energia (sem impostos)", "💡", "i-utilities", "R$/kWh", "float", "poverty", "bad",
             "aneel_tarifas", "Tarifa homologada pela ANEEL para a classe residencial B1 convencional (TUSD + TE) da distribuidora que "
             "atende o município. É o preço antes de impostos e bandeiras: a conta final costuma ser 25–40% maior.",
             mean_lens(tarifa, digits=4), note="Município → distribuidora pela concessionária com mais sistemas de GD nele; onde há mais "
                                               "de uma (cooperativas, permissionárias) vale a principal.")
    print(f"tarifas: {len(t)} distribuidoras, {len(tarifa)} municípios; R$/kWh mediana {pd.Series(tarifa).median():.3f}, "
          f"mín {min(tarifa.values()):.3f}, máx {max(tarifa.values()):.3f}; sem tarifa: {sem}; vigência vencida: {velhas}")
    CONF["tarifa_sem_tarifa"] = sem
    NEW.append({"id": "aneel_tarifas", "title": "Tarifas homologadas das distribuidoras (ANEEL)", "publisher": "ANEEL",
                "homepage": f"{AN}/tarifas-distribuidoras-energia-eletrica", "license": "Dados abertos (ODbL)",
                "vintage": f"vigentes em {HOJE}", "description": "Tarifas de aplicação do subgrupo B1 residencial, modalidade convencional, "
                "sem SCEE; a última resolução homologatória com início de vigência até a data de corte, por distribuidora.",
                "used_for": ["Lente e coluna de tarifa residencial"],
                "files": [fileinfo("tarifas_b1.csv", REP.get("tarifas", {}).get("url", ""))]})

# --- 3. Consumo de energia por UF (EPE) ---------------------------------------------------------------------------
XL = next(iter(sorted(RE.glob("CONSUMO*.xlsx"))), None)
if XL:
    UFN = {norm(n): s for s, n in UF.values()}

    def epe(sheet, ano):
        d = pd.read_excel(XL, sheet_name=sheet, header=None)
        anos = d.iloc[4].astype(str).str.replace("*", "", regex=False).str.strip()
        cs = [j for j in range(1, d.shape[1]) if anos.iloc[j] == str(ano)]
        out = {}
        for i in range(7, d.shape[0]):
            s = UFN.get(norm(d.iloc[i, 0]))
            if s:
                out[s] = float(pd.to_numeric(d.iloc[i, cs], errors="coerce").sum())
        tot_br = float(pd.to_numeric(d.iloc[6, cs], errors="coerce").sum())
        return out, tot_br, len(cs)

    ANO_C = 2025
    ctot, ctot_br, nm = epe("CONSUMO POR UF", ANO_C)
    cres_, cres_br, _ = epe("CONSUMO RESIDENCIAL POR UF", ANO_C)
    ures, ures_br, _ = epe("CONSUMIDORES RES. POR UF", ANO_C)
    assert nm == 12 and len(ctot) == 27, (nm, len(ctot))
    CONF["epe_soma_ufs_vs_total_mwh"] = (round(sum(ctot.values())), round(ctot_br))
    pop_uf = defaultdict(float)
    for g, p in pop_mun.items():
        pop_uf[uf_mun[g]] += p
    # consumidores: média dos 12 meses (o arquivo traz o nº de consumidores de cada mês)
    kwh_mes_cons = {s: cres_[s] * 1000 / 12 / (ures[s] / 12) for s in cres_ if ures.get(s)}
    mwh_hab = {s: ctot[s] / pop_uf[s] for s in ctot if pop_uf.get(s)}
    by_uf_mun = lambda d: {g: d[uf_mun[g]] for g in GEOS if uf_mun.get(g) in d}  # noqa: E731
    add_col("consumo_uf_mwh_hab", f"Consumo de energia da UF por habitante ({ANO_C}, MWh)", "float", "MWh por hab.", "epe_consumo",
            f"Consumo de energia elétrica na rede da UF em {ANO_C} (EPE) ÷ população estimada 2026 da UF. Valor da UF, não do município.",
            {g: round(v, 3) for g, v in by_uf_mun(mwh_hab).items()})
    add_col("consumo_uf_residencial_kwh_mes", f"Consumo residencial médio da UF ({ANO_C}, kWh/mês)", "float", "kWh/mês", "epe_consumo",
            f"Consumo residencial da UF em {ANO_C} ÷ nº médio de consumidores residenciais ÷ 12 (EPE). Valor da UF, não do município.",
            {g: round(v, 1) for g, v in by_uf_mun(kwh_mes_cons).items()})
    # hex → UF da maior parcela de município (a mesma usada no mapa de estados)
    cell_uf = {}
    best = {}
    for g, parts in share.items():
        s = uf_mun.get(g)
        for cell, f in parts:
            w_ = f * pop_mun.get(g, 1)
            if w_ > best.get(cell, -1):
                best[cell], cell_uf[cell] = w_, s

    def per_uf(d, dig):
        return [round(d[cell_uf[i]], dig) if owner[i] >= 0 and cell_uf.get(i) in d else None for i in range(grid.size)]

    add_lens("consumo_mwh_hab_uf", f"Consumo de energia por habitante, por UF ({ANO_C})", "🔌", "i-utilities", "MWh por hab. (UF)",
             "float", "income", "neutral", "epe_consumo",
             f"Consumo de energia elétrica na rede em {ANO_C} (todas as classes: residencial, industrial, comercial, rural…) ÷ população "
             "da UF. Estados com indústria eletrointensiva (alumínio, mineração, celulose) ficam no topo.", per_uf(mwh_hab, 2),
             note="Dado por UF: a EPE não publica consumo por município. Todos os hexes do estado têm o mesmo valor.")
    add_lens("consumo_residencial_uf", f"Consumo residencial médio, por UF ({ANO_C})", "🏠", "i-utilities", "kWh/mês por consumidor",
             "float", "income", "neutral", "epe_consumo",
             f"Quanto uma unidade residencial consome em média por mês, {ANO_C} (EPE): consumo residencial ÷ consumidores residenciais. "
             "Clima quente (ar-condicionado) e renda puxam para cima.", per_uf(kwh_mes_cons, 1),
             note="Dado por UF: a EPE não publica consumo por município. Todos os hexes do estado têm o mesmo valor.")
    print(f"EPE {ANO_C}: consumo {ctot_br / 1e6:.1f} TWh (soma UFs {sum(ctot.values()) / 1e6:.1f}); residencial {cres_br / 1e6:.1f} TWh; "
          f"{ures_br / 12 / 1e6:.1f} mi consumidores residenciais; kWh/mês Brasil {cres_br * 1000 / ures_br:.0f}")
    CONF["epe_consumo_total_twh"] = round(ctot_br / 1e6, 1)
    CONF["epe_residencial_kwh_mes_br"] = round(cres_br * 1000 / ures_br, 1)
    NEW.append({"id": "epe_consumo", "title": f"Consumo mensal de energia elétrica por classe e UF (EPE), {ANO_C}",
                "publisher": "Empresa de Pesquisa Energética (EPE)",
                "homepage": "https://www.epe.gov.br/pt/publicacoes-dados-abertos/publicacoes/consumo-de-energia-eletrica", "license": "Dados públicos",
                "vintage": f"jan–dez/{ANO_C} (planilha atualizada em 2026)",
                "description": "Planilha 'Consumo mensal de energia elétrica por classe' (abas por UF de consumo total, residencial e "
                               "consumidores residenciais), somada nos 12 meses do ano.",
                "used_for": ["Lentes de consumo por habitante e residencial por UF"],
                "files": [fileinfo(XL.name, REP.get("consumo", {}).get("epe", [{}])[0].get("url", ""))]})

# --- 4 e 5. Irradiação solar e vento: grades de 0,1° → média por hex -----------------------------------------------


def grid_mean(csv, col, factor=1.0, digits=2):
    g = pd.read_csv(RE / csv)
    x, y = proj(g["lon"].to_numpy(), g["lat"].to_numpy())
    s, n = np.zeros(grid.size), np.zeros(grid.size)
    for xi, yi, v in zip(x, y, g[col].to_numpy()):
        if v != v:
            continue
        c = grid.cell_at(float(xi), float(yi))
        if c >= 0 and owner[c] >= 0:
            s[c] += v
            n[c] += 1
    return [round(s[i] / n[i] * factor, digits) if n[i] > 0 else None for i in range(grid.size)], int(n.sum())


if (RE / "ghi_grade.csv").exists():
    vals, npt = grid_mean("ghi_grade.csv", "ghi_wh_m2_dia", factor=1 / 1000)
    add_lens("irradiacao_solar", "Irradiação solar (média anual)", "🌞", "r-solar", "kWh/m² por dia", "float", "disasters", "neutral",
             "inpe_atlas_solar", "Irradiação global horizontal média diária (média anual 1999–2015) do Atlas Brasileiro de Energia Solar: "
             "quanta energia do sol chega a cada m² de chão. Dado físico, não depende de população nem de economia.",
             vals, note="Média simples dos pontos da grade de 0,1° (~10 km) que caem no hex.")
    print(f"solar: {npt} pontos em {sum(v is not None for v in vals)} hexes, mín {min(v for v in vals if v):.2f}, máx {max(v for v in vals if v):.2f}")
    NEW.append({"id": "inpe_atlas_solar", "title": "Atlas Brasileiro de Energia Solar, 2ª ed. (2017)", "publisher": "INPE, Laboratório de Modelagem e "
                "Estudos de Recursos Renováveis de Energia (LABREN)", "homepage": "https://labren.ccst.inpe.br/atlas_2017.html",
                "license": "Dados públicos (citar Pereira et al., 2017)", "vintage": "2017 (médias de 1999–2015)",
                "description": "Irradiação global horizontal, médias anuais em grade de 0,1° (arquivo global_horizontal_means.csv).",
                "used_for": ["Lente de irradiação solar"], "files": [fileinfo("ghi_grade.csv", REP.get("solar", {}).get("url", ""))]})

if (RE / "vento100_grade.csv").exists():
    vals, npt = grid_mean("vento100_grade.csv", "vento100_ms")
    add_lens("vento_100m", "Velocidade média do vento a 100 m", "🌬️", "r-wind", "m/s", "float", "commute", "neutral", "gwa_vento",
             "Velocidade média do vento a 100 m de altura (altura típica do rotor de um aerogerador), Global Wind Atlas 3. "
             "Acima de ~7 m/s costuma ser bom para usinas eólicas — o litoral e o interior do Nordeste e o Sul se destacam.",
             vals, note="Média simples dos pontos de 0,1° do hex (reamostragem por média do raster de 250 m).")
    print(f"vento: {npt} pontos em {sum(v is not None for v in vals)} hexes, máx {max(v for v in vals if v):.2f} m/s")
    NEW.append({"id": "gwa_vento", "title": "Global Wind Atlas 3 (velocidade média a 100 m)", "publisher": "DTU Wind Energy / Banco Mundial (ESMAP)",
                "homepage": "https://globalwindatlas.info/", "license": "CC BY 4.0", "vintage": "GWA 3 (período 2008–2017)",
                "description": "GeoTIFF do Brasil da velocidade média do vento a 100 m, reamostrado por média para 0,1° no GitHub Actions.",
                "used_for": ["Lente de vento"], "files": [fileinfo("vento100_grade.csv", REP.get("vento", {}).get("url", ""))]})

# --- 6. Usinas outorgadas ainda não em operação (ANEEL SIGA) → camada de marcadores --------------------------------
if (RE / "siga_futuro.csv").exists():
    s = pd.read_csv(RE / "siga_futuro.csv")
    fases = pd.read_csv(RE / "siga_fases.csv")
    s = s.dropna(subset=["NumCoordNEmpreendimento", "NumCoordEEmpreendimento"])
    s = s[s.mw.notna() & (s.mw > 0)]
    lat, lon = s["NumCoordNEmpreendimento"].to_numpy(float), s["NumCoordEEmpreendimento"].to_numpy(float)
    ok = (lat > -34.5) & (lat < 6) & (lon > -74.5) & (lon < -28)
    s = s[ok]
    x, y = proj(lon[ok], lat[ok])
    TIPO = {"UFV": "solar", "EOL": "eolica", "UHE": "hidro", "PCH": "hidro", "CGH": "hidro", "UTE": "termica", "UTN": "nuclear"}
    items = []
    for r, xi, yi in zip(s.itertuples(), x, y):
        c = grid.cell_at(float(xi), float(yi))
        items.append({"x": round(float(xi), 2), "y": round(float(yi), 2), "cell": int(c), "nome": r.NomEmpreendimento,
                      "tipo": TIPO.get(r.SigTipoGeracao, "outra"), "sigla": r.SigTipoGeracao, "fase": r.DscFaseUsina,
                      "fonte": r.NomFonteCombustivel, "mw": round(float(r.mw), 2), "mun": r.DscMuninicpios})
    items.sort(key=lambda d: -d["mw"])
    resumo = s.groupby(["DscFaseUsina", "SigTipoGeracao"]).agg(n=("mw", "size"), mw=("mw", "sum")).round(1).reset_index()
    doc = {"version": 1, "sources": ["aneel_siga_futuras"], "vintage": REP.get("siga", {}).get("gerado"), "n": len(items),
           "nota": "Usinas com outorga da ANEEL ainda não em operação (em construção ou com construção não iniciada). "
                   "Outorga não garante que a usina será construída.",
           "resumo": resumo.to_dict("records"), "usinas": items}
    json.dump(doc, open(WEB / "energia_usinas.json", "w"), ensure_ascii=False, separators=(",", ":"))
    fut = fases[fases.DscFaseUsina != "Operação"]
    CONF["siga_futuras_n_mw"] = (int(fut.n.sum()), round(float(fut.mw.sum()), 1))
    CONF["siga_no_mapa_n_mw"] = (len(items), round(float(s.mw.sum()), 1))
    CONF["siga_operacao_mw"] = round(float(fases[fases.DscFaseUsina == "Operação"].mw.sum()), 1)
    print(f"SIGA: {len(items)} usinas futuras no mapa ({s.mw.sum() / 1000:.1f} GW) de {int(fut.n.sum())} ({fut.mw.sum() / 1000:.1f} GW); "
          f"em operação {CONF['siga_operacao_mw'] / 1000:.1f} GW")
    NEW.append({"id": "aneel_siga_futuras", "title": "SIGA: usinas outorgadas ainda não em operação (ANEEL)", "publisher": "ANEEL, Sistema de Informações de Geração",
                "homepage": f"{AN}/siga-sistema-de-informacoes-de-geracao-da-aneel", "license": "Dados abertos (ODbL)",
                "vintage": REP.get("siga", {}).get("gerado", ""),
                "description": "Todas as usinas outorgadas; no mapa só as em construção ou com construção não iniciada, nas coordenadas "
                               "informadas à ANEEL (camada 'Usinas planejadas', desligada por padrão).",
                "used_for": ["Camada de usinas planejadas"],
                "files": [fileinfo("siga_futuro.csv", REP.get("siga", {}).get("url", "")), fileinfo("siga_fases.csv", REP.get("siga", {}).get("url", ""))]})

# --- gravar ------------------------------------------------------------------------------------------------------
ld = json.load(open(WEB / "lenses.json"))
if not any(g["id"] == "energia" for g in ld["groups"]):
    ld["groups"].append({"id": "energia", "name": "Energia", "icon": "i-utilities"})
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
json.dump(ld, open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))

for f in fields:
    if f["key"] in cdoc["columns"]:
        j = cdoc["columns"].index(f["key"])
        cdoc["fields"][j] = f
        for r in cdoc["rows"]:
            r[j] = cols[f["key"]].get(r[ci["geoid"]])
        continue
    cdoc["columns"].append(f["key"])
    cdoc["fields"].append(f)
    for r in cdoc["rows"]:
        r.append(cols[f["key"]].get(r[ci["geoid"]]))
json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

for s_ in NEW:
    s_["description"] += f" Coleta: {WF}."
src = json.load(open(WEB / "sources.json"))
src = [x for x in src if x["id"] not in {y["id"] for y in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
json.dump(CONF, open(RE / "conferencia.json", "w"), ensure_ascii=False, indent=1)
print("conferência:", json.dumps(CONF, ensure_ascii=False))
print(f"{len(lenses)} lentes novas, {len(fields)} colunas de municípios, {len(NEW)} fontes")
