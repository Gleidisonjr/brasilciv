# Post para o LinkedIn

Anexe `docs/media/brasilciv.gif` (ou `hero.jpg`, ou um print do "Pergunte ao mapa" com os municípios acesos).
O integrador completa os números das frentes ainda em andamento.

---

**Português**

Transformei o Brasil num mapa de jogo de estratégia — e agora dá para fazer perguntas a ele. 🗺️🔎

O ponto de partida foi o usaciv, de Andrej Karpathy: os EUA desenhados como um mapa no estilo Civilization. Fiz um fork e troquei os dados americanos pelos brasileiros. Dali o projeto virou um portfólio de dados de ponta a ponta:

🔎 **Pergunte ao mapa**: um painel onde você pergunta sobre os 5.564 municípios ("10 municípios com mais bois por habitante", "renda do trabalho vs IDEB por estado", "IDEB acima do esperado para a renda") e a resposta sai em SQL, rodando no próprio navegador com DuckDB-WASM, sem servidor e sem chave paga. Os municípios da resposta acendem no mapa. Tem um modo IA opcional: você cola a sua chave de um LLM e escreve a pergunta em português; a chave nunca sai do seu navegador.

🔮 **Previsão do PIB municipal 2024–2026**: o IBGE publica o PIB dos Municípios com dois anos de atraso. Montei um nowcast com gradient boosting e validação temporal (treino só com o passado de cada ano), ancorado nas Contas Nacionais Trimestrais (+9,4% real de 2023 a 2026 para o Brasil). Resultado honesto: erro mediano de 7,3% do PIB contra 7,6% do modelo ingênuo, e 8,6% a três anos. Ganho pequeno, publicado como tal, com intervalos de 80% e a lente marcada como estimativa.

📚 **Catálogo dos dados**: 36 fontes (IBGE, MDS, DATASUS, SENATRAN, TSE, INEP, NASA, NOAA…) com edição, licença, link oficial, sha256 de cada arquivo e as 44 lentes que cada uma alimenta.

⚙️ **Atualização automática**: todo mês um workflow do GitHub Actions coleta as fontes oficiais (que só respondem de servidores fora deste ambiente), refaz os passos do pipeline que têm dados novos, roda testes de qualidade e abre um pull request.

Por baixo: Python, pandas, scikit-learn, DuckDB, PySAL, Canvas 2D sem framework e GitHub Pages.

🔗 Mapa: https://gleidisonjr.github.io/brasilciv/
💻 Código: https://github.com/Gleidisonjr/brasilciv

#CiênciaDeDados #EngenhariaDeDados #MachineLearning #DadosAbertos #DuckDB #IBGE #Python #IA

---

**English (short)**

I turned Brazil into a strategy-game map — and now you can ask it questions. 🗺️🔎

A fork of Andrej Karpathy's usaciv that grew into an end-to-end data portfolio: "Ask the map" answers questions about 5,564 municipalities with SQL running in the browser (DuckDB-WASM, no server; optional bring-your-own-key LLM mode that turns plain language into SQL) and lights up the answers on the map; a municipal GDP nowcast for 2024–2026 (gradient boosting, time-based validation, anchored to IBGE quarterly national accounts; median error 7.3% vs 7.6% for the naive baseline — a small gain, reported as such); a data catalog of 36 official sources with checksums; and a monthly GitHub Actions workflow that collects the sources, rebuilds the data and opens a pull request.

Map: https://gleidisonjr.github.io/brasilciv/ · Code: https://github.com/Gleidisonjr/brasilciv

#DataScience #DataEngineering #MachineLearning #OpenData #DuckDB #Python
