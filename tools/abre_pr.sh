#!/usr/bin/env bash
# Último passo do workflow mensal: grava web/data num branch próprio e abre (ou atualiza) o pull request.
# Se o repositório não deixa o Actions criar pull requests, o workflow termina bem e o resumo traz o link para criar à mão.
# Com ABRIR=false (teste) não publica nada: só diz se a permissão existe.
set -euo pipefail
branch=data/atualizacao-automatica
base=${BASE:-main}
resumo=${GITHUB_STEP_SUMMARY:-/dev/stdout}
repo=$GITHUB_REPOSITORY
site=${GITHUB_SERVER_URL:-https://github.com}/$repo

if [ "${ABRIR:-true}" != "true" ]; then
  # pedido sem efeito (main → main): o GitHub nega antes se faltar permissão, ou responde que não há diferenças
  r=$(gh api -X POST "repos/$repo/pulls" -f title=teste -f head="$base" -f base="$base" 2>&1 || true)
  if grep -qi "not permitted to create" <<< "$r"; then
    echo "Teste: nada foi publicado. **O Actions não tem permissão para abrir pull request neste repositório** (ver docs/OPERACAO.md)." | tee -a "$resumo"
  else
    echo "Teste: nada foi publicado. Resposta do GitHub ao pedido de verificação: $(tr '\n' ' ' <<< "$r" | cut -c1-200)" | tee -a "$resumo"
  fi
  exit 0
fi

if [ -z "$(git status --porcelain -- web/data)" ]; then
  echo "Os dados não mudaram: não há pull request a abrir." | tee -a "$resumo"; exit 0
fi
git config user.name "github-actions[bot]"
git config user.email "github-actions[bot]@users.noreply.github.com"
git checkout -q -B "$branch"
git add -A -- web/data                   # web/data/pack está no .gitignore
if [ -n "$(git ls-files -- 'analysis/data/*.csv')" ]; then git add -u -- 'analysis/data/*.csv'; fi   # só os que já são versionados
git commit -qm "dados: atualização automática (${GITHUB_RUN_NUMBER:-local})"
git push -q -f origin "$branch"

n=$(gh pr list --repo "$repo" --head "$branch" --base "$base" --state open --json number --jq '.[0].number // empty')
if [ -n "$n" ]; then
  gh api -X PATCH "repos/$repo/pulls/$n" -F body=@pr-body.md --silent
  echo "Pull request #$n atualizado: $site/pull/$n" | tee -a "$resumo"
elif url=$(gh pr create --repo "$repo" --head "$branch" --base "$base" --title "Atualização automática dos dados" --body-file pr-body.md 2>erro-pr.txt); then
  echo "Pull request aberto: $url" | tee -a "$resumo"
else
  cat erro-pr.txt
  echo "::warning title=Falta abrir o pull request::Os dados estão no branch $branch, mas o Actions não pôde abrir o pull request. O link está no resumo."
  { echo "## Falta um clique"
    echo "Os dados novos estão prontos no branch \`$branch\`, mas o repositório não deixa o Actions abrir o pull request."
    echo "**[Criar o pull request]($site/compare/$base...$branch?expand=1)**"
    echo
    echo "Para não precisar disso no mês que vem: Settings → Actions → General → Workflow permissions → marcar"
    echo "\"Allow GitHub Actions to create and approve pull requests\"."; } >> "$resumo"
fi
# pull request aberto pelo robô não dispara os testes sozinho: dispara aqui
for w in ci.yml site.yml; do gh workflow run "$w" --repo "$repo" --ref "$branch" || echo "não disparou $w"; done
