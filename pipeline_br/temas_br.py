"""Passo final das lentes: organiza todas elas por tema, com nome curto e descrição no mesmo formato.

Cada passo anterior calcula os valores das suas lentes e as deixa em lenses.json com um grupo provisório. Aqui, e só
aqui, se decide como a pessoa que usa o site encontra e entende cada uma: tema, ordem, nome e descrição.

A descrição responde sempre às mesmas quatro perguntas, nesta ordem:
  1. o que é          (frase simples, sem jargão)
  2. "Conta:"         o que se divide pelo quê
  3. "Período:"       o ano ou os meses do dado
  4. "Fonte:"         quem publica

Para acrescentar uma lente: calcule-a no seu passo e inclua uma linha em TEMAS. O passo falha se faltar texto para
alguma lente, para nenhuma ir ao ar sem explicação. Nenhum valor é alterado aqui.
"""

from __future__ import annotations

import json
import re

import comum

WEB = comum.WEB

# id do tema → (nome, ícone, o que tem dentro)
GRUPOS = {
    "economia": ("Economia", "y-gold", "PIB, setores e especialização de cada lugar"),
    "trabalho": ("Trabalho e renda", "i-management", "Emprego, desemprego, salários e informalidade"),
    "financas": ("Contas das prefeituras", "i-public_admin", "De onde vem o dinheiro das prefeituras"),
    "agro": ("Agropecuária", "l-farmland", "Produção, rebanho, crédito e seguro rural"),
    "comercio": ("Comércio exterior", "t-trade", "Exportações: quanto, o quê e para onde"),
    "populacao": ("População", "l-people", "Quantos somos, idade, nascimentos e migração"),
    "social": ("Proteção social e segurança", "g-people", "Desenvolvimento humano, benefícios e mortes violentas"),
    "saude": ("Saúde", "i-health", "Mortalidade, leitos, dengue e gasto com saúde"),
    "educacao": ("Educação", "l-bachelors", "Aprendizagem, ensino superior e gasto com educação"),
    "moradia": ("Moradia e serviços", "l-home", "Casas, saneamento, internet e veículos"),
    "ambiente": ("Meio ambiente", "l-forest", "Desmatamento, queimadas e áreas protegidas"),
    "clima": ("Clima e desastres", "g-hazards", "Chuva, temperatura, desastres e áreas de risco"),
    "energia": ("Energia", "i-utilities", "Conta de luz, consumo, sol e vento"),
    "territorio": ("Território", "g-land", "O que cobre o chão: vegetação, lavoura e cidade"),
}

# Órgão que publica o dado, por id de fonte (o sources.json traz o título completo e o caminho até o arquivo).
FONTE = {
    "adaptabrasil": "AdaptaBrasil, MCTI", "anatel_banda_larga": "Anatel", "aneel_gd": "ANEEL", "aneel_tarifas": "ANEEL",
    "bcb_sicor": "Banco Central, SICOR", "casacivil_suscetiveis": "Casa Civil", "chirps": "CHIRPS v3.0, Universidade da Califórnia",
    "cnes_leitos": "Ministério da Saúde, CNES", "epe_consumo": "EPE", "fjp_deficit": "Fundação João Pinheiro",
    "fjp_deficit_2010": "Fundação João Pinheiro", "funai_ti": "FUNAI", "gwa_vento": "Global Wind Atlas 3",
    "ibge_censo2022": "IBGE, Censo 2022", "ibge_censo2022_domicilios": "IBGE, Censo 2022", "ibge_censo2022_idade": "IBGE, Censos",
    "ibge_censo2022_migracao": "IBGE, Censo 2022", "ibge_censo2022_previdencia": "IBGE, Censo 2022",
    "ibge_pevs": "IBGE, PEVS", "ibge_pib": "IBGE, PIB dos Municípios", "ibge_pib_serie": "IBGE, PIB dos Municípios",
    "ibge_pnadc_informalidade": "IBGE, PNAD Contínua", "ibge_pop_idade": "IBGE, população por idade", "ibge_ppm": "IBGE, PPM",
    "ibge_risco": "IBGE e Cemaden", "ibge_vpa": "IBGE, PAM, PPM e PEVS", "inep_ideb": "INEP",
    "inpe_atlas_solar": "INPE, Atlas de Energia Solar", "inpe_deter": "INPE, DETER", "inpe_prodes": "INPE, PRODES",
    "inpe_queimadas": "INPE, Programa Queimadas", "ipea_idhm": "PNUD, Ipea e FJP", "koppen": "Beck et al. (2018)",
    "mapa_psr": "Ministério da Agricultura, SISSER", "mapbiomas": "MapBiomas, coleção 10.1", "mcid_mcmv_subsidiado": "Ministério das Cidades",
    "mdic_comexstat": "MDIC, ComexStat", "mdic_comexstat_destinos": "MDIC, ComexStat", "mds_bolsa_familia": "Ministério do Desenvolvimento Social",
    "mds_cadunico": "Ministério do Desenvolvimento Social", "midr_atlas": "MIDR, Atlas de Desastres", "mma_cnuc": "Ministério do Meio Ambiente, CNUC",
    "modis_igbp": "NASA, MODIS", "mps_inss_municipios": "Ministério da Previdência Social", "mte_caged": "MTE, Novo CAGED",
    "mte_rais_microdados": "MTE, RAIS", "noaa_cpc": "NOAA", "rais_2025": "MTE, RAIS 2025", "rais_2025_micro": "MTE, RAIS 2025",
    "senatran_frota": "SENATRAN", "sim_obitos": "Ministério da Saúde, SIM e SINASC", "sinan_dengue": "Ministério da Saúde, SINAN",
    "sinasc_2024": "Ministério da Saúde, SINASC, e IBGE", "sinisa_2025": "Ministério das Cidades, SINISA", "stn_siconfi": "Tesouro Nacional, SICONFI",
    "stn_siconfi_funcao": "Tesouro Nacional, SICONFI", "stn_siconfi_receitas": "Tesouro Nacional, SICONFI",
}

D = True  # destaque: as lentes que o tema mostra primeiro
QL = ("{o} Conta: quociente locacional (QL), a fatia do setor no emprego do município dividida pela fatia dele no emprego "
      "do Brasil. QL 1 = mesmo peso que no país; 2 = o dobro; 0 = nenhum emprego formal no setor.")
IDX = " Conta: índice de 0 a 1 do AdaptaBrasil, que combina ameaça, exposição e vulnerabilidade; reproduzido como publicado."
CHUVA = ("Se choveu mais ou menos que o costume. 100 = igual ao normal; abaixo, mais seco; acima, mais chuvoso. Conta: chuva "
         "acumulada ÷ média dos mesmos meses de 1991 a 2020, × 100.")
TEMP = ("Quantos graus o período ficou acima ou abaixo do costume. Conta: temperatura média (máxima + mínima, ÷ 2) menos a "
        "média dos mesmos meses de 1991 a 2020.")
DES = "Quantas vezes o município registrou {o} na Defesa Civil. Conta: soma dos registros; no hex, média ponderada pela área."
MODIS = " Conta: pontos do hex classificados assim na imagem de satélite ÷ pontos do hex."
MB = " Conta: área dessa cobertura ÷ área dos municípios do hex, por imagens de satélite."
DOM = " Conta: domicílios nessa condição ÷ domicílios ocupados."
MCMV = " Conta: unidades ÷ domicílios ocupados no Censo 2022, × 1.000. MCMV = Minha Casa, Minha Vida."

# tema → [(id da lente, nome curto, descrição sem período nem fonte, período ou None, destaque)]
# Período None = usa o que o passo de origem pôs entre parênteses no fim do nome (muda sozinho quando o dado muda).
# A ordem da lista é a ordem no site.
TEMAS: dict[str, list[tuple]] = {
    "economia": [
        ("income", "PIB per capita", "Quanto a economia do lugar produz por morador. Não é a renda das pessoas: cidades com refinaria, mina ou usina aparecem muito acima do que os moradores ganham. Conta: PIB em reais de 2023, sem correção pela inflação ÷ população do Censo 2022, como faz o IBGE. Brasil: R$ 53.887.", "2023", D),
        ("growth_pibpc", "Crescimento do PIB per capita", "Quanto a produção por morador cresceu por ano, já descontada a inflação. Conta: taxa média anual do PIB per capita em reais de 2025 (IPCA). Veja cada ano na Linha do tempo.", "2002–2023", D),
        ("perfil", "Perfil econômico", "O setor em que o lugar é mais especializado: agropecuário, industrial, serviços ou setor público. Conta: fatia de cada setor na economia do município ÷ fatia do setor no Brasil; vale o maior resultado. O hex mostra o perfil do município de maior PIB.", "2021", D),
        ("agro_share", "Peso da agropecuária", "Quanto da economia local vem do campo. Conta: valor adicionado da agropecuária ÷ valor adicionado total. Valor adicionado é o que cada setor produz, menos o que gastou com insumos.", "2021", False),
        ("industry_share", "Peso da indústria", "Quanto da economia local vem da indústria, incluindo construção, mineração e energia. Conta: valor adicionado da indústria ÷ valor adicionado total.", "2021", False),
        ("services_share", "Peso dos serviços", "Quanto da economia local vem de comércio e serviços privados. Conta: valor adicionado dos serviços, sem o setor público ÷ valor adicionado total.", "2021", False),
        ("government_share", "Peso do setor público", "Quanto da economia local vem de governo, escolas e hospitais públicos. Conta: valor adicionado da administração pública ÷ valor adicionado total.", "2021", False),
        ("especializacao_ql_2025", "Setor em que se destaca", "O setor que mais diferencia o emprego do lugar em relação ao Brasil. Conta: maior quociente locacional (QL), que é a fatia do setor no emprego do município ÷ a fatia dele no emprego do Brasil. Só setores com QL acima de 1 e ao menos 50 empregos, sem administração pública. O hex mostra o município que ocupa a maior parte dele.", "2025", False),
        ("ql_max_2025", "Grau de especialização", QL.format(o="Quanto o principal setor do lugar pesa a mais do que pesa no Brasil."), "2025", False),
        ("ql_agro_2025", "Especialização em agropecuária", QL.format(o="Se o emprego formal no campo pesa mais ou menos aqui do que no Brasil."), "2025", False),
        ("ql_industria_2025", "Especialização em indústria", QL.format(o="Se o emprego em fábricas pesa mais ou menos aqui do que no Brasil."), "2025", False),
        ("ql_extrativa_2025", "Especialização em mineração e petróleo", QL.format(o="Se o emprego em minas e petróleo pesa mais ou menos aqui do que no Brasil."), "2025", False),
        ("entropia_emprego_2025", "Diversidade do emprego", "Se o emprego está espalhado por muitos setores ou preso a poucos. 1 = repartido por igual entre os 21 setores; 0 = um setor só. Conta: entropia de Shannon das fatias de cada setor ÷ o máximo possível, ln(21).", "2025", False),
        ("hhi_emprego_2025", "Concentração do emprego", "O contrário da diversidade: quanto o emprego depende de poucos setores. Perto de 0,05 = bem repartido; 1 = tudo num setor. Conta: índice Herfindahl-Hirschman (HHI), a soma dos quadrados das fatias dos 21 setores.", "2025", False),
        ("ss_estrutural_2015_2025", "Emprego: efeito dos setores", "Quanto o emprego cresceu a mais (ou a menos) porque o lugar já tinha setores que avançaram (ou recuaram) no Brasil. Conta: parte estrutural do shift-share; emprego de 2015 em cada setor × (crescimento do setor no Brasil − crescimento total do Brasil), em % do emprego de 2015.", "2015–2025", False),
        ("ss_diferencial_2015_2025", "Emprego: efeito local", "Quanto os setores do lugar cresceram acima (ou abaixo) dos mesmos setores no Brasil. Conta: parte diferencial do shift-share; emprego de 2015 em cada setor × (crescimento do setor no município − crescimento do setor no Brasil), em % do emprego de 2015.", "2015–2025", False),
    ],
    "trabalho": [
        ("unemployment", "Desemprego", "De cada 100 pessoas que trabalham ou procuram trabalho, quantas estão sem trabalho. Conta: desocupados de 14 anos ou mais ÷ força de trabalho. Só o Censo tem o dado por município; a taxa mensal do Brasil, na barra do topo, é da PNAD Contínua.", "2022", D),
        ("empregos_hab_2025", "Empregos formais por habitante", "Quantos empregos com carteira ou de servidor existem para cada 100 moradores, onde fica a empresa. Conta: vínculos ativos no fim do ano, pela contagem oficial do MTE ÷ população, × 100.", "2025", D),
        ("work_income", "Renda do trabalho", "Quanto as pessoas ocupadas ganham por mês, em média, com ou sem carteira. Conta: soma dos rendimentos de todos os trabalhos ÷ ocupados com rendimento, em reais da época.", "2022", D),
        ("caged_saldo_2026", "Saldo de empregos", "Se o lugar abriu ou fechou vagas com carteira. Conta: admissões − desligamentos ÷ população, × 1.000.", None, False),
        ("ss_variacao_2015_2025", "Variação do emprego formal", "Quanto o número de empregos formais mudou em dez anos. Conta: (vínculos em 2025 − vínculos em 2015) ÷ vínculos em 2015.", "2015–2025", False),
        ("rais_rem_mediana_2025", "Salário mediano formal", "O salário do meio: metade dos empregos formais paga menos que isso. Conta: mediana da remuneração de dezembro; o hex mostra o município que ocupa a maior parte dele.", "2025", False),
        ("rais_rem_media_2025", "Salário médio formal", "Quanto paga, em média, um emprego formal. Salários muito altos puxam a média para cima; veja também a mediana. Conta: soma das remunerações de dezembro ÷ vínculos com remuneração.", "2025", False),
        ("pnad_informalidade_uf", "Informalidade", "De cada 100 ocupados, quantos trabalham sem carteira, sem CNPJ ou ajudando a família sem salário. Conta: ocupados informais ÷ ocupados. O dado é do estado: todos os hexes dele têm o mesmo valor.", None, False),
        ("censo_nao_contrib_prev", "Ocupados sem previdência", "De cada 100 ocupados, quantos não contribuem para a previdência no trabalho principal. É parecido com a informalidade, mas não igual. Conta: ocupados que não contribuem ÷ ocupados.", "2022", False),
        ("rais_part_feminina", "Mulheres no emprego formal", "Que parte dos empregos formais é ocupada por mulheres. Conta: vínculos de mulheres ÷ vínculos.", "2025", False),
        ("rais_razao_mulheres_homens", "Salário: mulheres ÷ homens", "Quanto as mulheres ganham em relação aos homens no emprego formal. 1,00 = igual; 0,80 = 20% menos. É a diferença bruta: mistura setor, escolaridade, jornada e cargo. Conta: remuneração média das mulheres ÷ a dos homens.", "2025", False),
        ("rais_razao_negros_brancos", "Salário: negros ÷ brancos", "Quanto pretos e pardos ganham em relação a brancos no emprego formal. 1,00 = igual. É a diferença bruta, sem separar setor, escolaridade ou cargo. Conta: remuneração média de pretos e pardos ÷ a de brancos.", "2025", False),
        ("rais_pct_superior", "Empregos com nível superior", "Que parte dos empregos formais é ocupada por quem terminou a faculdade. Conta: vínculos com superior completo ou pós ÷ vínculos com escolaridade informada.", "2025", False),
    ],
    "financas": [
        ("receita_prefeitura_pc", "Receita da prefeitura por habitante", "Quanto a prefeitura tem por morador para gastar no ano. Conta: receitas correntes, já sem as deduções do Fundeb ÷ população do mesmo ano.", None, D),
        ("dependencia_transferencias", "Dependência de repasses", "Quanto do dinheiro da prefeitura vem da União e do estado, e não de impostos próprios. Conta: transferências correntes ÷ receitas correntes brutas.", None, D),
        ("receita_propria_pc", "Impostos próprios por habitante", "Quanto a prefeitura arrecada sozinha por morador. Conta: IPTU, ISS, ITBI, imposto de renda retido e taxas ÷ população do mesmo ano.", None, D),
        ("iptu_iss_pc", "IPTU e ISS por habitante", "Os dois maiores impostos municipais: sobre imóveis e sobre serviços. Conta: arrecadação de IPTU e ISS ÷ população do mesmo ano.", None, False),
        ("receita_fpm_pct", "Peso do FPM", "Quanto da receita vem do Fundo de Participação dos Municípios, a parte do imposto de renda e do IPI que a União divide com as prefeituras. Conta: FPM ÷ receita corrente.", None, False),
        ("receita_icms_pct", "Peso do ICMS", "Quanto da receita vem da parte do ICMS que o estado repassa ao município. O ICMS acaba em 2033, com a reforma tributária. Conta: cota-parte do ICMS ÷ receita corrente.", None, False),
        ("receita_iss_pct", "Peso do ISS", "Quanto da receita vem do imposto municipal sobre serviços, que acaba em 2033 com a reforma tributária. Conta: ISS ÷ receita corrente.", None, False),
        ("receita_iss_icms_pct", "Peso de ISS e ICMS somados", "Quanto da receita vem dos dois impostos que o novo IBS vai substituir. Mostra a situação atual, não o efeito da reforma. Conta: (ISS + cota-parte do ICMS) ÷ receita corrente.", None, False),
    ],
    "agro": [
        ("vpa_km2_2025", "Valor da produção agropecuária", "Quanto o campo produz em cada km². Conta: valor de lavouras, leite, ovos, peixes, madeira e extração vegetal ÷ área do município.", None, D),
        ("bois_km2_2025", "Gado bovino", "Quantos bois e vacas há em cada km². Conta: cabeças ÷ área do município.", None, D),
        ("credito_rural_ha_2025", "Crédito rural por hectare", "Quanto os produtores tomaram emprestado para cada hectare usado. Conta: crédito rural contratado ÷ área de lavouras mais pastagem.", None, D),
        ("vpa_pib_2023", "Produção do campo ÷ PIB", "O tamanho da produção do campo perto da economia do lugar. Pode passar de 100%, porque a produção inclui os insumos e o PIB não. Conta: valor da produção agropecuária ÷ PIB do mesmo ano.", None, False),
        ("agriculture_mb", "Área de lavoura", "Que parte do chão é lavoura ou floresta plantada." + MB, "2024", False),
        ("pasture_mb", "Área de pasto", "Que parte do chão é pastagem." + MB, "2024", False),
        ("bois_hab_2025", "Bois por habitante", "Quantos bois há para cada morador. No Brasil, cerca de um. Conta: cabeças ÷ população.", None, False),
        ("pronaf_pct_2025", "Crédito da agricultura familiar", "Que parte do crédito rural foi para a agricultura familiar. Conta: contratos do Pronaf ÷ crédito rural total.", None, False),
        ("psr_area_pct_2025", "Seguro rural", "Quanto da lavoura tem seguro pago em parte pelo governo federal. Pode passar de 100%: a mesma terra pode ter duas safras seguradas no ano. Conta: área segurada pelo PSR ÷ área de lavouras.", None, False),
        ("silvicultura_km2_2025", "Florestas plantadas", "Quanto rendem eucalipto, pinus e outras árvores plantadas. Conta: valor da silvicultura ÷ área do município.", None, False),
        ("extrativismo_km2_2025", "Extração vegetal", "Quanto rende o que se colhe da mata: açaí, castanha, babaçu, erva-mate. Conta: valor da extração vegetal ÷ área do município.", None, False),
    ],
    "comercio": [
        ("exportacoes_pc_2026", "Exportações por habitante", "Quanto as empresas do lugar vendem ao exterior por morador. Soja, minério, petróleo e carne dominam o mapa. Conta: exportações em dólares ÷ população.", None, D),
        ("comex_china_pct", "Exportações para a China", "Que parte do que o lugar exporta vai para a China. Conta: exportações para a China ÷ exportações totais. Sem cor onde se exportou menos de US$ 1 milhão.", None, D),
        ("comex_exp_cresc", "Crescimento das exportações", "Se o lugar exportou mais ou menos que no mesmo período do ano anterior. Conta: variação do valor em dólares nos mesmos meses.", None, False),
        ("comex_basicos_pct", "Exportação de produtos básicos", "Que parte do que se exporta sai quase sem transformação: soja, minério, petróleo, carne. Conta: produtos básicos ÷ exportações totais.", None, False),
        ("comex_manufaturados_pct", "Exportação de industrializados", "Que parte do que se exporta sai pronta da fábrica: aviões, veículos, máquinas, combustíveis. Conta: manufaturados ÷ exportações totais.", None, False),
        ("comex_maior_destino_pct", "Peso do maior comprador das exportações", "Quanto o lugar depende de um só país comprador. Conta: exportações para o principal destino ÷ exportações totais; no hex, média ponderada pelo valor exportado.", None, False),
        ("comex_n_destinos", "Países compradores", "Para quantos países o lugar vende. Conta: contagem dos destinos; no hex, média ponderada pelo valor exportado.", None, False),
        ("comex_hhi_destinos", "Concentração dos destinos", "Se as vendas vão para poucos ou muitos países. 10.000 = um país só; abaixo de 1.500 = bem espalhado. Conta: índice Herfindahl-Hirschman (HHI), a soma dos quadrados das fatias de cada país.", None, False),
    ],
    "populacao": [
        ("density", "Densidade demográfica", "Quantas pessoas moram em cada km². Conta: população estimada ÷ área; cada município é espalhado pelos hexes que ocupa.", "2026", D),
        ("cresc_pop_2010_2022", "Crescimento da população", "Se o lugar ganhou ou perdeu gente entre os dois últimos Censos. Conta: taxa média anual entre as duas contagens.", "2010–2022", D),
        ("idosos_65_2025", "Idosos", "Que parte da população tem 65 anos ou mais. Conta: pessoas de 65+ ÷ população.", None, D),
        ("envelhecimento_2022", "Idosos para cada 100 crianças", "Acima de 100, há mais idosos do que crianças. Conta: índice de envelhecimento, pessoas de 65+ ÷ pessoas de 0 a 14 anos, × 100.", None, False),
        ("dependencia_2022", "Crianças e idosos para cada 100 adultos", "Quantas crianças e idosos há para cada 100 pessoas em idade de trabalhar. Conta: razão de dependência, (0 a 14 anos + 65 ou mais) ÷ pessoas de 15 a 64 anos, × 100.", None, False),
        ("fecundidade_2024", "Filhos por mulher", "Quantos filhos, em média, uma mulher teria ao longo da vida no ritmo atual de nascimentos. Conta, aproximada no hex: nascidos vivos ÷ mulheres de 15 a 49 anos × 35. A tabela de municípios traz a taxa calculada idade a idade.", None, False),
        ("imigracao_2022", "Recém-chegados", "Que parte dos moradores vivia em outro município ou país cinco anos antes. Conta: pessoas de 5 anos ou mais que mudaram ÷ pessoas de 5 anos ou mais.", "2022", False),
    ],
    "social": [
        ("idhm", "Desenvolvimento humano (IDHM)", "Nota de 0 a 1 que junta renda, educação e tempo de vida. Conta: índice publicado por município; no hex, média ponderada pela população. O índice com o Censo 2022 ainda não está aqui.", "2010", D),
        ("cadunico_pobreza_2026", "Pobreza no Cadastro Único", "Que parte da população está no Cadastro Único com renda de até R$ 218 por pessoa ao mês, a linha do Bolsa Família. Conta: pessoas nessa faixa ÷ população.", None, D),
        ("bolsa_familia_2026", "Famílias no Bolsa Família", "Quantas famílias recebem o benefício para cada 100 moradores. Conta: famílias beneficiárias ÷ população, × 100.", None, D),
        ("bolsa_familia_pc_2026", "Bolsa Família por habitante", "Quanto o programa paga no mês por morador do lugar, contando quem não recebe. Conta: repasse do mês ÷ população.", None, False),
        ("cadunico_2026", "Inscritos no Cadastro Único", "Que parte da população está no cadastro federal de famílias de baixa renda. Conta: pessoas inscritas ÷ população.", None, False),
        ("inss_benef_hab_2025", "Benefícios do INSS", "Quantas aposentadorias, pensões, auxílios e benefícios assistenciais (BPC) são pagos para cada 100 moradores. Conta: benefícios do mês ÷ população, × 100.", None, False),
        ("inss_pct_pib", "INSS em relação ao PIB", "O tamanho do que o INSS paga em comparação com a produção do lugar. Conta: valor pago em 2025 ÷ PIB de 2023, o último publicado.", "2025 ÷ 2023", False),
        ("homicidios_2025", "Homicídios", "Quantas pessoas do lugar foram mortas por agressão ou intervenção da polícia. Conta: óbitos ÷ população, × 100 mil, por município de residência da vítima.", None, False),
        ("transito_2025", "Mortes no trânsito", "Quantas pessoas do lugar morreram em acidentes de transporte terrestre. Conta: óbitos ÷ população, × 100 mil, por município de residência.", None, False),
    ],
    "saude": [
        ("mortalidade_infantil_2025", "Mortalidade infantil", "De cada mil bebês nascidos vivos, quantos morrem antes de um ano. Conta: óbitos de menores de 1 ano ÷ nascidos vivos, × 1.000. Sem cor onde nasceram menos de 30.", None, D),
        ("leitos_mil_hab", "Leitos de hospital", "Quantos leitos de internação há para cada mil moradores, onde fica o hospital. Conta: leitos ÷ população, × 1.000.", "04/2025", D),
        ("dengue_2026", "Dengue", "Quantos casos prováveis foram notificados. Conta: casos ÷ população, × 100 mil, por município de residência. Dado preliminar.", None, D),
        ("uti_10mil_hab", "Leitos de UTI", "Quantos leitos de terapia intensiva há para cada 10 mil moradores. Conta: leitos de UTI ÷ população, × 10 mil.", "04/2025", False),
        ("mortalidade_2025", "Mortalidade geral", "Quantas pessoas morrem por ano para cada mil moradores. Lugares com mais idosos têm taxa maior. Conta: óbitos ÷ população, × 1.000.", None, False),
        ("gasto_saude_hab", "Gasto com saúde por habitante", "Quanto a prefeitura gasta com saúde por morador no ano. Conta: despesa liquidada em Saúde ÷ população do mesmo ano.", None, False),
        ("gasto_pct_saude", "Peso da saúde no orçamento", "Que parte da receita da prefeitura vai para a saúde. O mínimo legal de 15% usa outra base, só impostos e transferências. Conta: despesa em Saúde ÷ receita corrente.", None, False),
    ],
    "educacao": [
        ("ideb_2023", "IDEB, 1º ao 5º ano", "Nota de 0 a 10 da rede municipal, que junta a prova de português e matemática com a aprovação dos alunos. Conta: nota publicada pelo INEP; no hex, média ponderada pelas matrículas do 5º ano.", "2023", D),
        ("bachelors", "Ensino superior", "Que parte dos adultos terminou a faculdade. Conta: pessoas de 18 anos ou mais com superior completo ÷ pessoas de 18 anos ou mais.", "2022", D),
        ("gasto_educ_aluno", "Gasto da prefeitura por aluno", "Quanto a prefeitura gasta com educação para cada aluno da rede municipal. Conta: despesa liquidada em Educação ÷ matrículas da rede municipal.", None, D),
        ("gasto_educ_hab", "Gasto com educação por habitante", "Quanto a prefeitura gasta com educação por morador. Conta: despesa liquidada em Educação ÷ população do mesmo ano.", None, False),
        ("gasto_pct_educ", "Peso da educação no orçamento", "Que parte da receita da prefeitura vai para a educação. O mínimo constitucional de 25% usa outra base, só impostos e transferências. Conta: despesa em Educação ÷ receita corrente.", None, False),
    ],
    "moradia": [
        ("casa_propria_2022", "Casa própria", "Que parte das casas é de quem mora nela, quitada ou ainda sendo paga." + DOM, None, D),
        ("sewer", "Rede de esgoto", "Que parte das casas está ligada à rede de esgoto. Conta: domicílios ligados à rede geral ÷ domicílios ocupados. Não mede se o esgoto é tratado.", "2022", D),
        ("broadband", "Internet em casa", "Que parte dos moradores tem internet em casa. Conta: pessoas de 10 anos ou mais em domicílios com internet ÷ pessoas de 10 anos ou mais.", "2022", D),
        ("aluguel_2022", "Casas alugadas", "Que parte das casas é alugada." + DOM, None, False),
        ("financiado_2022", "Casa própria ainda sendo paga", "Que parte das casas é própria, mas ainda tem prestação." + DOM, None, False),
        ("cedido_2022", "Casas cedidas", "Que parte das casas é emprestada, sem aluguel, por parente ou patrão." + DOM, None, False),
        ("moradores_domicilio_2022", "Moradores por casa", "Quantas pessoas vivem em cada casa, em média. Conta: moradores ÷ domicílios ocupados.", None, False),
        ("deficit_uf_2024", "Falta de moradia, por estado", "Quantas casas faltam ou são inadequadas para morar: precárias, divididas à força ou com aluguel pesado demais. Conta: déficit habitacional do estado ÷ domicílios ocupados. Todos os municípios do estado têm o mesmo valor.", None, False),
        ("deficit_municipal_2010", "Falta de moradia, por município", "O mesmo déficit habitacional, com valor de cada município; o último cálculo é antigo. Conta: déficit ÷ domicílios.", None, False),
        ("mcmv_uh_mil_dom", "Minha Casa, Minha Vida: contratadas", "Quantas casas o programa contratou, perto do total de casas do lugar." + MCMV, None, False),
        ("mcmv_uh_mil_dom_2023", "Minha Casa, Minha Vida: contratadas na fase atual", "Quantas casas o programa contratou na fase atual." + MCMV, None, False),
        ("mcmv_ogu_entregues_mil_dom", "Minha Casa, Minha Vida: entregues à baixa renda", "Casas já entregues da faixa paga pelo orçamento da União. Não inclui as financiadas pelo FGTS." + MCMV, "2009–2026", False),
        ("coleta_lixo_2024", "Coleta de lixo", "Que parte da população tem o lixo recolhido. Conta: população atendida ÷ população, como as prefeituras declararam.", None, False),
        ("coleta_seletiva_2024", "Coleta seletiva", "Que parte da população tem coleta separada de recicláveis. Não mede quanto é de fato reciclado. Conta: população atendida ÷ população, como as prefeituras declararam.", None, False),
        ("banda_larga_2026", "Banda larga fixa", "Quantas ligações de internet fixa há para cada 100 moradores; uma costuma servir uma casa inteira. Conta: acessos ÷ população, × 100.", None, False),
        ("fibra_2026", "Internet por fibra", "Que parte da internet fixa chega por fibra óptica. Conta: acessos por fibra ÷ acessos fixos.", None, False),
        ("banda_larga_rapida_2026", "Internet acima de 34 Mbps", "Que parte da internet fixa tem velocidade contratada acima de 34 Mbps. Conta: acessos nessa faixa ÷ acessos fixos.", None, False),
        ("veiculos_hab_2026", "Veículos por habitante", "Quantos veículos estão registrados para cada 100 moradores. Conta: frota ÷ população, × 100.", None, False),
        ("idade_frota_2026", "Idade dos veículos", "Quantos anos têm, em média, os veículos do lugar. Conta: média pelo ano de fabricação.", None, False),
    ],
    "ambiente": [
        ("prodes_ultimo_ano", "Desmatamento no último ano", "Quanto de vegetação nativa foi derrubado no último ano medido, na Amazônia e no Cerrado. Conta: área derrubada de agosto a julho ÷ área, em km² por 1.000 km².", None, D),
        ("focos_2026", "Queimadas", "Quantos focos de calor o satélite viu. Conta: focos do satélite de referência ÷ área, por 1.000 km².", None, D),
        ("unidades_conservacao", "Áreas de conservação", "Que parte da terra está em parques, reservas e outras unidades de conservação. Conta: área das unidades ÷ terra do hex, sem as APAs, que permitem cidades e fazendas.", "07/2026", D),
        ("prodes_acum", "Desmatamento acumulado", "Que parte do lugar já perdeu a vegetação nativa, na Amazônia e no Cerrado. Conta: toda a área já desmatada ÷ área dos municípios.", "até 2026", False),
        ("deter_2026", "Alertas de desmatamento", "Avisos rápidos de derrubada, usados pela fiscalização. São menos precisos que o PRODES. Conta: área dos alertas ÷ área, em km² por 1.000 km².", "jan–dez/2026", False),
        ("uc_protecao_integral", "Áreas de proteção integral", "Que parte da terra está em parques, estações ecológicas e reservas biológicas, onde quase nada é permitido. Conta: área dessas unidades ÷ área dos municípios.", "07/2026", False),
    ],
    "clima": [
        ("desastres_reconhecidos", "Emergências reconhecidas", "Quantas vezes o governo federal reconheceu emergência ou calamidade no município. Conta: soma dos reconhecimentos; no hex, média ponderada pela área.", None, D),
        ("chuva_anomalia_2026", "Chuva: comparação com o normal", CHUVA, "jan–nov/2026", D),
        ("temp_anomalia_2026", "Temperatura: comparação com o normal", TEMP, "jan–nov/2026", D),
        ("climate", "Tipo de clima", "O grupo climático do lugar: tropical, seco ou temperado. Conta: classificação de Köppen-Geiger mais comum entre os pontos do hex.", "1980–2016", False),
        ("desastres_seca", "Seca e estiagem", DES.format(o="seca ou estiagem"), None, False),
        ("desastres_inundacao", "Inundações e enxurradas", DES.format(o="inundação, enxurrada ou alagamento"), None, False),
        ("desastres_deslizamento", "Deslizamentos", DES.format(o="deslizamento ou outro movimento de massa"), None, False),
        ("desastres_tempestade", "Tempestades", DES.format(o="chuva intensa, vendaval, granizo ou tornado"), None, False),
        ("desastres_prejuizo_hab", "Prejuízo com desastres", "Quanto os desastres custaram por morador, somando danos e prejuízos públicos e privados declarados pelo município. Conta: soma dos valores, sem corrigir a inflação ÷ população do Censo 2022.", None, False),
        ("desastres_desabrigados", "Desabrigados e desalojados", "Quantas pessoas tiveram de sair de casa por causa de desastres: desabrigados foram para abrigos, desalojados para a casa de outros. Conta: soma do período ÷ população do Censo 2022, × 1.000.", None, False),
        ("risco_pop_2022", "Moradores em área de risco", "Que parte da população vive em área mapeada com risco de deslizamento, enxurrada ou inundação. Só municípios da lista federal; zero pode ser falta de mapeamento. Conta: moradores em área de risco ÷ população.", "base 2022–2024", False),
        ("risco_pop_2010", "Moradores em área de risco, Censo", "A mesma ideia, medida pelo IBGE no Censo, só nos municípios que o Cemaden acompanhava. Conta: moradores em área de risco ÷ população.", None, False),
        ("adapta_estresse_hidrico", "Risco de faltar água", "Quanto o lugar corre risco de ter menos água do que precisa." + IDX, "2020", False),
        ("adapta_inundacao", "Risco de inundação", "Quanto o lugar corre risco de sofrer com inundações e enxurradas." + IDX, "2015", False),
        ("adapta_deslizamento", "Risco de deslizamento", "Quanto o lugar corre risco de sofrer com deslizamentos." + IDX, "2015", False),
        ("adapta_seg_alimentar", "Risco para a oferta de alimentos", "Quanto o clima ameaça a disponibilidade de alimentos no lugar." + IDX, "2017", False),
        ("chuva_anomalia_2025", "Chuva: comparação com o normal", CHUVA, "2025", False),
        ("chuva_anomalia_2024", "Chuva: comparação com o normal", CHUVA, "2024", False),
        ("temp_anomalia_2025", "Temperatura: comparação com o normal", TEMP, "2025", False),
        ("temp_anomalia_2024", "Temperatura: comparação com o normal", TEMP, "2024", False),
    ],
    "energia": [
        ("tarifa_residencial", "Tarifa de luz", "Quanto custa cada kWh para uma casa, antes de impostos e bandeiras; a conta final costuma ser 25% a 40% maior. Conta: tarifa residencial B1 da distribuidora que atende o município, soma do uso da rede e da energia.", "12/2026", D),
        ("gd_kw_mil_hab", "Geração própria de energia", "Quanta potência moradores, empresas e fazendas do lugar instalaram para gerar a própria luz. É a chamada geração distribuída, quase toda solar. Conta: potência instalada em kW ÷ população, × 1.000.", "12/2026", D),
        ("irradiacao_solar", "Força do sol", "Quanta energia do sol chega a cada m² de chão por dia. Conta: irradiação global horizontal, média anual.", "1999–2015", D),
        ("vento_100m", "Força do vento", "A velocidade média do vento na altura de uma turbina eólica. Acima de 7 m/s costuma servir para usinas. Conta: média anual a 100 m do chão.", "2008–2017", False),
        ("gd_sistemas_mil_hab", "Sistemas de geração própria", "Quantas instalações geram a própria luz, em telhados ou no chão. Mede quantas são, não o tamanho. Conta: sistemas de geração distribuída ÷ população, × 1.000.", "12/2026", False),
        ("gd_crescimento", "Crescimento da geração própria", "Quanto a potência instalada por consumidores cresceu em dois anos. 100% = dobrou. Conta: potência nova de 2025 e 2026 ÷ potência no fim de 2024.", "2024–2026", False),
        ("gd_parcela_residencial", "Geração solar nas casas", "Que parte da geração solar própria está em residências; o resto é comércio, campo, indústria e governo. Conta: potência residencial ÷ potência solar distribuída.", "12/2026", False),
        ("consumo_residencial_uf", "Consumo de luz de uma casa", "Quanto uma casa gasta de luz por mês, em média, no estado. Conta: consumo residencial ÷ consumidores residenciais. Todos os hexes do estado têm o mesmo valor.", "2025", False),
        ("consumo_mwh_hab_uf", "Consumo de energia por habitante", "Quanta energia o estado usa por morador, somando casas, comércio e indústria. Conta: consumo na rede ÷ população do estado. Todos os hexes do estado têm o mesmo valor.", "2025", False),
    ],
    "territorio": [
        ("native_veg", "Vegetação nativa", "Que parte do chão ainda tem mata, cerrado, campo ou mangue naturais." + MB, "2024", D),
        ("terras_indigenas", "Terras indígenas", "Que parte da terra está em terras indígenas, em qualquer fase da demarcação. Conta: área das terras indígenas ÷ terra do hex.", "12/2026", D),
        ("developed", "Área urbana", "Que parte do chão é cidade." + MODIS, "2019", False),
        ("forest", "Floresta", "Que parte do chão é floresta, nativa ou plantada." + MODIS, "2019", False),
        ("farmland", "Lavoura e pasto", "Que parte do chão é usada pela agropecuária." + MODIS, "2019", False),
    ],
}


def periodo_do_nome(nome: str) -> str | None:
    """Período que o passo de origem escreveu no fim do nome. Ex.: "Homicídios (2025)" → "2025"."""
    m = re.search(r"\(([^()]*\d{4}[^()]*)\)\s*$", nome)
    return m[1].replace("Censo ", "") if m else None


def descreve(texto: str, periodo: str, fonte: str) -> str:
    """Monta a descrição final. Ex.: descreve("O que é. Conta: a ÷ b.", "2025", "IBGE") →
    "O que é. Conta: a ÷ b. Período: 2025. Fonte: IBGE." """
    return f"{texto} Período: {periodo}. Fonte: {fonte}."


def aplica(doc: dict) -> dict:
    """Devolve o lenses.json reorganizado; os valores de cada lente ficam intactos."""
    por_id = {x["id"]: x for x in doc["lenses"]}
    mapa = [t[0] for lst in TEMAS.values() for t in lst]
    repetidas = {i for i in mapa if mapa.count(i) > 1}
    sem_tema = [i for i in por_id if i not in set(mapa)]
    if repetidas or sem_tema:
        raise SystemExit(f"temas: inclua em pipeline_br/temas_br.py {sem_tema}; repetidas {sorted(repetidas)}")
    novas = []
    for tema, lista in TEMAS.items():
        for id_, nome, texto, periodo, destaque in lista:
            if id_ not in por_id:
                print(f"temas: lente {id_} não foi gerada (dado bruto ausente?)")
                continue
            lente = dict(por_id[id_])
            periodo = periodo or lente.get("periodo") or periodo_do_nome(lente["name"])
            if not periodo:
                raise SystemExit(f"temas: lente {id_} sem período")
            lente.pop("destaque", None)
            lente.update(group=tema, name=f"{nome} ({periodo})", nome_curto=nome, periodo=periodo,
                         description=descreve(texto, periodo, FONTE[lente["source"]]))
            if destaque:
                lente["destaque"] = True
            novas.append(lente)
    usados = {x["group"] for x in novas}
    return {**doc, "lenses": novas,
            "groups": [{"id": k, "name": n, "icon": i, "description": d} for k, (n, i, d) in GRUPOS.items() if k in usados]}


def main() -> None:
    p = WEB / "lenses.json"
    doc = aplica(json.loads(p.read_text(encoding="utf-8")))
    p.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"temas: {len(doc['lenses'])} lentes em {len(doc['groups'])} temas; "
          + ", ".join(f"{g['id']} {sum(1 for x in doc['lenses'] if x['group'] == g['id'])}" for g in doc["groups"]))


if __name__ == "__main__":
    main()
