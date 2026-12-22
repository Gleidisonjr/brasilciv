# Operação: como os dados e o site se mantêm atualizados

Guia para o dono do projeto. Tudo acontece na aba **Actions** do GitHub, sem precisar instalar nada.

## O que roda sozinho

| Rotina | Quando | O que faz | Arquivo |
|---|---|---|---|
| **data** | Dia 3 de cada mês | Baixa os dados novos e abre um pull request | `.github/workflows/data.yml` |
| **saude** | Toda segunda-feira | Confere se o site e os links das fontes respondem | `.github/workflows/saude.yml` |
| **site** | A cada mudança no código | Abre o site num navegador e testa lentes, botões, busca e links | `.github/workflows/site.yml` |
| **ci** | A cada pull request e na `main` | Confere a qualidade dos dados e roda os testes | `.github/workflows/ci.yml` |
| **Publicar no GitHub Pages** | A cada mudança na `main` | Coloca o site no ar | `.github/workflows/pages.yml` |

O site só muda quando você aceita (merge) um pull request. A rotina mensal nunca publica por conta própria.

## A atualização mensal

1. **Planejar.** Lê `tools/coletas.toml`, a lista de tudo que se baixa, e escolhe o que roda no mês. Emprego, inflação,
   exportações e queimadas são mensais. Dados que saem uma vez por ano (RAIS, contas das prefeituras, PIB municipal)
   rodam só no mês marcado na lista.
2. **Coletar.** Cada fonte roda num computador separado do GitHub, com limite de tempo próprio. Se uma falha, as outras seguem.
3. **Conferir.** Um arquivo novo só entra se tiver as mesmas colunas e um número de linhas parecido com o anterior.
   Isso evita trocar um dado bom por um download cortado.
4. **Montar.** Junta o que chegou com o que já estava guardado, refaz `web/data` e roda a verificação de qualidade e os testes.
   Se um passo quebrar por causa de um dado novo, aquele dado é descartado e o anterior volta.
5. **Abrir o pull request.** O texto diz o que foi atualizado e o que ficou como estava.

### O que você faz

1. Abra o pull request "Atualização automática dos dados".
2. Leia a tabela **Não atualizadas desta vez**. Ter algumas linhas ali é normal: sites do governo saem do ar.
3. Veja se **ci** e **site** estão verdes no fim da página.
4. Clique em **Merge**. O site é publicado em poucos minutos.

Se ficar em dúvida, não aceite. Nada muda no site, e no mês seguinte a rotina atualiza o mesmo pull request.

### Ligar uma vez: permissão para abrir pull request

Em **Settings → Actions → General → Workflow permissions**, marque **Allow GitHub Actions to create and approve pull
requests** e salve. Sem isso a rotina funciona igual, mas o resumo da execução traz um link "Criar o pull request" para
você clicar.

### Rodar quando quiser

**Actions → data → Run workflow**. No campo de coletas, escreva:

| Valor | O que faz |
|---|---|
| `do-mes` | O mesmo que a rotina automática faria hoje |
| `mensal` | Só as mensais |
| `tudo` | Todas, inclusive as anuais (várias horas) |
| `dengue, comex` | Só as que você citar (os nomes estão em `tools/coletas.toml`) |
| `nenhuma` | Não baixa nada, só refaz os dados com o que está guardado |

Desligue **Guardar as coletas e abrir o pull request** para só testar.

## Quando algo dá errado

| O que você vê | O que significa | O que fazer |
|---|---|---|
| Uma coleta em "Não atualizadas desta vez" | O site do órgão não respondeu ou demorou demais | Nada. Se repetir por três meses, peça para revisar o script dela |
| "mudou de formato (faltam as colunas…)" | O órgão mudou o arquivo | O script em `tools/` precisa de ajuste. O dado antigo continua no site |
| "veio com N linhas; o anterior tem M" | Download cortado, ou o órgão ainda não publicou tudo | Rode de novo só essa coleta dias depois |
| Execução vermelha em **Refazer web/data** | Um passo falhou mesmo com o dado antigo | É erro no código. Abra a execução e leia o fim do passo vermelho |
| Execução vermelha em **Qualidade** ou **Testes** | Um número saiu do intervalo esperado | Não há pull request, e o site continua igual. Procure a linha com `FAIL` |
| **saude** vermelha | O próprio site está com problema | Rode de novo **Publicar no GitHub Pages**. Se continuar, veja o erro no resumo |
| **site** vermelho num pull request | A mudança quebrou algo na tela | Não aceite. As imagens da falha estão em **Artifacts**, no fim da página da execução |
| A rotina mensal parou de rodar | O GitHub desliga agendamentos após 60 dias sem mudança no repositório | Actions → data → **Enable workflow** |

## Onde os dados brutos ficam guardados

Na branch **insumos** do repositório: seis partes compactadas com tudo que já foi baixado (`insumos.tar.gz.part00` a
`part05`) e a pasta `novos/`, com a edição mais recente de cada coleta. A rotina mensal atualiza só `novos/`, e só depois
que os testes passam. Não apague essa branch: sem ela não dá para refazer os dados.

No seu computador:

```bash
bash tools/insumos.sh baixar   # recupera as pastas raw_*
bash tools/insumos.sh enviar   # guarda de novo tudo que está nas pastas raw_* (substitui a branch)
```

Use `enviar` só depois de trocar um arquivo à mão, como a edição nova das rodovias (o servidor do DNIT não responde
fora do Brasil, então essa não é automática). Rode `baixar` antes, para não perder o que a rotina mensal guardou.

## Virada do ano

Os scripts de coleta pedem os anos de 2025 e 2026, que estão escritos no código. Em 2027 eles continuam funcionando, mas
não buscam o ano novo. O pull request avisa quando isso acontecer. Para atualizar:

1. Troque os anos nos scripts `tools/coleta_*.py` que têm ano fixo (procure por `2026`) e nos passos de `pipeline_br/`
   que leem esses arquivos.
2. Troque `ano_base` e os nomes de arquivo com ano em `tools/coletas.toml`.
3. Rode **data** com as coletas alteradas e a opção de pull request desligada. Confira o resumo antes de valer.

Faça isso por volta de março: antes disso, quase nenhum órgão publicou o ano novo.
