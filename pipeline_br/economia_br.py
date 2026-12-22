"""Brasil: economia recente por município, coletada das fontes oficiais pelo GitHub Actions (tools/coleta_economia.py).

- Novo CAGED (MTE/PDET): admissões, desligamentos e saldo de empregos formais acumulados em 2026 (microdados mensais,
  movimentações no prazo + fora do prazo − exclusões, competências de 2026).
- ComexStat (MDIC/SECEX): exportações e importações por município do domicílio fiscal da empresa, 2025 e 2026
  (acumulado até o último mês publicado), e o principal produto exportado (SH4).
- SICONFI/DCA (Tesouro Nacional): receitas correntes, despesa liquidada, IPTU, ISS e transferências correntes de 2025
  (2024 quando a prefeitura não entregou a DCA de 2025).

Arquivos em raw_economia/ (branches coleta-economia-*). Lentes no grupo "Economia"; colunas novas no counties.json.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import comum  # noqa: E402
from comum import Passo, norm, pct_rank  # noqa: E402
from world_br import UF  # noqa: E402

RAW, RM, WEB = ROOT / "raw", ROOT / "raw_economia", ROOT / "web" / "data"
passo = Passo("economia", "raw_economia")
cdoc, ci, geo6 = passo.cdoc, passo.ci, passo.geo6
ratio_lens, add_col, add_lens, fileinfo = passo.ratio_lens, passo.add_col, passo.add_lens, passo.fileinfo
fields, lenses = passo.fields, passo.lenses
GH = "https://raw.githubusercontent.com"

pop_mun = {r[ci["geoid"]]: r[ci["population"]] for r in cdoc["rows"] if r[ci["population"]]}


UFN = {norm(n): s for s, n in UF.values()}
# nomes que mudaram em relação aos usados no mapa


# ==== economia ====
import pandas as pd  # noqa: E402

GEOS = set(pop_mun)
WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_economia.py"
NEW = []
MES = ["", "jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def report(name):
    p = RM / f"coleta_{name}.json"
    return json.load(open(p)) if p.exists() else {}


# --- 1. Novo CAGED 2026 -------------------------------------------------------------------------------------------
if (RM / "caged_2026.csv").exists():
    cg = pd.read_csv(RM / "caged_2026.csv", dtype={"cod6": str})
    cg = cg[cg.cod6.isin(geo6)]
    rep = report("caged")
    ED = rep.get("edicao", "2026")
    if "–" in ED and ED.split("–")[1][:2].isdigit():
        ED = f"jan–{MES[int(ED.split('–')[1][:2])]}/2026"
    adm = {geo6[c]: float(v) for c, v in zip(cg.cod6, cg.admissoes)}
    des = {geo6[c]: float(v) for c, v in zip(cg.cod6, cg.desligamentos)}
    sal = {geo6[c]: float(v) for c, v in zip(cg.cod6, cg.saldo)}
    for g in GEOS:
        for d in (adm, des, sal):
            d.setdefault(g, 0.0)
    add_col("caged_admissoes_2026", f"Admissões formais ({ED})", "int", "admissões", "mte_caged",
            f"Admissões com carteira assinada registradas no Novo CAGED, {ED}.", adm)
    add_col("caged_desligamentos_2026", f"Desligamentos formais ({ED})", "int", "desligamentos", "mte_caged",
            f"Desligamentos de empregos formais no Novo CAGED, {ED}.", des)
    add_col("caged_saldo_2026", f"Saldo de empregos formais ({ED})", "int", "empregos", "mte_caged",
            f"Admissões menos desligamentos no Novo CAGED, {ED}.", sal, higher="good")
    vals = ratio_lens(sal, pop_mun, scale=1000, digits=1)
    lo, hi = pct_rank(vals, 0.03, 0.97)
    add_lens("caged_saldo_2026", f"Saldo de empregos ({ED})", "💼", "i-professional", "empregos por mil hab.", "float", "income",
             "good", "mte_caged", f"Saldo de empregos com carteira (admissões − desligamentos) no Novo CAGED, {ED}, por mil habitantes.",
             vals, domain=[lo, hi],
             note="Saldo acumulado no ano; o emprego formal tem sazonalidade forte (safras, comércio de fim de ano).")
    print(f"CAGED {ED}: {len(cg)} municípios, saldo {sum(sal.values()):+,.0f}, admissões {sum(adm.values()):,.0f}")
    NEW.append({"id": "mte_caged", "title": f"Novo CAGED, {ED}", "publisher": "Ministério do Trabalho e Emprego (PDET)",
                "homepage": "https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/acoes-e-programas/programas-projetos-acoes-obras-e-atividades/estatisticas-trabalho/novo-caged",
                "license": "Dados públicos", "vintage": ED,
                "description": "Microdados mensais do Novo CAGED (movimentações no prazo, fora do prazo e exclusões), somados por município "
                               "nas competências de 2026.",
                "used_for": ["Lente e colunas de saldo de empregos formais"],
                "files": [fileinfo("caged_2026.csv", rep.get("url", "ftp://ftp.mtps.gov.br/pdet/microdados/NOVO CAGED/2026"))]})
else:
    print("CAGED: raw_economia/caged_2026.csv ausente, pulando")

# --- 2. ComexStat 2025–2026 ---------------------------------------------------------------------------------------
if (RM / "comex_mun.csv").exists():
    cx = pd.read_csv(RM / "comex_mun.csv", dtype={"CO_MUN": str, "top_sh4_2025": str, "top_sh4_2026": str})
    # o ComexStat numera alguns estados diferente do IBGE: SP 34→35, GO 53→52, MS 52→50, DF 54→53
    FIX = {"34": "35", "53": "52", "52": "50", "54": "53"}
    cx["geo"] = [c if c in GEOS else geo6.get(FIX.get(c[:2], c[:2]) + c[2:6]) for c in cx.CO_MUN]
    lost = cx[cx.geo.isna()]
    print(f"comex: {len(lost)} códigos sem município no mapa (US$ {lost.exp_2025.sum() / 1e6:.1f} mi em 2025)")
    cx = cx[cx.geo.notna()]
    sh4 = pd.read_csv(RM / "comex_sh4.csv", dtype=str).drop_duplicates("CO_SH4").set_index("CO_SH4")["NO_SH4_POR"].to_dict()
    MX = json.load(open(RM / "comex_meses.json"))["EXP_2026"]
    E26 = f"jan–{MES[MX]}/2026"
    d = {}
    for k in ("exp_2025", "imp_2025", "exp_2026", "imp_2026"):
        d[k] = {g: float(v) for g, v in zip(cx.geo, cx[k]) if v == v and v > 0}
    for g in GEOS:
        for k in d:
            d[k].setdefault(g, 0.0)

    def top(row, ano):
        c, v, t = row[f"top_sh4_{ano}"], row[f"top_sh4_fob_{ano}"], row[f"exp_{ano}"]
        if not isinstance(c, str) or not t or t != t:
            return None
        c = c.zfill(4)
        nm = sh4.get(c, "").split(";")[0].strip()
        if len(nm) > 70:
            nm = nm[:68].rsplit(" ", 1)[0] + "…"
        return f"{nm} (SH {c}, {v / t:.0%})"

    topd = {}
    for r in cx.to_dict("records"):
        t = top(r, 2026) or top(r, 2025)
        if t:
            topd[r["geo"]] = t
    add_col("exportacoes_2026", f"Exportações ({E26}, US$)", "int", "US$ FOB", "mdic_comexstat",
            f"Exportações das empresas com domicílio fiscal no município, {E26} (ComexStat).", d["exp_2026"])
    add_col("importacoes_2026", f"Importações ({E26}, US$)", "int", "US$ FOB", "mdic_comexstat",
            f"Importações das empresas com domicílio fiscal no município, {E26} (ComexStat).", d["imp_2026"])
    add_col("exportacoes_2025", "Exportações (2025, US$)", "int", "US$ FOB", "mdic_comexstat",
            "Exportações das empresas com domicílio fiscal no município em 2025 (ComexStat).", d["exp_2025"])
    add_col("importacoes_2025", "Importações (2025, US$)", "int", "US$ FOB", "mdic_comexstat",
            "Importações das empresas com domicílio fiscal no município em 2025 (ComexStat).", d["imp_2025"])
    add_col("exportacao_principal", f"Principal produto exportado ({E26})", "text", None, "mdic_comexstat",
            f"Posição SH4 com maior valor exportado em {E26} (2025 se o município não exportou em 2026) e sua parcela do total.", topd)
    add_lens("exportacoes_pc_2026", f"Exportações por habitante ({E26})", "🚢", "i-wholesale", "US$ por hab.", "float", "income",
             "neutral", "mdic_comexstat",
             f"Exportações (US$ FOB, {E26}) por habitante. Soja, minério, petróleo, carne e celulose dominam o mapa.",
             ratio_lens(d["exp_2026"], pop_mun, digits=1), scale="log", domain=[5, 20000],
             note="O ComexStat atribui a exportação ao domicílio fiscal da empresa exportadora, que nem sempre é onde se produz.")
    print(f"comex {E26}: exportações US$ {sum(d['exp_2026'].values()) / 1e9:.1f} bi, 2025 US$ {sum(d['exp_2025'].values()) / 1e9:.1f} bi, "
          f"{sum(v > 0 for v in d['exp_2026'].values())} municípios exportadores")
    B = "https://balanca.economia.gov.br/balanca/bd/comexstat-bd/mun"
    NEW.append({"id": "mdic_comexstat", "title": f"Comércio exterior por município (ComexStat), 2025 e {E26}",
                "publisher": "Ministério do Desenvolvimento, Indústria, Comércio e Serviços (MDIC/SECEX)",
                "homepage": "https://comexstat.mdic.gov.br/", "license": "Dados públicos", "vintage": f"2025; {E26}",
                "description": "Arquivos EXP/IMP_<ano>_MUN da base do ComexStat (valor FOB por município, SH4 e país), somados por "
                               "município; tabelas UF_MUN e NCM_SH para nomes.",
                "used_for": ["Lente de exportações por habitante", "Colunas de exportações, importações e principal produto"],
                "files": [fileinfo("comex_mun.csv", f"{B}/EXP_2026_MUN.csv"), fileinfo("comex_sh4.csv",
                          "https://balanca.economia.gov.br/balanca/bd/tabelas/NCM_SH.csv")]})
else:
    print("comex: raw_economia/comex_mun.csv ausente, pulando")

# --- 3. Finanças municipais (SICONFI/DCA) --------------------------------------------------------------------------
SCF = sorted(RM.glob("siconfi_dca*.csv"))  # um arquivo por shard da coleta
if SCF:
    sc = pd.concat([pd.read_csv(f, dtype={"cod": str}) for f in SCF])
    sc = sc[sc.ano.notna() & sc.cod.isin(GEOS)].fillna(0)
    ANO = int(sc.ano.mode()[0])
    na = int((sc.ano != ANO).sum())
    lab = f"DCA {ANO}"
    rc = {c: r for c, r in zip(sc.cod, sc.to_dict("records"))}
    rec = {c: r["rec_corr"] - r.get("rec_corr_ded", 0) for c, r in rc.items() if r["rec_corr"] > 0}
    desp = {c: r["desp_total"] for c, r in rc.items() if r.get("desp_total", 0) > 0}
    propria = {c: r["iptu"] + r["iss"] for c, r in rc.items() if r["rec_corr"] > 0}
    transf = {c: r["transf_corr"] for c, r in rc.items() if r["rec_corr"] > 0}
    recb = {c: r["rec_corr"] for c, r in rc.items() if r["rec_corr"] > 0}
    # por habitante: população do ano da declaração, como nos passos receitas e gasto (não a de 2026)
    pop_dca = {c: comum.populacao_estimada().get((c, int(r["ano"]))) or pop_mun[c] for c, r in rc.items()}
    dep = {c: transf[c] / recb[c] for c in recb}
    add_col("receita_corrente", f"Receita corrente da prefeitura ({lab})", "money", "R$", "stn_siconfi",
            f"Receitas correntes realizadas, líquidas de deduções (FUNDEB, restituições), {lab} (SICONFI).", rec)
    add_col("despesa_prefeitura", f"Despesa da prefeitura ({lab})", "money", "R$", "stn_siconfi",
            f"Despesa orçamentária total liquidada, {lab} (SICONFI).", desp)
    add_col("iptu_iss", f"IPTU + ISS ({lab})", "money", "R$", "stn_siconfi",
            f"Arrecadação bruta de IPTU e ISS, {lab} (SICONFI).", propria)
    add_col("dependencia_transferencias", f"Dependência de transferências ({lab})", "pct", None, "stn_siconfi",
            f"Transferências correntes (União, estado e outras) ÷ receitas correntes brutas, {lab} (SICONFI).", dep, higher="bad")
    add_lens("iptu_iss_pc", f"IPTU + ISS por habitante ({ANO})", "🏛️", "i-public-admin", "R$ por hab.", "float", "income", "good",
             "stn_siconfi", f"Arrecadação própria de IPTU e ISS por habitante ({lab}, SICONFI; população do mesmo ano): a base tributária da prefeitura.",
             ratio_lens(propria, pop_dca, digits=1), scale="log",
             note=f"{na} municípios usam a DCA de {ANO - 1} por falta da de {ANO}; sem dados onde a prefeitura não declarou." if na else None)
    add_lens("dependencia_transferencias", f"Dependência de transferências ({ANO})", "🔗", "i-public-admin", "da receita corrente", "pct",
             "poverty", "bad", "stn_siconfi",
             f"Parcela das receitas correntes da prefeitura que vem de transferências (FPM, ICMS, FUNDEB, SUS…), {lab} (SICONFI).",
             ratio_lens(transf, recb, digits=3), domain=[0.5, 1.0])
    add_lens("receita_prefeitura_pc", f"Receita da prefeitura por habitante ({ANO})", "💰", "i-public-admin", "R$ por hab.", "float",
             "income", "neutral", "stn_siconfi", f"Receitas correntes líquidas da prefeitura por habitante ({lab}, SICONFI; população do mesmo ano).",
             ratio_lens(rec, pop_dca, digits=0), scale="log")
    print(f"SICONFI {lab}: {len(rc)} municípios ({na} com ano anterior), receita corrente R$ {sum(rec.values()) / 1e9:.0f} bi, "
          f"IPTU+ISS R$ {sum(propria.values()) / 1e9:.0f} bi, dependência mediana {pd.Series(dep).median():.0%}")
    NEW.append({"id": "stn_siconfi", "title": f"Finanças municipais (SICONFI, {lab})", "publisher": "Secretaria do Tesouro Nacional (SICONFI)",
                "homepage": "https://siconfi.tesouro.gov.br/", "license": "Dados públicos", "vintage": lab,
                "description": "Declaração de Contas Anuais (DCA, anexos I-C e I-D) de cada prefeitura pela API de dados abertos do SICONFI.",
                "used_for": ["Lentes de receita própria, dependência de transferências e receita por habitante"],
                "files": [fileinfo(f.name, "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca") for f in SCF]})
else:
    print("SICONFI: raw_economia/siconfi_dca*.csv ausente, pulando")


for s in NEW:
    s["description"] += f" Coleta: {WF}."
passo.gravar(NEW)
print(f"{len(lenses)} lentes novas, {len(fields)} colunas de municípios, {len(NEW)} fontes")
