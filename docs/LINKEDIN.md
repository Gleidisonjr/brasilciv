# Textos para o LinkedIn

Os números abaixo são atualizados por `python tools/numeros_docs.py`; ao copiar, os comentários `<!-- -->` não vão junto se você
copiar do texto já renderizado no GitHub. Ponha o link do mapa no primeiro comentário ou no fim do post, como preferir.

## Post em português

Eu queria comparar cidades brasileiras sem abrir dez planilhas. Acabei montando um mapa.

O brasilciv junta <!--n:fontes-->94<!--/n--> fontes públicas (IBGE, RAIS, DATASUS, Banco Central, INPE, Tesouro e outras) e mostra os <!--n:municipios-->5.571<!--/n--> municípios num mapa de hexágonos, com cara de jogo de estratégia. São <!--n:lentes-->145<!--/n--> lentes: PIB per capita, emprego formal, crédito rural, aluguel, leitos, desmatamento, envelhecimento da população.

O que mais me deu trabalho não foi o desenho. Foi conferir se a soma dos municípios bate com o total que cada órgão divulga, escrever de que ano é cada número e deixar claro o que ele não mede. PIB per capita, por exemplo, não é renda.

Só usei estatística descritiva: somas, razões, medianas e alguns índices clássicos de economia regional.

A base visual é o usaciv, do Andrej Karpathy (código aberto). Desenvolvi com ajuda de IA, decidindo e revisando o que entrou.

Abra e procure a sua cidade: https://gleidisonjr.github.io/brasilciv/
Código: https://github.com/Gleidisonjr/brasilciv

O que falta para ser útil para você?

#DadosAbertos #AnáliseDeDados #Economia #Python #SQL

## Outras aberturas

1. **Pergunta:** "Qual setor faz a sua cidade ser diferente do resto do Brasil? Dá para responder com dado público e uma divisão."
2. **Exemplo concreto:** "O emprego formal em Cuiabá paga em média R$ <!--n:mun:5103403:rais_rem_media_2025-->5.949<!--/n-->. Mas metade dos empregos paga no máximo R$ <!--n:mun:5103403:rais_rem_mediana_2025-->3.142<!--/n-->. Fiz um mapa para olhar esse tipo de diferença em todos os municípios." (RAIS 2025, remuneração de dezembro)
3. **Direta:** "Juntei os dados públicos dos municípios brasileiros num mapa que abre no celular."

## Versão curta em inglês

I wanted to compare Brazilian cities without opening ten spreadsheets, so I built a map.

brasilciv brings <!--n:fontes@en-->94<!--/n--> public sources together and shows all <!--n:municipios@en-->5,571<!--/n--> Brazilian municipalities on a hex map that looks like a strategy game: GDP, formal jobs, rural credit, health, housing, deforestation. Every number carries its source, its year and what it does not measure. Descriptive statistics only.

The look comes from Andrej Karpathy's open-source usaciv. I built it with help from an AI assistant, deciding and reviewing what went in.

Map: https://gleidisonjr.github.io/brasilciv/ · Code: https://github.com/Gleidisonjr/brasilciv

#OpenData #DataAnalytics #Economics #Python #SQL

## Imagens

- **Capa:** `docs/media/mapa.jpg`, o mapa inteiro. É a imagem que faz a pessoa parar.
- **Carrossel** (3 a 4 imagens): `mapa.jpg`, `lente.jpg`, `cidade.jpg` e `celular.jpg`.
- **Opção pessoal:** o cartão da sua cidade, feito no próprio site em Ferramentas → Cartões (formato LinkedIn).
- **Vídeo curto** (15 a 20 segundos) gravado no celular: abrir o mapa, trocar a lente, tocar na sua cidade. Costuma explicar melhor que qualquer texto.

Antes de postar, abra o link no celular e confira se o que o texto promete está no ar.
