"""CLI do pipeline: python -m pipeline_br {fetch,build,warehouse,check,all,list} [opções].

  fetch      baixa as fontes para raw/ (cache por sha256; --official tenta antes as APIs oficiais, edição mais nova)
  build      roda os passos de steps.py (todos, ou os nomeados) e grava web/data/
  warehouse  carrega raw/ + web/data/ no DuckDB (data/warehouse/brasilciv.duckdb) e exporta marts em Parquet
  check      verificações de qualidade (inclui contratos Pandera de web/data); sai com código 1 se houver FAIL
  dbt        carrega web/data (+ raw/, se houver) em data/warehouse/dbt.duckdb e roda o projeto dbt/ (build, docs)
  all        fetch + build + warehouse + check
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def cmd_fetch(a) -> int:
    import sources
    t0 = time.time()
    sources.fetch(a.ids or None, force=a.force, official=a.official, log=lambda m: log(m))
    log(f"fetch ok ({time.time() - t0:.1f}s)")
    return 0


def cmd_build(a) -> int:
    from steps import STEPS
    want = set(a.steps or [])
    unknown = want - {s.name for s in STEPS}
    if unknown:
        log(f"passos desconhecidos: {', '.join(sorted(unknown))}")
        return 2
    total = time.time()
    for s in STEPS:
        if want and s.name not in want:
            continue
        t0 = time.time()
        log(f"step {s.name}: {s.description}")
        r = subprocess.run([sys.executable, "-W", "ignore", str(HERE / s.script)], cwd=ROOT)
        if r.returncode:
            log(f"step {s.name} FALHOU (código {r.returncode})")
            return r.returncode
        log(f"step {s.name} ok ({time.time() - t0:.1f}s) → {', '.join(s.produces)}")
    log(f"build ok ({time.time() - total:.1f}s)")
    return 0


def cmd_warehouse(a) -> int:
    import warehouse
    t0 = time.time()
    warehouse.build(log=log, export=not a.no_export)
    log(f"warehouse ok ({time.time() - t0:.1f}s)")
    return 0


def cmd_check(a) -> int:
    import quality
    return quality.main(strict=a.strict, sem_raw=getattr(a, "sem_raw", False))


def cmd_dbt(a) -> int:
    import dbt_carga
    t0 = time.time()
    if a.acao == "docs" and dbt_carga.DB.exists():  # docs sobre o banco do último build (precisa das relações)
        brutos = dbt_carga.tem_esquema_bruto() and not a.sem_brutos
    else:
        brutos = dbt_carga.carregar(log=log, brutos=False if a.sem_brutos else None)
    if a.acao == "carga":
        return 0
    if a.acao in ("build", "tudo"):
        rc = dbt_carga.rodar_dbt(["build"], brutos, log=log)
        if rc:
            log(f"dbt build FALHOU (código {rc})")
            return rc
    if a.acao in ("docs", "tudo"):
        rc = dbt_carga.rodar_dbt(["docs", "generate"], brutos, log=log)
        if rc:
            return rc
        if a.publicar:
            dbt_carga.publicar_docs(log=log)
    log(f"dbt ok ({time.time() - t0:.1f}s)")
    return 0


def cmd_list(a) -> int:
    import sources
    from steps import STEPS
    print("fontes:")
    for s in sources.SOURCES:
        print(f"  {s.id:<18} {s.vintage}  {s.file}")
    print("passos:")
    for s in STEPS:
        print(f"  {s.name:<8} {s.script:<14} → {', '.join(s.produces)}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m pipeline_br", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("ids", nargs="*")
    f.add_argument("--force", action="store_true")
    f.add_argument("--official", action="store_true", help="tentar antes as APIs oficiais (edição mais recente)")
    b = sub.add_parser("build")
    b.add_argument("steps", nargs="*")
    w = sub.add_parser("warehouse")
    w.add_argument("--no-export", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--strict", action="store_true", help="WARN também falha")
    c.add_argument("--sem-raw", action="store_true", help="ambiente sem raw/ (CI): arquivo-fonte ausente vira NOTE")
    al = sub.add_parser("all")
    al.add_argument("--official", action="store_true")
    al.add_argument("--strict", action="store_true")
    d = sub.add_parser("dbt")
    d.add_argument("acao", nargs="?", default="build", choices=["carga", "build", "docs", "tudo"])
    d.add_argument("--sem-brutos", action="store_true", help="ignora raw/ mesmo se existir (igual à CI)")
    d.add_argument("--publicar", action="store_true", help="copia o site de docs para web/dbt/")
    sub.add_parser("list")
    a = p.parse_args(argv)
    if a.cmd == "all":
        for fn, extra in ((cmd_fetch, {"ids": [], "force": False}), (cmd_build, {"steps": []}),
                          (cmd_warehouse, {"no_export": False}), (cmd_check, {})):
            ns = argparse.Namespace(**{**vars(a), **extra})
            rc = fn(ns)
            if rc:
                return rc
        return 0
    return {"fetch": cmd_fetch, "build": cmd_build, "warehouse": cmd_warehouse, "check": cmd_check, "dbt": cmd_dbt,
            "list": cmd_list}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
