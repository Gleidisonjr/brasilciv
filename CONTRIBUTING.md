# Contribuindo

Sugestões, issues e pull requests são bem-vindos.

- **Dados**: toda fonte nova precisa de publicador, licença, ano, URL e uso, registrados em `web/data/sources.json`
  (gerado por `pipeline_br/econ_br.py`) e em `docs/DADOS.md`. Dado ausente é `null`, nunca `0`.
- **Formatos**: mudanças em arquivos de `web/data/` seguem `docs/DATA_CONTRACTS.md`; atualize o contrato primeiro.
- **Pipeline**: scripts em `pipeline_br/`, reprodutíveis a partir de `raw/`. Rode `world_br.py`, `econ_br.py` e
  `infra_br.py` e confira o site localmente (`cd web && python3 -m http.server`).
- **Frontend**: ES modules sem build; textos da interface em português.
- **Crédito**: o frontend e a arte vêm do usaciv de Andrej Karpathy (MIT); mantenha o aviso de licença.
