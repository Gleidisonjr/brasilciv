"""Biblioteca comum dos passos do pipeline (pipeline_br/*_br.py)."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "data"


def fileinfo(path: Path, url: str, retrieved: str = "2026-12-21") -> dict:
    """Ficha de um arquivo bruto para o sources.json: nome, endereço de origem, data da coleta, tamanho e SHA-256
    (a "impressão digital" do conteúdo, que permite conferir que ninguém trocou o arquivo)."""
    return {"file": path.name, "url": url, "retrieved": retrieved, "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


# Boa Esperança do Norte (MT), instalado em 1º/1/2025. Tem população estimada (5.983 em 2026), empregos, finanças e
# cadastros próprios, mas não tem PIB de 2023 nem Censo 2022. Onde a fonte ainda não o separa de Sorriso e Nova Ubiratã
# (óbitos, leitos), o valor fica VAZIO: preencher com zero diria "não houve óbito", o que ninguém mediu.
MUNICIPIO_NOVO = "5101837"

# --- números de referência: cada conceito nacional sai de uma função só ---------------------------------------------
# Seções da CNAE 2.0 (IBGE/CONCLA): letra → (nome oficial, nome curto, divisões de 2 dígitos, cor, setor dos painéis).
SECOES_CNAE = {
    "A": ("Agropecuária, produção florestal, pesca e aquicultura", "Agropecuária", range(1, 4), "#7fbf3f", "agriculture"),
    "B": ("Indústrias extrativas", "Extrativa (mineração, petróleo)", range(5, 10), "#8c6d4f", "mining"),
    "C": ("Indústrias de transformação", "Indústria de transformação", range(10, 34), "#d9823b", "manufacturing"),
    "D": ("Eletricidade e gás", "Eletricidade e gás", range(35, 36), "#f2c14e", "utilities"),
    "E": ("Água, esgoto, atividades de gestão de resíduos e descontaminação", "Água, esgoto e resíduos", range(36, 40), "#5fb7b0", "utilities"),
    "F": ("Construção", "Construção", range(41, 44), "#c0573e", "construction"),
    "G": ("Comércio; reparação de veículos automotores e motocicletas", "Comércio", range(45, 48), "#4fa3e0", "retail"),
    "H": ("Transporte, armazenagem e correio", "Transporte e logística", range(49, 54), "#3d6fb6", "transportation"),
    "I": ("Alojamento e alimentação", "Alojamento e alimentação", range(55, 57), "#e07bb0", "accommodation"),
    "J": ("Informação e comunicação", "Informação e comunicação", range(58, 64), "#9a7fe0", "information"),
    "K": ("Atividades financeiras, de seguros e serviços relacionados", "Finanças e seguros", range(64, 67), "#2e9e6a", "finance"),
    "L": ("Atividades imobiliárias", "Imobiliário", range(68, 69), "#a3a3a3", "real_estate"),
    "M": ("Atividades profissionais, científicas e técnicas", "Serviços profissionais e técnicos", range(69, 76), "#6c8ebf", "professional"),
    "N": ("Atividades administrativas e serviços complementares", "Serviços administrativos", range(77, 83), "#b3a36b", "admin"),
    "O": ("Administração pública, defesa e seguridade social", "Administração pública", range(84, 85), "#b07ce0", "public_admin"),
    "P": ("Educação", "Educação", range(85, 86), "#e8a33d", "education"),
    "Q": ("Saúde humana e serviços sociais", "Saúde e assistência social", range(86, 89), "#d84f5f", "health"),
    "R": ("Artes, cultura, esporte e recreação", "Artes, cultura e lazer", range(90, 94), "#c27ad6", "arts"),
    "S": ("Outras atividades de serviços", "Outros serviços", range(94, 97), "#8fa6bd", "other"),
    "T": ("Serviços domésticos", "Serviços domésticos", range(97, 98), "#6b6b6b", "other"),
    "U": ("Organismos internacionais e outras instituições extraterritoriais", "Organismos internacionais", range(99, 100), "#555555", "other"),
}
SECAO_DA_DIVISAO = {f"{d:02d}": s for s, v in SECOES_CNAE.items() for d in v[2]}


@lru_cache(None)
def rais_oficial_2025() -> dict[str, dict[str, int]]:
    """Empregos formais em 31/12/2025 pela definição OFICIAL do MTE: {código IBGE de 6 dígitos: {setor: vínculos}}.

    Os microdados da RAIS 2025 trazem 720.825 vínculos marcados como "abandonados" (campo do eSocial). O Sumário
    Executivo do MTE não os conta: 59.970.945 vínculos. Esta função lê raw_regional2/, já sem eles, e é a única
    fonte de total de empregos de 2025 no projeto. Os 3.065 vínculos sem município ficam de fora do mapa: a soma
    dos municípios é 59.967.880.
    """
    out: dict = defaultdict(lambda: defaultdict(int))
    for p in sorted((ROOT / "raw_regional2").glob("rais_2025_*.csv")):
        for r in csv.DictReader(open(p, encoding="utf-8")):
            sec = SECAO_DA_DIVISAO.get(r["divisao"])
            out[r["municipio"]][SECOES_CNAE[sec][4] if sec else "other"] += int(r["vinculos"])
    return {k: dict(v) for k, v in out.items()}


@lru_cache(None)
def populacao_estimada() -> dict[tuple[str, int], float]:
    """População estimada pelo IBGE em 1º de julho de 2024 e 2025 (SIDRA 6579): {(código, ano): pessoas}.

    É o denominador dos valores por habitante das finanças municipais, com o mesmo ano da declaração (DCA) da
    prefeitura. Os outros indicadores por habitante usam a coluna population (estimativa de 2026)."""
    return {(r["cod"], int(r["ano"])): float(r["pop"])
            for r in csv.DictReader(open(ROOT / "raw_ia" / "populacao_2024_2025.csv")) if r["pop"]}


MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()


@lru_cache(None)
def desocupacao_brasil() -> dict:
    """Taxa de desocupação do Brasil mais recente (PNAD Contínua, trimestre móvel, SIDRA 6381), a mesma do painel
    Conjuntura. Exemplo: {"taxa": 0.051, "ano": 2026, "periodo": "ago–out/2026"}."""
    linhas = [r for r in csv.DictReader(open(ROOT / "raw_conjuntura" / "sidra_6381.csv", encoding="utf-8"))]
    cod, val = "Trimestre Móvel (Código)", "Valor"
    ult = max((r for r in linhas if r[val] not in ("", "...", "-")), key=lambda r: r[cod])
    ano, mes = int(ult[cod][:4]), int(ult[cod][4:6])
    ini = MESES[(mes - 3) % 12] + (f"/{ano - 1}" if mes < 3 else "")
    return {"taxa": round(float(ult[val]) / 100, 4), "ano": ano, "periodo": f"{ini}–{MESES[mes - 1]}/{ano}"}
