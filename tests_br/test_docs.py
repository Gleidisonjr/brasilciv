"""Os textos têm de dizer o mesmo que os dados: falha se um número de um .md ficou velho.

Para corrigir: python tools/numeros_docs.py
"""

import math
import re
import statistics
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import numeros_docs as nd  # noqa: E402

VITRINE = ["README.md", "README.en.md", "docs/LINKEDIN.md"]
# coisas que o projeto já teve e não tem mais: não podem voltar para os textos de entrada
VELHAS = re.compile(r"nowcast|gradient boosting|k-means|\bLISA\b|5[.,]564|\b44 len|\b36 (fontes|sources)|\bWRI\b|usaciv\.zip", re.I)


@pytest.mark.parametrize("arq", nd.textos(), ids=lambda a: str(a.relative_to(ROOT)))
def test_numeros_em_dia(arq):
    _, mud = nd.atualiza(arq.read_text(encoding="utf-8"))
    assert not mud, f"rode python tools/numeros_docs.py: {mud}"


@pytest.mark.parametrize("nome", VITRINE)
def test_vitrine_sem_referencia_velha_nem_numero_solto(nome):
    t = (ROOT / nome).read_text(encoding="utf-8")
    assert "<!--n:" in t
    assert not VELHAS.findall(t)
    sem_marca = nd.MARCA.sub("", t)
    solto = re.findall(r"\d[\d.,]*\s+(?:lentes|fontes|municípios|lenses|sources|municipalities)\b", sem_marca)
    assert not solto, f"número escrito à mão, use <!--n:chave-->: {solto}"


def test_links_locais_existem():
    faltam = []
    for arq in [ROOT / n for n in VITRINE] + sorted((ROOT / "docs").glob("*.md")):
        for alvo in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", arq.read_text(encoding="utf-8")):
            if not re.match(r"[a-z]+:", alvo) and not (arq.parent / alvo).exists():
                faltam.append(f"{arq.relative_to(ROOT)} → {alvo}")
    assert not faltam


def test_formatos():
    assert nd.formata(5571) == "5.571"
    assert nd.formata(5571, ingles=True) == "5,571"
    assert nd.formata(39050753124, "bi") == "39,1"
    assert nd.formata(0.2706, "pct1") == "27,1%"
    assert nd.formata(None) == "sem dado"
    with pytest.raises(KeyError):
        nd.valor("nao_existe")


# --- exemplos do guia de estudo: cada resultado escrito no texto é refeito aqui ---------------------------------------

def test_exemplos_do_guia_de_estudo():
    guia = (ROOT / "docs" / "GUIA_DE_ESTUDO.md").read_text(encoding="utf-8")
    ln = math.log
    s = [0.6, 0.3, 0.1]
    hhi = sum(x * x for x in s)
    h = -sum(x * ln(x) for x in s)
    fila = [0.1, 0.3, 1.0]
    gini = 1 - sum((a + b) / 3 for a, b in zip(fila, [0, *fila]))
    theil = 0.25 * ln(0.25 / 0.5) + 0.75 * ln(0.75 / 0.5)
    r, ri, rs = 120 / 100 - 1, 44 / 40 - 1, 76 / 60 - 1
    estrutural = 30 * (ri - r) + 10 * (rs - r)
    diferencial = 30 * (36 / 30 - 1 - ri) + 10 * (12 / 10 - 1 - rs)
    assert 40 * r + estrutural + diferencial == pytest.approx(8)
    q = statistics.quantiles([2, 4, 6, 8, 10], n=4, method="inclusive")
    assert q == [4, 6, 8] and "1º quartil 4, mediana 6, 3º quartil 8" in guia
    assert statistics.mean([1, 2, 3, 4, 100]) == 22 and "média 22, mediana 3" in guia
    esperado = {
        "QL = 20 ÷ 3 = **{}**": (0.2 / 0.03, 2), "0,01 = **{}**": (hhi, 2), "a soma dá {};": (h, 3),
        "3,045 → **{}**": (h / ln(21), 2), "1,8 ÷ 3 = **{}**": (gini, 2), "0,304 = **{}**": (theil, 3),
        "× 100.000 = **{}** por 100 mil": (100 / 7e5 * 1e5, 1), "dá {} por 100 mil": (1 / 3000 * 1e5, 1),
        "70 ÷ 130 × 100 = **{}**": (70 / 130 * 100, 1), "| +{} |\n| Soma": (diferencial, 1), "| −{} |\n| Dif": (-estrutural, 1),
        "− 1 = **{}% ao ano**": (((650877 / 551098) ** (1 / 12) - 1) * 100, 2), "vira R$ {} em": (8297.99 * 3.851216861813521, 0),
        "39.050.753.124 ÷ 698.917 = **R$ {}**": (39050753124 / 698917, 0), "71 ÷ 260 = {}%": (71 / 260 * 100, 1),
    }
    for molde, (v, casas) in esperado.items():
        assert molde.format(nd.formata(v, f"dec{casas}")) in guia, (molde, v)


def test_shift_share_de_cuiaba_no_guia():
    """A conta do efeito diferencial da administração pública citada no guia (92 mil de 103 mil)."""
    d = nd.ler("regional_mun")
    k = d["secs"].index("O")
    v25, v15 = (v[k] for v in d["mun"]["5103403"])
    dif = v25 - v15 * d["nat2025"][k] / d["nat2015"][k]
    guia = (ROOT / "docs" / "GUIA_DE_ESTUDO.md").read_text(encoding="utf-8")
    assert f"{round(dif / 1000)} mil dos {round(nd.linhas()['5103403']['ss_diferencial'] / 1000)} mil" in guia
    assert f"de {nd.formata(v15)} para {nd.formata(v25)} vínculos" in guia
