#!/usr/bin/env bash
# Empacota os insumos montados à mão (raw_new/, raw_more/) e os publica no release "insumos" do repositório,
# de onde o workflow mensal (.github/workflows/data.yml) os baixa. Rode uma vez (e de novo quando eles mudarem):
#
#   bash tools/insumos.sh            # usa o repositório do remoto "origin"
#
# Cada pasta vira um .tar.gz próprio (os releases aceitam arquivos de até 2 GB; nada vai para o histórico do git).
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
for d in raw_new raw_more; do
  [ -d "$d" ] || { echo "falta $d/"; continue; }
  tar czhf "$tmp/insumos-$d.tar.gz" "$d"
  ls -lh "$tmp/insumos-$d.tar.gz"
done
gh release view insumos >/dev/null 2>&1 || gh release create insumos --title "Insumos do pipeline" \
  --notes "raw_new/ e raw_more/ para o workflow mensal de dados (tools/insumos.sh)."
gh release upload insumos "$tmp"/insumos-*.tar.gz --clobber
rm -rf "$tmp"
