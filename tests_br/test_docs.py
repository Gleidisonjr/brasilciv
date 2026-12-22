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
