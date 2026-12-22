"""Roda os passos de pipeline_br/steps.py cujas entradas estão disponíveis (usado pelo workflow mensal de dados).

Cada passo declara, no próprio código, as pastas brutas que lê ("raw", "raw_new", "raw_coleta", "raw_<agente>"...).
Um passo roda só se todas essas pastas existirem e tiverem arquivos; os outros são pulados e o web/data/ que já
está no repositório continua valendo para eles (os passos de dados municipais acrescentam e substituem as próprias
colunas e lentes, então podem rodar sozinhos sobre o web/data/ versionado).

    python tools/build_disponivel.py            # roda
    python tools/build_disponivel.py --plano    # só mostra o que rodaria
    python tools/build_disponivel.py --sem raw_new,raw_more --plano   # simula a falta de pastas

Se um passo quebrar com o dado que acabou de chegar, as coletas novas das pastas que ele lê são desfeitas
(tools/atualiza.py guarda o anterior) e o build recomeça do primeiro passo que as usa. Sai com código != 0 se um passo
falhar mesmo com o dado anterior. Grava build-plano.md (para o corpo do pull request).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline_br"))
sys.path.insert(0, str(ROOT / "tools"))
from atualiza import desfazer  # noqa: E402
from steps import STEPS  # noqa: E402

RAW_RE = re.compile(r"""["'](raw(?:_[a-z0-9]+)?)["']""")
# passos que leem saídas de outros passos fora de web/data
EXTRA_NEEDS = {"analysis": ["analysis/data/pib_municipios_2002_2023.parquet"],
               "previsao": ["analysis/data/pib_municipios_2002_2023.parquet"]}


def needs(step) -> list[str]:
    src = (ROOT / "pipeline_br" / step.script).resolve().read_text(encoding="utf-8")
    return sorted(set(RAW_RE.findall(src)))


def available(path: str, missing: set[str]) -> bool:
    if path in missing:
        return False
    p = ROOT / path
    return p.is_file() or (p.is_dir() and any(p.iterdir()))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plano", action="store_true")
    ap.add_argument("--sem", default="", help="pastas a tratar como ausentes (separadas por vírgula)")
    a = ap.parse_args()
    missing = {s for s in a.sem.split(",") if s}
    linhas, rc, avisos = {}, 0, []
    produced = set()
    i = 0
    while i < len(STEPS):
        s = STEPS[i]
        i += 1
        req = needs(s)
        extra = EXTRA_NEEDS.get(s.name, [])
        entradas = ", ".join(req + extra) or "nenhuma"
        lack = [r for r in req if not available(r, missing)]
        lack += [e for e in extra if not available(e, missing) and not (s.name != "series" and "series" in produced)]
        if lack:
            linhas[s.name] = f"| {s.name} | {entradas} | pulado: falta {', '.join(lack)} |"
            continue
        if a.plano:
            linhas[s.name] = f"| {s.name} | {entradas} | rodaria |"
            produced.add(s.name)
            continue
        t0 = time.time()
        print(f"== {s.name}: {s.description}", flush=True)
        r = subprocess.run([sys.executable, "-W", "ignore", str(ROOT / "pipeline_br" / s.script)], cwd=ROOT)
        ok = r.returncode == 0
        linhas[s.name] = f"| {s.name} | {entradas} | {'ok' if ok else 'FALHOU'} ({time.time() - t0:.0f} s) |"
        if ok:
            produced.add(s.name)
            continue
        voltou, onde = desfazer(req, f"o dado chegou, mas o passo {s.name} do build não conseguiu lê-lo (provável mudança de formato)")
        if not voltou:
            rc = r.returncode
            break
        avisos.append(f"Passo {s.name} falhou com o dado novo; voltou ao anterior: {', '.join(voltou)}.")
        print("::warning::" + avisos[-1], flush=True)
        i = next(k for k, x in enumerate(STEPS) if set(needs(x)) & onde or x.name == s.name)
    lines = ["| passo | entradas | situação |", "|---|---|---|", *linhas.values()] + ([""] + avisos if avisos else [])
    txt = "\n".join(lines)
    print(txt)
    if not a.plano:
        (ROOT / "build-plano.md").write_text("### Passos do build\n\n" + txt + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
