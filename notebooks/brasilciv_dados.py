"""Funções de apoio dos notebooks didáticos do brasilciv.

Tudo aqui é propositalmente simples: carregar os JSON publicados pelo site,
transformar em tabelas pandas e padronizar o visual dos gráficos.
O notebook 01 mostra o passo a passo destas funções antes de usá-las.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

# Onde os dados moram -------------------------------------------------------
# 1) no próprio repositório (pasta web/data, quando o notebook roda de dentro do clone);
# 2) no site publicado (GitHub Pages);
# 3) no GitHub "cru" (raw.githubusercontent.com), mesmo conteúdo da branch main.
LOCAL = Path(__file__).resolve().parent.parent / "web" / "data"
SITE = "https://gleidisonjr.github.io/brasilciv/data/"
GITHUB = "https://raw.githubusercontent.com/Gleidisonjr/brasilciv/main/web/data/"

# Regiões a partir do 1º dígito do código IBGE do município (padrão do IBGE)
REGIAO_POR_DIGITO = {"1": "Norte", "2": "Nordeste", "3": "Sudeste", "4": "Sul", "5": "Centro-Oeste"}
ORDEM_REGIOES = ["Norte", "Nordeste", "Sudeste", "Sul", "Centro-Oeste"]

# Paleta (skill de visualização): azul é a série principal; as regiões usam as
# 5 primeiras cores categóricas, sempre na mesma ordem.
AZUL = "#257de0"
LARANJA = "#f47230"
CINZA = "#b5b5b5"
TEXTO = "#191919"
TEXTO_2 = "#666666"
CORES_REGIAO = dict(zip(ORDEM_REGIOES, ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]))
# Rampa sequencial azul (claro -> escuro) para mapas
RAMPA_AZUL = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


def ler_json(nome: str, origem: str = "auto"):
    """Lê um arquivo de dados do brasilciv (ex.: 'counties.json').

    origem='auto' tenta a cópia local e depois a internet; 'site' ou 'github'
    forçam a leitura pela internet.
    """
    if origem in ("auto", "local"):
        caminho = LOCAL / nome
        if caminho.exists():
            return json.loads(caminho.read_text(encoding="utf-8"))
        if origem == "local":
            raise FileNotFoundError(caminho)
    bases = {"site": [SITE], "github": [GITHUB]}.get(origem, [SITE, GITHUB])
    erros = []
    for base in bases:
        try:
            with urllib.request.urlopen(base + nome, timeout=120) as resp:
                return json.load(resp)
        except Exception as e:  # noqa: BLE001 - queremos tentar a próxima origem
            erros.append(f"{base}: {e}")
    raise RuntimeError("Não consegui baixar " + nome + "\n" + "\n".join(erros))


def municipios(origem: str = "auto") -> pd.DataFrame:
    """Tabela com uma linha por município e uma coluna por campo de counties.json.

    Funciona com qualquer número de colunas: os nomes vêm do próprio arquivo,
    então colunas novas aparecem sozinhas e nenhuma é lida por posição.
    """
    dados = ler_json("counties.json", origem)
    df = pd.DataFrame(dados["rows"], columns=dados["columns"])
    formatos = {f["key"]: f.get("format") for f in dados["fields"]}
    for col in df.columns:
        if formatos.get(col) == "text" or col in ("geoid", "name", "state"):
            df[col] = df[col].astype("string")
        else:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["regiao"] = df["geoid"].str[0].map(REGIAO_POR_DIGITO)
    return df


def campos(origem: str = "auto") -> pd.DataFrame:
    """Dicionário de dados (lista 'fields' de counties.json) como tabela."""
    dados = ler_json("counties.json", origem)
    return pd.DataFrame(dados["fields"]).set_index("key")


def fontes(origem: str = "auto") -> pd.DataFrame:
    """Fontes oficiais (sources.json) como tabela."""
    return pd.DataFrame(ler_json("sources.json", origem)).set_index("id")


def media_ponderada(valores, pesos) -> float:
    """Média ponderada que ignora pares com valor ou peso faltando."""
    v = pd.Series(valores, dtype="float64")
    w = pd.Series(pesos, dtype="float64").reindex(v.index)
    ok = v.notna() & w.notna()
    if not ok.any():
        return float("nan")
    return float(np.average(v[ok], weights=w[ok]))


def estilo_graficos():
    """Visual padrão: fundo branco, sem bordas de cima/direita, grade discreta."""
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "figure.dpi": 100,
        "savefig.dpi": 100,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#cfcfcf",
        "axes.labelcolor": TEXTO_2,
        "axes.titlecolor": TEXTO,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": "#ececec",
        "grid.linewidth": 0.8,
        "xtick.color": TEXTO_2,
        "ytick.color": TEXTO_2,
        "font.size": 9.5,
        "legend.frameon": False,
    })


def fmt_br(x, casas: int = 0) -> str:
    """Formata número no padrão brasileiro (1.234,5)."""
    if pd.isna(x):
        return "–"
    s = f"{x:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_auto(x) -> str:
    """Formato de exibição das tabelas: inteiros grandes sem casas, valores pequenos com casas."""
    if pd.isna(x):
        return "–"
    a = abs(x)
    casas = 0 if a >= 1000 else 1 if a >= 10 else 3
    return fmt_br(x, casas)
