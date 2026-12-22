#!/usr/bin/env bash
# Guarda e recupera os insumos do pipeline (pastas raw_*) na branch "insumos" do repositório.
#
#   bash tools/insumos.sh enviar              empacota as pastas raw_* daqui e substitui a branch inteira
#   bash tools/insumos.sh baixar              recupera as pastas raw_* que faltam (não mexe nos arquivos que já existem)
#   bash tools/insumos.sh somar <lista.json>  usado pelo workflow mensal: guarda em novos/ só as coletas que deram certo
#
# A branch tem: insumos.tar.gz.partNN (45 MB cada), SHA256SUMS, README.md e novos/<coleta>.tar.gz (edição mais recente de
# cada coleta mensal, que vale por cima das partes). Cada parte vai num commit e num push separados: um push único de
# ~270 MB é recusado. Antes de "enviar", rode "baixar" numa pasta limpa se as coletas novas não estiverem aqui: o envio
# recomeça a branch do zero e apaga novos/. Requer as pastas raw_* todas; se faltar alguma que a branch tem, ele para.
set -euo pipefail
cd "${BRASILCIV_ROOT:-$(dirname "$0")/..}"
raiz=$PWD
url=${INSUMOS_URL:-$(git remote get-url origin)}
modo=${1:-enviar}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

empurra() {  # empurra <argumentos do git push>: tenta 5 vezes (o GitHub e o proxy recusam em rajada, HTTP 429)
  local i
  for i in 1 2 3 4 5; do
    git push -q "$@" && return 0
    echo "push recusado (tentativa $i), esperando…" >&2; sleep $((i * ${INSUMOS_ESPERA:-20}))
  done
  return 1
}
autor() { git config user.name >/dev/null || { git config user.name "github-actions[bot]"; git config user.email "github-actions[bot]@users.noreply.github.com"; }; }
clona() { git clone -q --depth 1 --branch insumos --single-branch "$url" "$tmp/b"; }
confere() { (cd "$tmp/b" && sha256sum -c --quiet SHA256SUMS); }

case "$modo" in
baixar)
  clona; confere
  # do mais novo para o mais velho, sem sobrescrever: o que já está aqui vence, depois novos/, depois as partes
  for f in "$tmp"/b/novos/*.tar.gz; do [ -e "$f" ] && tar xzf "$f" --skip-old-files; done
  # "limpar": arquivos que a coleta nova substituiu por outro nome não podem voltar do pacote antigo
  : > "$tmp/fora"; cat "$tmp"/b/novos/*.fora >> "$tmp/fora" 2>/dev/null || true
  cat "$tmp"/b/insumos.tar.gz.part* | tar xz --skip-old-files --anchored --no-wildcards --exclude-from="$tmp/fora"
  echo "insumos recuperados: $(ls -d raw_*/ | tr -d / | tr '\n' ' ')"
  ;;
somar)
  lista=$(realpath "$2")
  clona; autor; mkdir -p "$tmp/b/novos"
  python3 - "$lista" "$tmp" <<'PY'
import json, pathlib, sys
lista, tmp = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
(tmp / "grupos").mkdir()
for r in json.loads(lista.read_text(encoding="utf-8")):
    if r["ok"]:
        arqs = sorted({a for a in r["novos"] + r["trocados"] if pathlib.Path(a).exists()})
        fora = sorted({a for a in r["trocados"] if not pathlib.Path(a).exists()})
        (tmp / "grupos" / r["grupo"]).write_text("\n".join(arqs) + "\n")
        fim = tmp / "b" / "novos" / (r["grupo"] + ".fora")
        fora = sorted(set(fora) | set(fim.read_text().split("\n") if fim.exists() else []) - {""} - set(arqs))
        if fora:
            fim.write_text("\n".join(fora) + "\n")
PY
  for g in "$tmp"/grupos/*; do
    [ -e "$g" ] || { echo "nenhuma coleta nova para guardar"; exit 0; }
    tar chf - --sort=name --mtime=@0 --owner=0 --group=0 -T "$g" | gzip -n > "$tmp/b/novos/$(basename "$g").tar.gz"
  done
  cd "$tmp/b"
  base=$(git rev-parse HEAD)
  if git diff --quiet && [ -z "$(git status --porcelain)" ]; then echo "nada mudou nos insumos"; exit 0; fi
  # um commit novo sem histórico, com as mesmas partes: a branch não cresce a cada mês
  git add -A && arvore=$(git write-tree)
  novo=$(git commit-tree "$arvore" -m "insumos: partes de base e coletas até $(date -u +%d/%m/%Y)")
  empurra --force-with-lease=insumos:"$base" origin "$novo:refs/heads/insumos"
  echo "insumos atualizados: $(ls novos/*.tar.gz | wc -l) coletas em novos/"
  ;;
enviar)
  if git ls-remote --exit-code -q "$url" refs/heads/insumos >/dev/null; then
    clona
    faltam=$(cat "$tmp"/b/insumos.tar.gz.part* | tar tz | cut -d/ -f1 | sort -u | while read -r d; do [ -e "$d" ] || echo "$d"; done)
    [ -z "$faltam" ] || { echo "PARADO: a branch tem pastas que não estão aqui: $faltam. Rode antes: bash tools/insumos.sh baixar"; exit 1; }
    velho=$(git -C "$tmp/b" rev-parse HEAD)
  fi
  mkdir "$tmp/n" && tar czhf - $(ls -d raw_*) | split -b 45m -d - "$tmp/n/insumos.tar.gz.part"
  cd "$tmp/n" && git init -q && git checkout -q --orphan insumos && autor
  sha256sum insumos.tar.gz.part* > SHA256SUMS
  printf '# Insumos do pipeline\n\nPastas raw_* empacotadas em %s. Recuperar: `bash tools/insumos.sh baixar` (confere o SHA256SUMS).\n' "$(date +%d/%m/%Y)" > README.md
  git add README.md SHA256SUMS && git commit -qm "insumos: lista e verificação"
  # primeiro numa branch provisória, para a boa só ser trocada quando tudo já subiu
  for p in insumos.tar.gz.part*; do
    git add "$p" && git commit -qm "insumos: $p"
    empurra -f "$url" HEAD:refs/heads/insumos-envio && echo "enviado $p"
  done
  empurra ${velho:+--force-with-lease=insumos:"$velho"} "$url" HEAD:refs/heads/insumos
  git push -q "$url" :refs/heads/insumos-envio 2>/dev/null || echo "apague depois a branch insumos-envio (o envio terminou bem)"
  echo "branch insumos atualizada com $(ls insumos.tar.gz.part* | wc -l) partes"
  ;;
*) echo "uso: $0 enviar | baixar | somar <lista.json>"; exit 2 ;;
esac
