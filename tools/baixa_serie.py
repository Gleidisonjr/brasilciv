"""Baixa a série do PIB dos Municípios 2002–2023 e o IPCA (espelhos no GitHub) para raw_analysis/.

Os nomes dos arquivos nos espelhos mudam de vez em quando; por isso o script procura cada um na árvore do repositório
(API do GitHub) por um padrão, em vez de usar um caminho fixo. Usado pelo workflow mensal (.github/workflows/data.yml).

    python tools/baixa_serie.py raw_analysis
"""
from __future__ import annotations

import os
import re
import sys
import urllib.parse
from pathlib import Path

import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "raw_analysis")
OUT.mkdir(parents=True, exist_ok=True)
H = {"Accept": "application/vnd.github+json", "User-Agent": "brasilciv"}
if os.environ.get("GH_TOKEN"):
    H["Authorization"] = f"Bearer {os.environ['GH_TOKEN']}"

ALVOS = [  # (repositório, padrão do caminho, arquivo de saída)
    ("danielnrocha/Convergencia_PIB_Municipios", r"2002.?2009.*\.xlsx?$", "pib_2002_2009.xls"),
    ("edilton-bs/analise_PIB_municipios", r"pib_municipios.*\.parquet$", "pib_2010_2023.parquet"),
    ("santannaf/ipca-sidra-go", r"ipca.*\.csv$", "ipca_sidra_1737.csv"),
]


def tree(repo):
    info = requests.get(f"https://api.github.com/repos/{repo}", headers=H, timeout=60).json()
    br = info.get("default_branch", "main")
    t = requests.get(f"https://api.github.com/repos/{repo}/git/trees/{br}?recursive=1", headers=H, timeout=60).json()
    return br, [x["path"] for x in t.get("tree", []) if x.get("type") == "blob"]


ok = True
for repo, pat, dest in ALVOS:
    try:
        br, paths = tree(repo)
        cand = sorted((p for p in paths if re.search(pat, p, re.I)), key=len)
        print(repo, "→", cand[:5])
        if not cand:
            raise RuntimeError("nenhum arquivo casa com " + pat)
        url = f"https://raw.githubusercontent.com/{repo}/{br}/{urllib.parse.quote(cand[0])}"
        r = requests.get(url, headers={"User-Agent": "brasilciv"}, timeout=600)
        r.raise_for_status()
        (OUT / dest).write_bytes(r.content)
        print(f"  {dest}: {len(r.content) / 1e6:.1f} MB de {url}")
    except Exception as e:  # noqa: BLE001
        ok = False
        print(f"  FALHOU {repo}: {e}")
sys.exit(0 if ok else 1)
