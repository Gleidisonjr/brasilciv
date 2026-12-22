# Contribuindo

Sugestões, issues e pull requests são bem-vindos.

- **Dados**: toda fonte nova precisa de publicador, licença, ano, URL e uso, registrados em `web/data/sources.json` pelo passo que a
  usa. Dado ausente é `null`, nunca `0`. Só estatística descritiva: previsão, modelo e inferência ficam fora do projeto.
- **Formatos**: mudanças em arquivos de `web/data/` seguem `docs/DATA_CONTRACTS.md`; atualize o contrato primeiro.
- **Pipeline**: um passo por tema em `pipeline_br/`, registrado em `pipeline_br/steps.py`. Rode `python -m pipeline_br build <passo>`,
  `python -m pipeline_br check` e `python -m pytest -q tests_br`.
- **Textos**: números sobre o próprio projeto vêm dos dados, entre marcadores. Depois de mudar os dados, rode
  `python tools/numeros_docs.py`.
- **Frontend**: módulos ES sem build; textos da interface em português. Teste também na largura de um celular.
- **Crédito**: a base do site e a arte vêm do usaciv de Andrej Karpathy (MIT); mantenha o aviso de licença.
