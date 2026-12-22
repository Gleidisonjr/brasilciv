"""Roda a medição antes × depois intercalando as versões (rodada 1 antes, rodada 1 depois, rodada 2 antes…), para que
a carga da máquina afete as duas igualmente, e grava docs/desempenho/antes.json e depois.json com as medianas.

Uso: python tools/desempenho/rodar_medicao.py <url antes> <web antes> <url depois> <web depois> [--runs 5]
(as duas URLs servidas por tools/desempenho/servidor_pages.py; ex.: uma pasta com os links antes/ e depois/)
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mede import mediana  # noqa: E402

SAIDA = HERE.parent.parent / "docs" / "desempenho"
# (nome, argumentos extras): desktop com painéis nas duas redes; celular só a abertura em 4G
CENARIOS = [("desktop", []), ("celular", ["--viewport", "390x844", "--redes", "4g_rapido", "--sem-paineis"])]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 5
    args = [a for a in args if a != str(runs)]
    versoes = {"antes": (args[0], args[1]), "depois": (args[2], args[3])}
    rodadas = {v: {} for v in versoes}
    meta = {}
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(runs):
            for v, (url, web) in versoes.items():
                for cen, extra in CENARIOS:
                    out = Path(tmp) / f"{v}-{cen}-{i}.json"
                    subprocess.run([sys.executable, str(HERE / "mede.py"), url, web, str(out), "--runs", "1",
                                    "--rotulo", v, *extra], check=True)
                    doc = json.loads(out.read_text())
                    meta[(v, cen)] = doc
                    for rede, c in doc["cenarios"].items():
                        rodadas[v].setdefault(f"{cen}_{rede}", []).extend(c["rodadas"])
                    print(time.strftime("%H:%M:%S"), v, cen, i, {k: c["rodadas"][0]["tempo_ate_mapa_ms"]
                                                                for k, c in doc["cenarios"].items()}, flush=True)
    for v in versoes:
        d = meta[(v, "desktop")]
        doc = {"rotulo": v, "data": time.strftime("%Y-%m-%d %H:%M"), "runs": runs, "metodo": d["metodo"],
               "redes": d["redes"], "servidor": "tools/desempenho/servidor_pages.py (gzip para texto, ETag, max-age=600, como o GitHub Pages)",
               "cenarios": {k: {"mediana": mediana(r), "rodadas": r} for k, r in rodadas[v].items()},
               "arquivos_data": d["arquivos_data"]}
        (SAIDA / f"{v}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    print("ok", SAIDA)


if __name__ == "__main__":
    main()
