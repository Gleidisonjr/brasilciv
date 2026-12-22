"""Verificação semanal: o site no ar e os links das fontes oficiais respondem? (.github/workflows/saude.yml)

    python tools/verifica_links.py [--site https://gleidisonjr.github.io/brasilciv/] [--saida relatorio.md]

Lê web/data/sources.json (página e arquivos de cada fonte), pede cada endereço uma vez e escreve um relatório em Markdown.
Sai com código 1 só se o PRÓPRIO SITE estiver com problema. Site de governo fora do ar vira linha no relatório: é comum,
costuma voltar sozinho e não afeta o mapa, que usa a cópia já baixada. Só usa a biblioteca padrão.
"""
from __future__ import annotations

import argparse
import ftplib
import json
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept": "*/*", "Range": "bytes=0-1023"}
POR_SERVIDOR = defaultdict(lambda: threading.Semaphore(2))  # no máximo 2 pedidos ao mesmo tempo em cada servidor
ESPERA = 25


def limpa(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, quote(p.path, safe="/%:@!$&'()*+,;=~"), quote(p.query, safe="=&%:/?@!$'()*+,;~"), ""))


def pede(url: str, inteiro=False) -> tuple[str, str, bytes]:
    """(situação, detalhe, corpo). Situações: ok, recusa (responde, mas barra robôs), sumiu (404/410), fora (não respondeu)."""
    p = urlsplit(url)
    with POR_SERVIDOR[p.hostname]:
        det = ""
        for k in range(2):
            if k:
                time.sleep(5)
            try:
                if p.scheme == "ftp":
                    with ftplib.FTP(p.hostname, timeout=ESPERA, encoding="latin-1") as f:
                        f.login()
                        alvo = unquote(p.path).rstrip("/") or "/"
                        try:
                            f.cwd(alvo)
                        except ftplib.error_perm:
                            f.voidcmd("TYPE I")
                            f.size(alvo)
                    return "ok", "FTP", b""
                h = {k2: v for k2, v in UA.items() if not (inteiro and k2 == "Range")}
                with urllib.request.urlopen(urllib.request.Request(limpa(url), headers=h), timeout=ESPERA) as r:
                    return "ok", str(r.status), r.read() if inteiro else b""
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):
                    return "sumiu", f"HTTP {e.code}", b""
                if e.code == 416:  # arquivo existe, só não aceita pedaço
                    return "ok", "416", b""
                if e.code in (400, 401, 403, 405, 406, 429):  # 400: endereço de API, pede a consulta completa
                    return "recusa", f"HTTP {e.code}", b""
                det = f"HTTP {e.code}"
            except ftplib.error_perm as e:
                return "sumiu", str(e)[:80], b""
            except (urllib.error.URLError, ssl.SSLError) as e:
                motivo = getattr(e, "reason", e)
                if "CERTIFICATE" in str(motivo).upper():
                    return "recusa", "certificado do servidor incompleto", b""
                det = re.sub(r"\s+", " ", str(motivo))[:80]
            except Exception as e:  # noqa: BLE001
                det = type(e).__name__
        return "fora", det or "sem resposta", b""


def confere_site(site: str) -> list[tuple[str, str]]:
    """[(o quê, problema ou '')]: as páginas, o pacote de dados e a API publicados."""
    out = []
    paginas = sorted(p.name for p in (ROOT / "web").glob("*.html"))
    for c in [""] + [p for p in paginas if p != "index.html"] + ["js/main.js", "css/style.css", "data/pack/manifest.json", "api/v1/index.json"]:
        st, det, corpo = pede(urljoin(site, c), inteiro=True)
        prob = "" if st == "ok" and len(corpo) > 100 else (det if st != "ok" else "resposta vazia")
        if not prob and c.endswith("manifest.json"):
            m = json.loads(corpo)
            for f in [*m["arquivos"].values(), *m["lentes"].values()]:
                s2, d2, _ = pede(urljoin(site, "data/pack/" + f))
                if s2 != "ok":
                    prob = f"{f}: {d2}"
                    break
        out.append((c or "página inicial", prob))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="https://gleidisonjr.github.io/brasilciv/")
    ap.add_argument("--saida", default="")
    a = ap.parse_args()
    site = confere_site(a.site)
    ruim = [x for x in site if x[1]]
    fontes = json.loads((ROOT / "web/data/sources.json").read_text(encoding="utf-8"))
    usos: dict[str, set] = defaultdict(set)
    fora_da_conta = 0
    for s in fontes:
        for u in [s.get("homepage"), *(f.get("url") for f in s.get("files", []))]:
            # um campo pode trazer mais de um endereço ("a; b", "a | b") ou uma observação entre parênteses
            for x in re.split(r"\s*[|;,]\s+|\s+\(", str(u or "")):
                if not re.match(r"(https?|ftp)://", x):
                    continue
                if "<" in x or "{" in x:
                    fora_da_conta += 1  # endereço com lacuna, só para explicar a consulta
                else:
                    usos[x.rstrip(".,)")].add(s["title"])
    with ThreadPoolExecutor(24) as ex:
        res = dict(zip(usos, ex.map(lambda u: pede(u)[:2], usos)))
    por = defaultdict(list)
    for u, (st, det) in res.items():
        por[st].append((u, det))
    L = ["# Verificação semanal", "",
         f"**Site:** {'tudo no ar' if not ruim else 'COM PROBLEMA'} ({a.site})", ""]
    L += [f"- {o}: {p}" for o, p in ruim] + ([""] if ruim else [])
    L += [f"**Links das fontes oficiais:** {len(por['ok'])} de {len(res)} responderam normalmente.", ""]
    textos = {"sumiu": ("Página ou arquivo não existe mais", "Vale trocar o endereço na fonte (o órgão mudou o arquivo de lugar)."),
              "fora": ("Não responderam hoje", "Comum em sites do governo, que às vezes barram acessos de fora do Brasil. Só preocupa se repetir por várias semanas."),
              "recusa": ("Respondem, mas não a uma verificação automática", "Normal: abrem no navegador, ou são endereços de API que pedem a consulta completa.")}
    for st, (tit, exp) in textos.items():
        if por[st]:
            L += [f"<details{' open' if st == 'sumiu' else ''}><summary><b>{tit}: {len(por[st])}</b></summary>", "", exp, "",
                  "| Fonte | Endereço | Resposta |", "|---|---|---|"]
            L += [f"| {sorted(usos[u])[0][:70].replace('|', '/')} | {u[:160].replace('|', '%7C')} | {d.replace('|', '/')} |" for u, d in sorted(por[st])]
            L += ["", "</details>", ""]
    txt = "\n".join(L)
    print(txt)
    if a.saida:
        Path(a.saida).write_text(txt + "\n", encoding="utf-8")
    for o, p in ruim:
        print(f"::error title=Site com problema::{o}: {p}")
    return 1 if ruim else 0


if __name__ == "__main__":
    sys.exit(main())
