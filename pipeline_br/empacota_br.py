"""Empacota os dados do site para carregar mais rápido (web/data/pack/), sem mudar nenhum valor.

Por que existe (medições em docs/desempenho/README.md):
  - Na abertura, o site baixava lenses.json inteiro (10 MB, 1,25 MB com gzip) só para mostrar o terreno. Aqui as
    lentes viram um arquivo só de metadados (nome, unidade, cores, fonte: ~19 KB com gzip) e um arquivo de valores
    por grupo de lentes (Pessoas, Economia, Clima…), baixado quando uma lente do grupo é escolhida.
  - Tabelas grandes (counties.json e outras) vão em formato colunar: em vez de 5.571 linhas com 229 valores, 229
    colunas com 5.571 valores. Números parecidos ficam juntos e o gzip do GitHub Pages comprime melhor (counties:
    3,7 MB → 2,9 MB transferidos). O navegador remonta as linhas (web/js/app/pack.js), então o resto do código
    recebe exatamente o mesmo objeto de antes.
  - Os arquivos baixados sob demanda têm o hash do conteúdo no nome (counties.1a2b3c4d5e.json): o Service Worker
    (web/sw.js) guarda cada um para sempre, porque um conteúdo novo sempre vem com um nome novo. Os da abertura
    têm nome fixo e são validados pelo ETag do Pages (resposta 304 quando nada mudou).
  - Parquet foi medido e descartado: o Pages não comprime .parquet, e o arquivo ficou maior que o JSON colunar com
    gzip (counties 3,8–4,8 MB, lentes 1,4–1,7 MB), além de exigir uma biblioteca no navegador.

Os JSON originais de web/data/ continuam iguais (API, pacote Python, dbt, catálogo e quem baixa os dados usam eles).

Saída:
  web/data/pack/manifest.json         nome lógico → arquivo; grupos de lentes → arquivo de valores
  web/data/pack/<nome>.json           arquivos da abertura (nome fixo, pré-carregados pelo index.html)
  web/data/pack/<nome>.<hash>.json    os demais (sob demanda)
  web/data/pack/lentes-<grupo>.<hash>.json   {"ids": [...], "values": [[...], ...]}
  web/index.html                      bloco entre <!-- empacota:inicio --> e <!-- empacota:fim -->: preload dos
                                      arquivos da abertura e modulepreload dos módulos JS que o mapa usa

Formato de cada arquivo do pacote: {"formato": "brasilciv-colunar-1", "dados": <objeto codificado>}, em que
  {"__col__": [col0, col1, ...]}            é uma lista de listas do mesmo tamanho (linhas), guardada por coluna;
  {"__reg__": [chaves], "c": [col, ...]}    é uma lista de objetos com as mesmas chaves, na mesma ordem;
  {"__dcol__": [chaves], "c": [col, ...]}   é um objeto {chave: lista do mesmo tamanho}, guardado por coluna.
O decodificador está em web/js/app/pack.js (navegador) e em decodifica() abaixo (testes e check).

Uso: python pipeline_br/empacota_br.py [web_dir] [--limpa-html]
     --limpa-html  só esvazia o bloco do index.html (volta ao carregamento direto de web/data/*.json)
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMATO = "brasilciv-colunar-1"
MARCAS = ("__col__", "__reg__", "__dcol__")
MIN_LINHAS = 32  # listas menores ficam como estão (não compensa)
# Arquivos lidos na abertura do site (web/js/main.js): nome fixo e pré-carregados pelo index.html.
NUCLEO = ("world", "cities", "nation", "lenses", "sources", "resources", "states")
INICIO, FIM = "<!-- empacota:inicio -->", "<!-- empacota:fim -->"


# --- codificação colunar ------------------------------------------------------------------------------------------

def _mesmo_tamanho(xs) -> bool:
    n = len(xs[0])
    return n >= 2 and all(len(x) == n for x in xs)


def codifica(o):
    """Transforma tabelas (listas de linhas, listas de objetos, objetos de listas) em colunas. Sem perda."""
    if isinstance(o, dict):
        if any(m in o for m in MARCAS):
            raise ValueError(f"objeto já usa uma chave reservada {MARCAS}")
        vs = list(o.values())
        if len(o) >= MIN_LINHAS and all(isinstance(v, list) for v in vs) and _mesmo_tamanho(vs):
            return {"__dcol__": list(o.keys()), "c": [codifica(list(c)) for c in zip(*vs)]}
        return {k: codifica(v) for k, v in o.items()}
    if isinstance(o, list):
        if len(o) >= MIN_LINHAS and all(isinstance(r, list) for r in o) and _mesmo_tamanho(o):
            return {"__col__": [codifica(list(c)) for c in zip(*o)]}
        if (len(o) >= MIN_LINHAS and all(isinstance(r, dict) for r in o) and len(o[0]) >= 2
                and not any(m in o[0] for m in MARCAS)):
            ks = list(o[0].keys())
            if all(list(r.keys()) == ks for r in o):
                return {"__reg__": ks, "c": [codifica([r[k] for r in o]) for k in ks]}
        return [codifica(x) for x in o]
    return o


def decodifica(o):
    """Inverso de codifica() (o mesmo algoritmo de web/js/app/pack.js)."""
    if isinstance(o, list):
        return [decodifica(x) for x in o]
    if isinstance(o, dict):
        if "__col__" in o:
            cols = [decodifica(c) for c in o["__col__"]]
            return [list(r) for r in zip(*cols)]
        if "__reg__" in o:
            ks, cols = o["__reg__"], [decodifica(c) for c in o["c"]]
            return [dict(zip(ks, r)) for r in zip(*cols)]
        if "__dcol__" in o:
            ks, cols = o["__dcol__"], [decodifica(c) for c in o["c"]]
            return {k: list(r) for k, r in zip(ks, zip(*cols))}
        return {k: decodifica(v) for k, v in o.items()}
    return o


def _json(o) -> bytes:
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def _hash(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:10]


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", str(s).lower()).strip("-") or "outras"


# --- lentes: metadados + valores por grupo -------------------------------------------------------------------------

def separa_lentes(doc: dict) -> tuple[dict, dict[str, dict]]:
    """lenses.json → (metadados sem "values", {grupo: {"ids": [...], "values": [[...]]}})."""
    meta = {k: v for k, v in doc.items() if k != "lenses"}
    meta["lenses"] = []
    grupos: dict[str, dict] = {}
    for lens in doc.get("lenses", []):
        m = {k: v for k, v in lens.items() if k != "values"}
        if "values" in lens:
            g = grupos.setdefault(_slug(lens.get("group") or "outras"), {"ids": [], "values": []})
            g["ids"].append(lens["id"])
            g["values"].append(lens["values"])
            m["_pack"] = _slug(lens.get("group") or "outras")
        meta["lenses"].append(m)
    return meta, grupos


def junta_lentes(meta: dict, grupos: dict[str, dict]) -> dict:
    """Inverso de separa_lentes (para conferir). Devolve a mesma estrutura de lenses.json."""
    vals = {i: v for g in grupos.values() for i, v in zip(g["ids"], g["values"])}
    out = {k: v for k, v in meta.items() if k != "lenses"}
    out["lenses"] = []
    for m in meta["lenses"]:
        lens = {k: v for k, v in m.items() if k != "_pack"}
        if m["id"] in vals:
            lens["values"] = vals[m["id"]]
        out["lenses"].append(lens)
    return out


# --- index.html: preload do núcleo e modulepreload do grafo de módulos do mapa ---------------------------------------

_IMPORT = re.compile(r"""^(?:import|export)\b[^;'"]*?\bfrom\s*["'](\.{1,2}/[^"']+)["']|^import\s*["'](\.{1,2}/[^"']+)["']""", re.M)
_DYN = re.compile(r"""\bimport\(\s*["'](\.{1,2}/[^"']+)["']\s*\)""")


def grafo_modulos(web: Path, entrada: str = "js/main.js") -> list[str]:
    """Módulos importados estaticamente a partir de main.js (mais os import("…") literais do próprio main.js, que
    o mapa espera antes do 1º quadro). As extensões (a lista MODULES de js/ext/index.js, com import() dinâmico)
    carregam depois do mapa e ficam de fora; módulos de js/ext/ importados estaticamente pelo núcleo entram."""
    vistos: list[str] = []
    fila = [entrada]
    principal = (web / entrada).resolve()
    while fila:
        rel = fila.pop(0)
        if rel in vistos:
            continue
        p = (web / rel).resolve()
        if not p.is_file():
            continue
        vistos.append(rel)
        src = p.read_text(encoding="utf-8")
        deps = [a or b for a, b in _IMPORT.findall(src)]
        if p == principal:
            deps += _DYN.findall(src)
        for d in deps:
            alvo = (p.parent / d).resolve()
            try:
                r = alvo.relative_to(web.resolve()).as_posix()
            except ValueError:
                continue
            fila.append(r)
    return vistos


def bloco_html(web: Path) -> str:
    linhas = [INICIO,
              '  <meta name="brasilciv-pack" content="data/pack/manifest.json">',
              '  <link rel="preload" href="data/pack/manifest.json" as="fetch" crossorigin="anonymous">']
    linhas += [f'  <link rel="preload" href="data/pack/{n}.json" as="fetch" crossorigin="anonymous">'
               for n in NUCLEO if (web / "data" / f"{n}.json").exists()]
    linhas += [f'  <link rel="modulepreload" href="{m}">' for m in grafo_modulos(web)]
    linhas.append("  " + FIM)
    return "\n".join(linhas)


def escreve_html(web: Path, bloco: str | None) -> bool:
    idx = web / "index.html"
    html = idx.read_text(encoding="utf-8")
    vazio = f"{INICIO}\n  {FIM}"
    novo_bloco = bloco or vazio
    if INICIO in html and FIM in html:
        a, b = html.index(INICIO), html.index(FIM) + len(FIM)
        novo = html[:a] + novo_bloco + html[b:]
    else:  # primeira vez: antes do CSS
        novo = html.replace('  <link rel="stylesheet"', f"  {novo_bloco}\n  <link rel=\"stylesheet\"", 1)
    if novo != html:
        idx.write_text(novo, encoding="utf-8")
        return True
    return False


# --- passo -----------------------------------------------------------------------------------------------------------

def empacota(web: Path) -> dict:
    data = web / "data"
    pack = data / "pack"
    pack.mkdir(exist_ok=True)
    arquivos: dict[str, str] = {}
    lentes: dict[str, str] = {}
    stats = []
    escritos: set[str] = {"manifest.json"}

    def grava(nome_base: str, obj, fixo: bool) -> str:
        b = _json({"formato": FORMATO, "dados": codifica(obj)})
        nome = f"{nome_base}.json" if fixo else f"{nome_base}.{_hash(b)}.json"
        alvo = pack / nome
        if not alvo.exists() or alvo.read_bytes() != b:
            alvo.write_bytes(b)
        escritos.add(nome)
        return nome

    for p in sorted(data.glob("*.json")):
        nome = p.stem
        doc = json.loads(p.read_text(encoding="utf-8"))
        if nome == "lenses":
            meta, grupos = separa_lentes(doc)
            for g, gdoc in sorted(grupos.items()):
                lentes[g] = grava(f"lentes-{g}", gdoc, fixo=False)
            meta["_pack"] = {"formato": FORMATO, "grupos": lentes}
            arquivos[nome] = grava(nome, meta, fixo=True)
        else:
            arquivos[nome] = grava(nome, doc, fixo=nome in NUCLEO)
        stats.append((nome, p.stat().st_size))
    manifest = {"formato": "brasilciv-pack-1", "gerado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "nucleo": [n for n in NUCLEO if n in arquivos], "arquivos": arquivos, "lentes": lentes}
    (pack / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    for velho in pack.glob("*.json"):  # arquivos de versões anteriores
        if velho.name not in escritos:
            velho.unlink()
    return {"arquivos": len(arquivos), "grupos_de_lentes": len(lentes), "pack": pack}


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    web = Path(args[0]).resolve() if args else ROOT / "web"
    if "--limpa-html" in argv:
        escreve_html(web, None)
        print("empacota: bloco do index.html esvaziado (o site lê web/data/*.json direto)")
        return 0
    r = empacota(web)
    mudou = escreve_html(web, bloco_html(web))
    print(f"empacota: {r['arquivos']} arquivos e {r['grupos_de_lentes']} grupos de lentes em {r['pack']}"
          f"{' (index.html atualizado)' if mudou else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
