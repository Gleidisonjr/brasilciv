#!/usr/bin/env bash
# Empacota as pastas raw_* (insumos do pipeline) e as grava na branch "insumos" do repositório, em partes de 45 MB,
# de onde o workflow mensal (.github/workflows/data.yml) as baixa. Rode de novo quando elas mudarem.
set -euo pipefail
cd "$(dirname "$0")/.."
url=$(git remote get-url origin)
tmp=$(mktemp -d)
tar czhf - raw_* | split -b 45m -d - "$tmp/insumos.tar.gz.part"
cd "$tmp" && git init -q && git checkout -q --orphan insumos
printf '# Insumos do pipeline\n\nRestaurar: cat insumos.tar.gz.part* | tar xz\n' > README.md
git add . && git commit -qm "insumos do pipeline (raw_*)" && git push -f "$url" insumos
rm -rf "$tmp"
