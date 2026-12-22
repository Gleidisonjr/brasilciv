# Guia de estudo

Para o autor entender o projeto por dentro e conseguir explicá-lo numa entrevista. Leia na ordem na primeira vez. Depois use como
consulta: a parte 2 tem as contas, a 4 tem as perguntas.

Os números do projeto que aparecem aqui são preenchidos pelos dados (`python tools/numeros_docs.py`), e os exemplos de conta são
refeitos por um teste (`tests_br/test_docs.py`). Você pode confiar neles, mas refaça à mão pelo menos uma vez cada um.

## O projeto em 30 segundos

> "É um dataset interativo do Brasil. Juntei <!--n:fontes-->94<!--/n--> fontes públicas numa tabela única de <!--n:municipios-->5.571<!--/n-->
> municípios, com um pipeline em Python que confere os totais com o que cada órgão divulga, e publiquei num mapa que abre no
> celular. Cada número mostra a fonte, o ano e se é dado oficial ou conta minha. É só estatística descritiva."

Se só puder guardar três ideias: **uma tabela que se descreve sozinha**, **conferência com o total oficial**, **dizer o que o número
não mede**.

---

## 1. O percurso de um dado: o PIB per capita de Cuiabá

Você clica em Cuiabá e o site mostra um PIB per capita de R$ <!--n:mun:5103403:income-->55.873<!--/n-->. De onde saiu?

**1. A fonte.** O IBGE publica o PIB de cada município uma vez por ano. O de 2023 é o mais recente. Para Cuiabá (código
IBGE 5103403) são R$ <!--n:mun:5103403:gdp:bi-->39,1<!--/n--> bilhões. A população é a estimativa do IBGE para 2026:
<!--n:mun:5103403:population-->698.917<!--/n--> pessoas.

**2. A coleta.** O arquivo é baixado e guardado como veio, com o endereço, a data e o **sha256** (uma impressão digital: se um byte
mudar, ela muda). Boa parte das coletas roda no GitHub Actions, porque vários servidores do governo só respondem de lá.

**3. A leitura.** `pipeline_br/econ_br.py` lê o arquivo, usa o código do IBGE como chave (nunca o nome: há municípios com nomes
iguais em UFs diferentes) e passa de mil reais para reais.

**4. A conta do município.** PIB ÷ população = 39.050.753.124 ÷ 698.917 = **R$ 55.873**. Vai para a coluna `income` de
`web/data/counties.json`, com rótulo, unidade e fonte ao lado.

**5. Do município para o hexágono.** O mapa não pinta municípios, pinta hexágonos. Cada hexágono tem 96 pontos numa malha de 4 km.
O pipeline vê em que município cai cada ponto. Cuiabá tem 260 pontos, espalhados por 10 hexágonos; o que mais tem Cuiabá recebe 71
deles, ou seja, 71 ÷ 260 = 27,3% do PIB e da população da cidade. O mesmo é feito com os vizinhos que caem ali.

**6. A conta do hexágono.** Primeiro soma o PIB, depois soma a população, e **só então** divide. Nunca tira média de per capita,
porque isso daria a um município de 3 mil habitantes o mesmo peso de um de 700 mil. Por isso o hex de Cuiabá mostra um valor
parecido com o da cidade, mas não igual.

**7. A cor.** A escala vai do 2º ao 98º percentil dos hexágonos e é logarítmica: cada passo de cor multiplica, em vez de somar. Sem
isso, meia dúzia de cidades com refinaria deixaria o resto do mapa de uma cor só.

**8. A conferência.** `python -m pipeline_br check` testa os totais nacionais, as chaves e o formato. Só depois o site é publicado.

**A pergunta esperta sobre este número.** O IBGE divulga outro valor para Cuiabá em 2023: R$ 59.997. A diferença não é erro. O IBGE
divide pela população do Censo 2022 (650.877); aqui o denominador é a estimativa de 2026, para ser a mesma população dos outros
indicadores por habitante. O rótulo do site diz qual foi usada. Se perguntarem qual é o "certo": para citar o PIB per capita oficial
de 2023, use o do IBGE.

---

## 2. As contas, uma por uma

Cada item tem a ideia, a fórmula, um exemplo pequeno e o que a conta não diz.

### Valor per capita

**Ideia:** dividir pelo número de pessoas para comparar lugares de tamanhos diferentes.
**Exemplo:** cidade A, R$ 600 milhões e 20 mil pessoas → R$ 30.000. Cidade B, R$ 2 bilhões e 100 mil → R$ 20.000. B é maior; A produz
mais por pessoa.
**Cuidado:** PIB per capita não é renda. O lucro de uma usina entra no PIB do município e pode ir todo para fora dele.

### Taxa por 100 mil

**Ideia:** o mesmo que per capita, para eventos raros. "0,000143 homicídio por pessoa" ninguém lê.
**Fórmula:** casos ÷ população × 100.000.
**Exemplo:** 100 casos em 700 mil pessoas → 100 ÷ 700.000 × 100.000 = **14,3** por 100 mil.
**Cuidado:** em lugar pequeno a taxa pula. Um caso em 3 mil habitantes já dá 33,3 por 100 mil. Não quer dizer que a cidade ficou
perigosa.

### Média, mediana e quartis

**Mediana** é o valor do meio quando se põe tudo em fila. **Quartis** cortam a fila em quatro: um quarto está abaixo do 1º quartil,
três quartos abaixo do 3º.
**Exemplo:** salários 1, 2, 3, 4 e 100 → média 22, mediana 3. Um valor extremo arrasta a média e não mexe na mediana.
**Exemplo de quartil:** 2, 4, 6, 8, 10 → 1º quartil 4, mediana 6, 3º quartil 8.
**No projeto:** a remuneração formal em Cuiabá (RAIS 2025) tem média de R$ <!--n:mun:5103403:rais_rem_media_2025-->5.949<!--/n--> e mediana de
R$ <!--n:mun:5103403:rais_rem_mediana_2025-->3.142<!--/n-->. Poucos salários altos puxam a média. Nos painéis de finanças e de gasto, o município
é comparado com a mediana e os quartis de municípios de porte parecido.

### Deflator (tirar a inflação)

**Ideia:** R$ 100 de 2002 compravam mais que R$ 100 de hoje. Para comparar anos, leva-se tudo para o mesmo poder de compra.
**Fórmula:** valor × (índice de preços do ano-base ÷ índice do ano do dado).
**Exemplo:** índice 100 no começo e 120 no fim; R$ 50 do começo equivalem a 50 × 120 ÷ 100 = **R$ 60**.
**No projeto:** o IPCA médio de 2025 é 3,8512 vezes o de 2002. O PIB per capita de Cuiabá em 2002, de R$ 8.298, vira R$ 31.957 em
reais de 2025.
**Cuidado:** o IPCA mede o preço do que as famílias compram. As Contas Nacionais usam outro deflator, então este crescimento não é
igual ao "PIB real" do noticiário.

### Quociente locacional (QL)

**Pergunta:** este setor pesa mais aqui do que no Brasil?
**Fórmula:** (emprego do setor no município ÷ emprego do município) ÷ (emprego do setor no Brasil ÷ emprego do Brasil).
**Exemplo:** 400 de 2.000 empregos na agropecuária = 20%. No Brasil, 1,8 de 60 milhões = 3%. QL = 20 ÷ 3 = **6,67**.
**No projeto:** em Cuiabá, "eletricidade e gás" tem <!--n:setor:5103403:D:emp-->3.470<!--/n--> de
<!--n:setor:5103403:D:total-->409.322<!--/n--> empregos formais (<!--n:setor:5103403:D:part:pct2-->0,85%<!--/n-->), contra
<!--n:setor:br:D:part:pct2-->0,24%<!--/n--> no Brasil: QL <!--n:setor:5103403:D:ql:dec2-->3,58<!--/n-->. A agropecuária tem QL
<!--n:setor:5103403:A:ql:dec2-->0,27<!--/n-->: a capital de um estado agrícola vive de serviços e governo.
**Regra:** só chamamos de especialização com QL acima de 1 **e** ao menos 50 empregos, senão três empregos numa cidade minúscula
virariam "vocação". A administração pública fica fora desse ranking.
**Cuidado:** mede emprego formal, não produção. A sede de uma empresa pode registrar gente que trabalha em outra cidade.

### HHI (concentração)

**Pergunta:** o emprego depende de poucos setores?
**Fórmula:** soma dos quadrados das parcelas. Elevar ao quadrado dá mais peso a quem é grande.
**Exemplo:** parcelas 0,6, 0,3 e 0,1 → 0,36 + 0,09 + 0,01 = **0,46**. O máximo é 1 (um setor só). O mínimo, com 21 setores, é 1 ÷ 21 = 0,048.
**No projeto:** Cuiabá tem HHI de <!--n:mun:5103403:hhi_emprego_2025:dec2-->0,24<!--/n-->. No painel de comércio exterior o mesmo índice mede a
concentração dos países de destino, na escala de 0 a 10.000 (parcelas em %).

### Entropia (diversificação)

**Ideia:** o contrário do HHI, vindo da teoria da informação: quão difícil é adivinhar o setor de um emprego sorteado?
**Fórmula:** −Σ parcela × ln(parcela), dividido por ln(21) para ficar entre 0 e 1.
**Exemplo:** com 0,6, 0,3 e 0,1 a soma dá 0,898; dividido por ln(21) = 3,045 → **0,29**. Pouco diversificado.
**No projeto:** Cuiabá tem <!--n:mun:5103403:entropia_emprego_2025:dec2-->0,66<!--/n-->.
**Por que ter os dois?** O HHI reage mais aos setores grandes; a entropia percebe melhor os pequenos. Se os dois concordam, a leitura
é mais segura.

### Shift-share (por que o emprego mudou)

**Pergunta:** o emprego cresceu porque o Brasil cresceu, porque a cidade tinha os setores certos, ou porque foi melhor que a média
em cada setor?
**A conta** divide a variação em três partes que somam exatamente o total:

- **nacional:** emprego inicial × crescimento do Brasil;
- **estrutural:** o que ela ganha ou perde por ter setores que, no país, cresceram mais ou menos que a média;
- **diferencial:** o que os setores dela cresceram além dos mesmos setores no Brasil.

**Exemplo.** Brasil: total de 100 para 120 (+20%), indústria de 40 para 44 (+10%), serviços de 60 para 76 (+26,7%). Cidade: indústria
de 30 para 36, serviços de 10 para 12, total de 40 para 48 (+8).

| Parte | Conta | Resultado |
|---|---|---|
| Nacional | 40 × 20% | +8,0 |
| Estrutural | 30 × (10% − 20%) + 10 × (26,7% − 20%) | −2,3 |
| Diferencial | 30 × (20% − 10%) + 10 × (20% − 26,7%) | +2,3 |
| Soma | | **+8,0** |

**No projeto (2015 a 2025):** Cuiabá ganhou <!--n:mun:5103403:ss_variacao-->165.520<!--/n--> empregos formais:
<!--n:mun:5103403:ss_nacional-->60.402<!--/n--> do efeito nacional, <!--n:mun:5103403:ss_estrutural-->1.985<!--/n--> do estrutural e
<!--n:mun:5103403:ss_diferencial-->103.133<!--/n--> do diferencial.

**Não pare aí.** Um diferencial desse tamanho pede desconfiança. Abrindo por setor, 92 mil dos 103 mil vêm da administração pública,
que passou de 73.534 para 181.813 vínculos. É difícil acreditar que o número de servidores tenha mais que dobrado em dez anos. O mais provável
é mudança de registro: servidores do estado inteiro declarados no endereço da capital depois que a RAIS migrou para o eSocial. Isso é
uma hipótese, não está comprovado aqui. Contar esse caso numa entrevista vale mais que recitar a fórmula.
**Cuidado:** shift-share é uma identidade contábil. Diz onde está a diferença, não a causa.

### Gini (desigualdade entre municípios)

**Ideia:** põe os municípios em fila do menor para o maior PIB per capita e compara quanto da população já passou com quanto do PIB já
passou. Se 50% da população tem 50% do PIB, não há desigualdade. Zero é igualdade; perto de 1, concentração.
**Exemplo:** três municípios com 1 habitante cada e valores 1, 2 e 7. Parcelas acumuladas do valor: 0,1, 0,3 e 1,0.
Gini = 1 − ⅓ × [(0,1 + 0) + (0,3 + 0,1) + (1,0 + 0,3)] = 1 − 1,8 ÷ 3 = **0,40**.
**No projeto:** de 0,402 em 2002 para 0,364 em 2023, com peso pela população.
**Cuidado:** é desigualdade entre municípios, não entre pessoas. O Gini de renda das famílias, o das notícias, é outro e maior.

### Theil (e a vantagem de poder dividir)

**Ideia:** compara a parcela do PIB de cada lugar com a parcela da população. Se forem iguais em todos, dá zero.
**Fórmula:** Σ parcela do PIB × ln(parcela do PIB ÷ parcela da população).
**Exemplo:** dois municípios de mesma população com PIB 1 e 3: 0,25 × ln(0,25 ÷ 0,5) + 0,75 × ln(0,75 ÷ 0,5) = −0,173 + 0,304 = **0,131**.
**Por que usar, se já há o Gini?** O Theil se separa sem sobra em desigualdade *entre* UFs e *dentro* das UFs. No projeto, a parte entre UFs
caiu de 44% (2002) para 34% (2023): hoje a maior parte da diferença está entre municípios do mesmo estado.

### Razão de dependência e índice de envelhecimento

**Dependência:** (pessoas de 0 a 14 + de 65 ou mais) ÷ pessoas de 15 a 64 × 100.
**Envelhecimento:** pessoas de 65 ou mais ÷ pessoas de 0 a 14 × 100.
**Exemplo:** 40 jovens, 130 em idade ativa, 30 idosos → dependência 70 ÷ 130 × 100 = **53,8**; envelhecimento 30 ÷ 40 × 100 = **75**.
**No projeto (Censo 2022):** Cuiabá tem dependência de <!--n:mun:5103403:dependencia_2022:dec1-->41,5<!--/n--> e envelhecimento de
<!--n:mun:5103403:envelhecimento_2022:dec1-->41,8<!--/n-->.
**Cuidado:** é conta de idade. Há idoso que trabalha e adulto que não trabalha.

### Crescimento anual composto

**Fórmula:** (valor final ÷ valor inicial)^(1 ÷ anos) − 1. É a taxa constante que levaria de um ponto ao outro, como juros compostos.
**No projeto:** Cuiabá foi de 551.098 (2010) para 650.877 (2022): (650.877 ÷ 551.098)^(1/12) − 1 = **1,40% ao ano**.

Fórmulas completas, fontes e referências: [regional](metodologia/regional.md), [demografia](metodologia/demografia.md),
[comércio exterior](metodologia/comex.md), [trabalho](metodologia/trabalho.md), [receitas](metodologia/receitas.md) e
[gasto](metodologia/gasto.md).

---

## 3. As ferramentas, em poucas linhas

**Hexágono e projeção.** A Terra é curva e a tela é plana; toda projeção distorce alguma coisa. A de **Albers** preserva a área, que é o
que importa quando se compara território. Sobre ela vai uma grade de hexágonos de 25 km de raio, todos com a mesma área (cerca de
1.624 km²). Hexágono em vez de quadrado porque os seis vizinhos ficam à mesma distância. Código: `pipeline_br/world_br.py` e `pipeline/core/hexgrid.py`.

**DuckDB.** Um banco de dados analítico que cabe num arquivo e roda dentro do programa, sem servidor. Guarda por coluna, por isso é
rápido em somas e agrupamentos. No projeto aparece duas vezes: no computador, como armazém do dbt; e no navegador, no "Pergunte ao
mapa", em versão WebAssembly.

**dbt.** Organiza transformações escritas em SQL. Cada modelo é um `SELECT` num arquivo; o dbt descobre a ordem, executa e testa. Aqui há
três camadas: *staging* (limpar nomes e tipos), *intermediate* (regras) e *marts* (tabelas prontas: dimensões e fatos). Ele também gera
o site com o grafo de linhagem.

**Dagster.** Um orquestrador: conhece a ordem das tarefas e permite rodar, agendar e acompanhar. O projeto descreve nele o pipeline
inteiro, e a CI valida essa descrição. **Seja honesto:** a atualização mensal de verdade roda no GitHub Actions; o Dagster está pronto
para uso local, não num servidor.

**Pandera.** Contratos de dados para tabelas do pandas. Você declara "o código tem 7 dígitos, é único e a população é maior que zero" e
ele aponta todas as linhas que descumprem. Serve para o erro parar no pipeline, e não na tela de quem usa.

**CI (integração contínua).** A cada mudança proposta, o GitHub liga uma máquina limpa e roda qualidade, testes e dbt. Se algo falha,
aparece antes de publicar. Fica em `.github/workflows/`.

**Canvas 2D e site estático.** O mapa é desenhado ponto a ponto num `<canvas>`, porque milhares de hexágonos como elementos da página
ficariam lentos. "Estático" quer dizer que o servidor só entrega arquivos prontos: custo zero e nada para cair.

---

## 4. Vinte perguntas prováveis

As respostas são um ponto de partida. Diga com as suas palavras e só afirme o que você realmente fez.

**1. O que é o projeto?**
Use os 30 segundos do começo.

**2. Por que um mapa de jogo?**
Porque chama a pessoa para explorar. A base visual é o usaciv, do Andrej Karpathy, código aberto. O que me interessava era a
parte de baixo: dados brasileiros, pipeline e conferência.

**3. Qual foi a sua parte e qual foi a da IA?**
Usei o Claude para escrever boa parte do código. As escolhas foram minhas: que dados entram, o que fica de fora, como dizer as ressalvas, o que
publicar. E eu revisei. Peça para eu explicar qualquer conta ou qualquer arquivo. *(Só diga isso depois de estudar este guia: a pergunta
seguinte vai testar.)*

**4. Como você sabe que os números estão certos?**
Somo os municípios e comparo com o total que o órgão divulgou. A soma da RAIS 2025, por exemplo, bate com os 59.970.945 vínculos do
Ministério do Trabalho. Isso garante que nada se perdeu no caminho; não garante que a fonte esteja certa.

**5. Conte um problema que você achou nos dados.**
O salto do setor público em Cuiabá, na parte do shift-share. Ou a população de 2021 para 2022: o IBGE trocou a estimativa pelo Censo,
o total caiu de 213,3 para 203,1 milhões, e o PIB per capita subiu sem que a produção mudasse.

**6. Por que não fez previsão ou machine learning?**
O projeto chegou a ter um experimento de previsão e eu tirei. O ganho sobre um palpite simples era pequeno e eu preferi publicar só o que consigo
explicar e conferir. O experimento está guardado numa branch.

**7. PIB per capita alto quer dizer cidade rica?**
Não. Quer dizer muita produção por habitante. Com uma refinaria ou uma mina, o número dispara e a renda dos moradores não acompanha.

**8. Por que mediana e não média?**
Porque salário e receita têm poucos valores muito altos que arrastam a média. Mostro as duas quando a diferença conta uma história.

**9. Como você trata dado faltando?**
Fica nulo do começo ao fim e o mapa mostra vazio. Nunca viro zero: "sem informação" e "nenhum caso" são coisas diferentes.

**10. Como junta fontes diferentes?**
Pelo código do IBGE. Algumas fontes usam 6 dígitos (sem o verificador) ou só o nome; aí há uma etapa de conversão, com os casos especiais tratados um a um.

**11. E municípios criados há pouco?**
Boa Esperança do Norte (MT) foi instalado em 2025, com área de Sorriso e Nova Ubiratã. Muitas fontes ainda não o têm, então aparece sem dado.
Na comparação 2015–2025 os três são somados, para comparar o mesmo território.

**12. O que é QL e quando ele engana?**
Parte 2. Engana em município pequeno, por isso o mínimo de 50 empregos, e quando a sede registra gente de outras cidades.

**13. Qual a diferença entre Gini e Theil?**
Os dois medem desigualdade. O Theil se decompõe sem sobra em "entre" e "dentro" de grupos; o Gini não faz isso de forma limpa, mas é o
mais conhecido.

**14. Por que dbt, se já havia o pipeline em Python?**
O Python trata formatos estranhos e geografia. O dbt organiza a parte tabular em SQL, com testes e linhagem. Para este tamanho de dado,
só o Python bastaria; pus também para aprender e mostrar a prática de mercado.

**15. Descreva o modelo dimensional.**
Dimensões descrevem (município, UF, indicador, fonte) e o fato guarda a medida. `fct_indicador_municipio` tem uma linha por município e
indicador, com ano, valor e fonte. O formato longo aceita indicador novo sem mudar a tabela.

**16. E se uma fonte mudar o formato ou sair do ar?**
A coleta falha, o passo é pulado e o dado publicado antes continua no site. Se o arquivo vier estranho, o contrato ou a conferência de total
acusa e o pull request não passa.

**17. Quanto custa manter?**
Hospedagem zero, no GitHub Pages e no Actions. O custo é meu tempo revisando o pull request mensal.

**18. Escalaria para mais dados?**
Para mais indicadores por município, sim. Para dado por pessoa ou por hora, não neste desenho: a tabela teria de ir para um
banco de verdade, e o site consultaria por API.

**19. O que você faria diferente?**
Resposta pessoal. Candidatas verdadeiras: começar pelos contratos em vez de escrevê-los depois; menos lentes e mais explicação em cada uma;
um código comum entre os passos desde o início, porque muitos repetem as mesmas funções.

**20. Que decisão alguém tomaria com isso?**
Comparar municípios parecidos antes de escolher onde abrir uma unidade, dar contexto a uma reportagem ou começar um trabalho de economia regional.
Serve para levantar perguntas. Para decidir algo caro, é preciso ir à fonte e olhar o caso de perto.

---

## 5. O que saber mostrar ao vivo

Treine até conseguir em 5 minutos, no celular e no computador.

1. **A sua cidade.** Busque, abra a ficha e aponte a fonte e o ano de um número.
2. **Uma lente com ressalva.** PIB per capita: ache um município muito alto e explique por que ele não é "rico".
3. **O filtro da legenda.** Clique numa faixa do histograma e mostre quem sobra no mapa.
4. **Uma conta refeita à mão.** Abra o painel de economia regional e refaça o QL de Cuiabá na calculadora.
5. **Uma pergunta em SQL.** Rode uma pronta, mude o `LIMIT` ou a ordem e explique cada linha: `SELECT`, `WHERE`, `ORDER BY`.
6. **O catálogo.** Procure uma fonte e mostre a licença e o sha256.
7. **O código de um passo.** `pipeline_br/regional_br.py`, a função `ql_matrix`: são poucas linhas e é a fórmula da parte 2.
8. **A CI.** Na aba Actions do GitHub, abra uma execução e diga o que cada etapa confere.

**Se travar:** "Não sei de cabeça, mas sei onde está" e abra o arquivo. É uma resposta boa quando é verdade.

## 6. Roteiro de uma semana

| Dia | Estude | Prove a si mesmo |
|---|---|---|
| 1 | Parte 1 | Desenhe o percurso num papel sem olhar |
| 2 | Per capita, taxa, mediana, deflator | Refaça os exemplos na calculadora |
| 3 | QL, HHI, entropia | Calcule o QL de um setor da sua cidade |
| 4 | Shift-share, Gini, Theil | Explique o shift-share em voz alta em 1 minuto |
| 5 | Parte 3; abra o dbt docs | Siga um indicador no grafo de linhagem |
| 6 | Rode `check`, `pytest` e `build regional` | Leia a saída e diga o que cada linha confere |
| 7 | Partes 4 e 5 | Peça a alguém para fazer dez das perguntas |
