"""Reconhecimento das fontes econômicas (roda no Actions)."""
import ftplib, json, sys, requests
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta)"}
log = {}
def t(name, fn):
    try: log[name] = fn()
    except Exception as e: log[name] = "ERRO " + repr(e)[:500]
    print(name, str(log[name])[:3000], flush=True)
def caged():
    f = ftplib.FTP("ftp.mtps.gov.br", timeout=60); f.login()
    f.cwd("/pdet/microdados/NOVO CAGED")
    out = {"root": f.nlst()}
    f.cwd("2026"); out["2026"] = f.nlst()
    last = sorted(out["2026"])[-1]; f.cwd(last); out[last] = []
    f.retrlines("LIST", out[last].append)
    return out
t("caged", caged)
B = "https://balanca.economia.gov.br/balanca/bd"
def head(u, n=3000):
    r = requests.get(u, headers=UA, timeout=120, stream=True)
    s = next(r.iter_content(n)); return {"status": r.status_code, "len": r.headers.get("content-length"), "head": s.decode("latin-1")}
for u in [f"{B}/comexstat-bd/mun/EXP_2026_MUN.csv", f"{B}/comexstat-bd/mun/IMP_2026_MUN.csv", f"{B}/tabelas/UF_MUN.csv", f"{B}/tabelas/NCM_SH.csv"]:
    t(u, lambda u=u: head(u))
S = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt"
def dca(ano, anexo, ente):
    r = requests.get(f"{S}/dca", params={"an_exercicio": ano, "no_anexo": anexo, "id_ente": ente}, headers=UA, timeout=120)
    j = r.json(); return {"n": len(j.get("items", [])), "hasMore": j.get("hasMore"), "items": j.get("items", [])}
for ano in (2025, 2024):
    for an in ("DCA-Anexo I-C", "DCA-Anexo I-D"):
        def g(ano=ano, an=an):
            d = dca(ano, an, 5103403)
            (OUT / f"dca_{ano}_{an[-3:]}.json").write_text(json.dumps(d, ensure_ascii=False, indent=0))
            return d["n"], d["hasMore"]
        t(f"dca {ano} {an}", g)
def entes():
    j = requests.get(f"{S}/entes", headers=UA, timeout=120).json()
    return len(j["items"]), j["items"][:3], j.get("hasMore")
t("entes", entes)
def sidra():
    j = requests.get("https://apisidra.ibge.gov.br/values/t/5938/n1/all/v/37/p/last%202?formato=json", headers=UA, timeout=120).json()
    return j
t("sidra5938", sidra)
def cnpj():
    out = {}
    for u in ["https://arquivos.receitafederal.gov.br/dados/cnpj/dados_abertos_cnpj/", "https://arquivos.receitafederal.gov.br/cnpj/dados_abertos_cnpj/"]:
        try:
            r = requests.get(u, headers=UA, timeout=60); out[u] = (r.status_code, r.text[-1500:])
        except Exception as e: out[u] = repr(e)
    return out
t("cnpj", cnpj)
(OUT / "recon.json").write_text(json.dumps(log, ensure_ascii=False, indent=1, default=str))
