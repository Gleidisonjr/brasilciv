"""Mantém os números dos textos (.md) iguais aos dos dados publicados em web/data/.

Num .md, um número vivo fica entre dois comentários HTML, que não aparecem no GitHub:

    <!--n:lentes-->145<!--/n--> lentes de <!--n:fontes-->94<!--/n--> fontes

Este script lê web/data/, calcula cada chave e troca o que está no meio. Uso:

    python tools/numeros_docs.py            # atualiza os textos
    python tools/numeros_docs.py --checar   # só confere; sai com 1 se algum texto estiver desatualizado
    python tools/numeros_docs.py --listar   # chaves simples e valores de hoje

Chaves:
    lentes, temas, municipios, fontes, ...        ver simples()
    br:<campo>[:formato]                          campo de nation.json (ex.: br:population:mi)
    mun:<geoid>:<coluna>[:formato]                coluna de counties.json (ex.: mun:5103403:gdp:bi)
    setor:<geoid|br>:<seção CNAE>:<medida>[:formato]   regional_mun.json; medida = emp, part (parcela) ou ql
Formatos: int (padrão), dec1, dec2, dec3, pct1, pct2 (fração → %), mi, bi, tri (milhões, bilhões, trilhões), texto.
Sufixo @en na chave: separadores do inglês (5,571 e 12.3).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "data"
MARCA = re.compile(r"(<!--n:([^>]+?)-->)(.*?)(<!--/n-->)", re.S)


@lru_cache(None)
def ler(nome: str):
    return json.loads((WEB / f"{nome}.json").read_text(encoding="utf-8"))


@lru_cache(None)
def simples() -> dict[str, int]:
    lentes, mun, mundo, cidades = ler("lenses"), ler("counties"), ler("world"), ler("cities")
    recursos = ler("resources")
    energia = {t["id"] for t in recursos["types"] if t["category"] == "energy"}
    usados = {g for lente in lentes["lenses"] for g in (lente.get("groups") or [lente["group"]])}
    fora = {"geoid", "name", "state", "cbsa", "cell"}  # identificam o município ou o ligam ao mapa: não são indicadores
    return {
        "lentes": len(lentes["lenses"]),
        "temas": sum(g["id"] in usados for g in lentes["groups"]),
        "municipios": len(mun["rows"]),
        "colunas": len(mun["columns"]),
        "indicadores": sum(c not in fora for c in mun["columns"]),
        "fontes": len(ler("sources")),
        "arquivos": sum(len(s.get("files") or []) for s in ler("sources")),
        "ufs": len(mundo["states"]),
        "hexes": sum(o >= 0 for o in mundo["owner"]),
        "hexes_total": len(mundo["owner"]),
        "grade_colunas": mundo["grid"]["cols"],
        "grade_linhas": mundo["grid"]["rows"],
        "cidades": len(cidades),
        "regioes": sum(bool(c["metro"]) for c in cidades),
        "recursos": len(recursos["items"]),
        "usinas": sum(i["type"] in energia for i in recursos["items"]),
    }


@lru_cache(None)
def linhas() -> dict:
    d = ler("counties")
    return {r[0]: dict(zip(d["columns"], r)) for r in d["rows"]}


def setor(quem: str, secao: str, medida: str) -> float:
    d = ler("regional_mun")
    k, br = d["secs"].index(secao), d["nat2025"]
    loc = br if quem == "br" else d["mun"][quem][0]
    if medida == "emp":
        return loc[k]
    if medida == "total":
        return sum(loc)
    if medida == "part":
        return loc[k] / sum(loc)
    if medida == "ql":
        return (loc[k] / sum(loc)) / (br[k] / sum(br))
    raise KeyError(f"medida desconhecida: {medida}")


ESCALA = {"mi": (1e6, 1), "bi": (1e9, 1), "tri": (1e12, 2)}


def formata(v, fmt: str = "int", ingles: bool = False) -> str:
    if v is None:
        return "sem dado"
    if fmt == "texto":
        return str(v)
    if fmt in ESCALA:
        div, casas = ESCALA[fmt]
        s = f"{v / div:,.{casas}f}"
    elif fmt.startswith("pct"):
        s = f"{v * 100:,.{int(fmt[3:] or 0)}f}%"
    elif fmt.startswith("dec"):
        s = f"{v:,.{int(fmt[3:])}f}"
    elif fmt == "int":
        s = f"{round(v):,}"
    else:
        raise KeyError(f"formato desconhecido: {fmt}")
    return s if ingles else s.translate(str.maketrans(",.", ".,"))


def valor(chave: str) -> str:
    """Texto do número de uma chave. KeyError se a chave não existir."""
    chave = chave.strip()
    ingles = chave.endswith("@en")
    p = chave.removesuffix("@en").split(":")
    if p[0] == "br":
        return formata(ler("nation")["nation"][p[1]], *p[2:], ingles=ingles)
    if p[0] == "mun":
        return formata(linhas()[p[1]][p[2]], *p[3:], ingles=ingles)
    if p[0] == "setor":
        return formata(setor(*p[1:4]), *p[4:], ingles=ingles)
    return formata(simples()[p[0]], *p[1:], ingles=ingles)


def textos() -> list[Path]:
    """Os .md versionados (ou ainda não commitados) que têm marcadores, fora de pastas geradas."""
    try:
        saida = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "*.md"], cwd=ROOT, capture_output=True,
                               text=True, check=True).stdout.splitlines()
        arqs = [ROOT / a for a in saida]
    except (OSError, subprocess.CalledProcessError):  # cópia sem .git
        arqs = [*ROOT.glob("*.md"), *ROOT.glob("docs/**/*.md"), *ROOT.glob("pacote/*.md")]
    return [a for a in arqs if a.is_file() and not a.relative_to(ROOT).parts[0].startswith("raw")
            and "<!--n:" in a.read_text(encoding="utf-8")]


def atualiza(texto: str) -> tuple[str, list[tuple[str, str, str]]]:
    """(texto novo, mudanças [(chave, antes, depois)])."""
    mud = []

    def troca(m):
        novo = valor(m[2])
        if novo != m[3]:
            mud.append((m[2], m[3], novo))
        return m[1] + novo + m[4]

    return MARCA.sub(troca, texto), mud


def main(argv: list[str]) -> int:
    if "--listar" in argv:
        for k, v in simples().items():
            print(f"{k:14s} {formata(v)}")
        return 0
    checar, total = "--checar" in argv, 0
    for arq in textos():
        novo, mud = atualiza(arq.read_text(encoding="utf-8"))
        total += len(mud)
        for chave, antes, depois in mud:
            print(f"{arq.relative_to(ROOT)}: {chave}: {antes} → {depois}")
        if mud and not checar:
            arq.write_text(novo, encoding="utf-8")
    print(f"{total} número(s) {'desatualizado(s)' if checar else 'atualizado(s)'} em {len(textos())} textos")
    return 1 if checar and total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
