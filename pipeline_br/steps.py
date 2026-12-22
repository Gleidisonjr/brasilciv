"""Ordem dos passos de build. Cada passo é um script em pipeline_br/ rodado como processo separado (isola memória
e imports) e declara o que produz em web/data/. Para acrescentar um passo, adicione uma linha aqui: o CLI, a CI e
o `check` passam a enxergá-lo sem outras mudanças."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    name: str
    script: str             # arquivo em pipeline_br/
    produces: tuple[str, ...]
    description: str = ""


STEPS: list[Step] = [
    Step("world", "world_br.py", ("world.json",),
         "grade hexagonal, terra/água, relevo, cobertura, municípios por hex, rios"),
    Step("newdata", "newdata_br.py", (),
         "prepara PIB 2023, população 2026, RAIS 2024 e indicadores do Censo 2022 em raw_new/ para o econ"),
    Step("econ", "econ_br.py",
         ("lenses.json", "cities.json", "resources.json", "states.json", "nation.json", "counties.json", "sources.json"),
         "municípios, cidades, estados, país, lentes, usinas e fontes"),
    Step("infra", "infra_br.py", ("infrastructure.json", "power.json", "sources.json"),
         "rodovias (SNV), ferrovias, portos (ANTAQ), aeroportos (ANAC) e energia (EPE)"),
    Step("extras", "extras_br.py", ("resources.json", "wonders.json", "lenses.json", "sources.json"),
         "lavouras (PAM), petróleo e etanol (ANP), MapBiomas e maravilhas"),
    Step("more", "more_br.py", ("lenses.json", "counties.json", "sources.json"),
         "dados recentes: IDEB 2023, SINISA 2024, frota out/2026, RAIS 2025, eleitorado 2026, idade 2025, fecundidade 2024"),
    Step("coleta", "coleta_br.py", ("lenses.json", "counties.json", "sources.json"),
         "coleta oficial via GitHub Actions: Bolsa Família 2026, pecuária e PEVS 2025, leitos (CNES)"),
    Step("ambiente", "ambiente_br.py", ("lenses.json", "counties.json", "sources.json", "territorios.json"),
         "meio ambiente via GitHub Actions: desmatamento PRODES e DETER, focos de queimadas, terras indígenas e UCs"),
    Step("social", "social_br.py", ("lenses.json", "counties.json", "sources.json"),
         "saúde e social via GitHub Actions: SIM/SINASC (mortalidade, homicídios), dengue (SINAN), banda larga (Anatel), CadÚnico"),
    Step("economia", "economia_br.py", ("lenses.json", "counties.json", "sources.json"),
         "economia recente via GitHub Actions: Novo CAGED 2026, ComexStat 2025–2026, finanças municipais (SICONFI/DCA)"),
    Step("receitas", "receitas_br.py", ("lenses.json", "counties.json", "sources.json", "receitas.json"),
         "composição da receita das prefeituras (SICONFI/DCA 2025, Anexo I-C): ISS, cota-parte do ICMS, FPM, SUS, Fundeb…"),
    Step("gasto", "gasto_br.py", ("lenses.json", "counties.json", "sources.json", "gasto.json"),
         "gasto municipal em educação e saúde (SICONFI/DCA I-E) ao lado de IDEB, mortalidade infantil e leitos; medianas e quartis por porte"),
    Step("clima", "clima_br.py", ("lenses.json", "counties.json", "sources.json", "clima_checks.json"),
         "clima e desastres via GitHub Actions: Atlas de Desastres 2013–2025, população em áreas de risco, AdaptaBrasil, chuva (CHIRPS) e temperatura (NOAA CPC) vs. normal 1991–2020"),
    Step("energia", "energia_br.py", ("lenses.json", "counties.json", "sources.json", "energia_usinas.json"),
         "energia via GitHub Actions: geração distribuída e SIGA (ANEEL), tarifas residenciais, consumo por UF (EPE), sol e vento"),
    Step("comex", "comex_br.py", ("lenses.json", "counties.json", "sources.json", "comex.json"),
         "comércio exterior via GitHub Actions: ComexStat município × país × SH4 e URF × país (2025 e 2026 acumulado)"),
    Step("moradia", "moradia_br.py", ("lenses.json", "counties.json", "sources.json", "moradia.json"),
         "moradia via GitHub Actions: domicílios e condição de ocupação (Censo 2022), déficit habitacional (FJP), FipeZAP, IVG-R e Minha Casa, Minha Vida (MCID)"),
    Step("demografia", "demografia_br.py", ("lenses.json", "counties.json", "sources.json", "demografia.json", "demografia_piramides.json"),
         "demografia observada via GitHub Actions: idade e migração (Censos 2010 e 2022), benefícios do INSS 2025"),
    Step("trabalho", "trabalho_br.py", ("lenses.json", "counties.json", "sources.json", "trabalho.json"),
         "mercado de trabalho descritivo via GitHub Actions: RAIS 2025 (salários por sexo, cor/raça, setor, escolaridade) "
         "e informalidade (PNAD Contínua)"),
    Step("agro", "agro_br.py", ("lenses.json", "counties.json", "sources.json", "agro.json"),
         "agronegócio via GitHub Actions: crédito rural (SICOR/BCB), valor da produção (PAM, PPM, PEVS), preços CEPEA/Conab, PSR e Garantia-Safra"),
    Step("regional", "regional_br.py", ("lenses.json", "counties.json", "sources.json", "regional.json", "regional_mun.json"),
         "economia regional descritiva: quociente locacional, shift-share 2015–2025 (RAIS via Actions), HHI, entropia, Gini e Theil"),
    Step("series", "../analysis/build_dataset.py", (), "série do PIB municipal 2002–2023 em analysis/data/"),
    Step("analysis", "analysis_br.py", ("lenses.json", "timeseries.json", "sources.json"),
         "linha do tempo e lentes de PIB per capita e crescimento (k-means, LISA e convergência arquivados: BRASILCIV_AVANCADO=1)"),
    # Novos passos: acrescente abaixo, na ordem de dependência.
    Step("relatorio", "relatorio_br.py", ("relatorio/MT.json", "sources.json"),
         "relatório municipal em PDF: série do PIB 2002–2023 por município e VAB por setor (SIDRA 5938; precisa de series)"),
    Step("conjuntura", "conjuntura_br.py", ("conjuntura.json", "sources.json"),
         "painel de conjuntura mensal (dados oficiais, sem projeções): Selic, IPCA, PTAX, IBC-Br/IBCR, crédito, "
         "PNAD Contínua e Novo CAGED por UF"),
    Step("temas", "temas_br.py", ("lenses.json",),
         "organiza todas as lentes por tema, com nome curto, ordem, destaque e descrição (o que é, conta, período, fonte)"),
    Step("empacota", "empacota_br.py", ("pack/manifest.json", "../index.html"),
         "pacote de carregamento rápido do site (web/data/pack/): lentes por grupo sob demanda e tabelas em colunas "
         "(mesmos valores dos JSON, menos bytes com o gzip do Pages); preload no index.html"),
    Step("api", "api_br.py", ("../api/v1/index.json", "../api/v1/brasilciv.parquet"),
         "API estática em web/api/v1/ (JSON, CSV, Parquet, OpenAPI) a partir de counties.json, lenses.json e sources.json"),
]
