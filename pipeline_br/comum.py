"""Biblioteca comum dos passos do pipeline (pipeline_br/*_br.py).

O mapa é feito de hexágonos; os dados vêm por município. Quase todo passo repete o mesmo caminho:

  1. lê um arquivo bruto e monta um dicionário {código do município: valor};
  2. guarda esse valor como coluna da tabela de municípios          → Passo.add_col
  3. leva o valor do município para os hexágonos que ele ocupa       → Passo.spread e Passo.ratio_lens
  4. vira uma lente (nome, unidade, cores, valores por hexágono)     → Passo.add_lens
  5. registra de onde o dado veio                                    → Passo.fileinfo
  6. grava lenses.json, counties.json e sources.json                 → Passo.gravar

Um passo inteiro cabe em poucas linhas:

    from comum import Passo

    passo = Passo("exemplo", pasta="raw_exemplo", coletado="2026-12-21")
    casos = {"5103403": 120, "5105150": 30}                    # Cuiabá e Juína
    passo.add_col("casos_2026", "Casos (2026)", "int", "casos", "minha_fonte", "Casos notificados.", casos)
    passo.add_lens("casos_2026", "Casos (2026)", "🩺", "i-health", "casos por 100 mil hab.", "float", "poverty", "bad",
                   "minha_fonte", "Casos por 100 mil habitantes.", passo.ratio_lens(casos, passo.pop, scale=1e5, digits=1))
    passo.gravar([{"id": "minha_fonte", ..., "files": [passo.fileinfo("casos.csv", "https://...")]}])

Falta só o texto da lente em temas_br.py. Os testes em tests_br/test_comum.py mostram cada função com números pequenos.
"""

from __future__ import annotations

import csv
import difflib
import hashlib
import json
import pickle
import sys
import unicodedata
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "data"
GH = "https://raw.githubusercontent.com"
if str(ROOT) not in sys.path:  # para importar pipeline.core.hexgrid quando o passo roda como script
    sys.path.insert(0, str(ROOT))


# --- ler e gravar ---------------------------------------------------------------------------------------------------

def le_json(nome: str, pasta: Path | None = None):
    """Lê <nome>.json de web/data (ou de outra pasta). Ex.: le_json("nation")["nation"]["population"]."""
    return json.loads(((pasta or WEB) / f"{nome}.json").read_text(encoding="utf-8"))


def grava_json(nome: str, obj, pasta: Path | None = None) -> None:
    """Grava <nome>.json sem espaços sobrando (o arquivo vai para o navegador; cada byte conta)."""
    ((pasta or WEB) / f"{nome}.json").write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def fileinfo(path: Path, url: str, retrieved: str = "2026-12-21") -> dict:
    """Ficha de um arquivo bruto para o sources.json: nome, endereço de origem, data da coleta, tamanho e SHA-256
    (a "impressão digital" do conteúdo, que permite conferir que ninguém trocou o arquivo)."""
    return {"file": path.name, "url": url, "retrieved": retrieved, "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def junta_por_id(antigos: list[dict], novos: list[dict]) -> list[dict]:
    """Troca os itens de mesmo id e põe os novos no fim. É o que deixa rodar o mesmo passo duas vezes sem duplicar.

    >>> junta_por_id([{"id": "a", "v": 1}, {"id": "b", "v": 1}], [{"id": "a", "v": 2}])
    [{'id': 'b', 'v': 1}, {'id': 'a', 'v': 2}]"""
    ids = {x["id"] for x in novos}
    return [x for x in antigos if x["id"] not in ids] + novos


def grava_fontes(novas: list[dict], remover: tuple[str, ...] = ()) -> None:
    """Acrescenta fontes ao sources.json, trocando as de mesmo id. `remover`: ids que saem de vez."""
    antigas = [s for s in le_json("sources") if s["id"] not in remover]
    grava_json("sources", junta_por_id(antigas, novas))


# --- textos e nomes -------------------------------------------------------------------------------------------------

def norm(s) -> str:
    """Tira acento, espaço e pontuação e põe em maiúsculas, para comparar nomes escritos de formas diferentes.

    >>> norm("São João d'Aliança")
    'SAOJOAODALIANCA'"""
    s = unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().upper()
    return "".join(ch for ch in s if ch.isalnum())


# Nomes antigos ou alternativos que aparecem nas bases → nome usado no mapa.
ALIAS = {("GO", "BOMJESUS"): "BOMJESUSDEGOIAS", ("RN", "ASSU"): "ACU", ("RN", "CAMPOGRANDE"): "AUGUSTOSEVERO",
         ("RN", "BOASAUDE"): "JANUARIOCICCO", ("PB", "SANTAREM"): "JOCACLAUDINO", ("PB", "SAODOMINGOSDEPOMBAL"): "SAODOMINGOS",
         ("TO", "SAOVALERIODANATIVIDADE"): "SAOVALERIO", ("PI", "NAZARIA"): "NAZARIA"}


class Nomes:
    """Acha o código do IBGE pelo nome, para bases que não trazem o código.

    Compara os nomes sem acento (norm). Procura primeiro o exato; se não achar, aceita o mais parecido da mesma UF, desde que a
    semelhança passe de `corte` (0 a 1). Corte alto erra menos e deixa mais nomes sem par.

    >>> n = Nomes({("MT", "CUIABA"): "5103403"})
    >>> n.find("MT", "Cuiabá"), n.find("MT", "CUIABAH"), n.find("SP", "CUIABA")
    ('5103403', '5103403', None)"""

    def __init__(self, codigo_de: dict[tuple[str, str], str], alias: dict | None = None, corte: float = 0.85):
        self.codigo_de, self.alias, self.corte = codigo_de, ALIAS if alias is None else alias, corte
        self.por_uf = defaultdict(list)
        for uf, nome in codigo_de:
            self.por_uf[uf].append(nome)

    def find(self, uf: str, nome: str) -> str | None:
        nome = norm(nome)
        nome = self.alias.get((uf, nome), nome)
        if (uf, nome) in self.codigo_de:
            return self.codigo_de[(uf, nome)]
        c = difflib.get_close_matches(nome, self.por_uf.get(uf, []), 1, self.corte)
        return self.codigo_de[(uf, c[0])] if c else None


# --- do município para o hexágono -----------------------------------------------------------------------------------

def parcelas(cell_mun_pts: dict, mun_ids: list[str]) -> tuple[dict, dict]:
    """Que fração de cada município cai em cada hexágono.

    O passo world espalha 96 pontos dentro de cada hexágono e anota em que município cada ponto caiu. Se 30 dos 40
    pontos de um município caíram no hexágono 7 e 10 no 8, ele entrega 75% do seu valor ao 7 e 25% ao 8.

    Devolve (parcelas, principal):
      parcelas   {código: [(hexágono, fração), ...]}, com frações que somam 1;
      principal  {hexágono: código do município com mais pontos nele}, para valores que não se somam (mediana, nome).

    >>> parcelas({7: {0: 30}, 8: {0: 10, 1: 50}}, ["A", "B"])
    ({'A': [(7, 0.75), (8, 0.25)], 'B': [(8, 1.0)]}, {7: 'A', 8: 'B'})"""
    total = defaultdict(int)
    for cont in cell_mun_pts.values():
        for m, n in cont.items():
            total[m] += n
    partes, principal = defaultdict(list), {}
    for cell, cont in cell_mun_pts.items():
        if cont:
            principal[cell] = mun_ids[max(cont.items(), key=lambda kv: kv[1])[0]]
        for m, n in cont.items():
            partes[mun_ids[m]].append((cell, n / total[m]))
    return dict(partes), principal


def spread(valores: dict, partes: dict, tamanho: int) -> list[float]:
    """Espalha totais municipais pelos hexágonos, na proporção das parcelas. A soma do país não muda.

    Serve para TOTAIS (pessoas, reais, cabeças de gado). Taxa e média não se espalham: espalhe o numerador e o
    denominador e divida depois (ratio_lens).

    >>> spread({"A": 100, "B": 40}, {"A": [(0, 0.75), (1, 0.25)], "B": [(1, 1.0)]}, 3)
    [75.0, 65.0, 0.0]"""
    out = [0.0] * tamanho
    for cod, v in valores.items():
        if v is None:
            continue
        for cell, f in partes.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, partes: dict, owner: list[int], scale=1.0, digits=3, min_den=0.0, minus=0.0) -> list:
    """Taxa por hexágono: soma dos numeradores ÷ soma dos denominadores.

    É a média ponderada certa. Um hexágono com um município de 10 casos em 1.000 pessoas e outro de 0 em 9.000 tem
    taxa 10 ÷ 10.000 = 0,1%, e não a média simples de 1% e 0%.

      scale    multiplica o resultado (100 para "por 100 hab.", 1e5 para "por 100 mil")
      min_den  hexágono com denominador até esse valor fica vazio (None): taxa sobre pouca gente oscila à toa
      minus    subtrai no fim (minus=1 transforma a razão 1,2 em crescimento de 0,2)
    Só entram no denominador os municípios que têm numerador. Fora do Brasil (owner < 0) o valor é None.

    >>> ratio_lens({"A": 10, "B": 0}, {"A": 1000, "B": 9000}, {"A": [(0, 1.0)], "B": [(0, 1.0)]}, [0, -1])
    [0.001, None]"""
    n = len(owner)
    a, b = spread(num, partes, n), spread({k: den[k] for k in num if k in den}, partes, n)
    return [round(a[i] / b[i] * scale - minus, digits) if owner[i] >= 0 and b[i] > min_den else None for i in range(n)]


def pct_rank(vals, lo=0.02, hi=0.98) -> list:
    """Valores nos percentis 2 e 98: os limites da escala de cores, para um hexágono extremo não apagar os outros.

    >>> pct_rank(list(range(101)))
    [2, 98]"""
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]] if v else [0, 1]


# --- lentes ---------------------------------------------------------------------------------------------------------

@lru_cache(None)
def rampas() -> dict[str, list[str]]:
    """Escalas de cor prontas, pelo nome (pipeline_br/ref/us_lenses.json). Ex.: rampas()["income"]."""
    return {x["id"]: x["ramp"] for x in json.loads((ROOT / "pipeline_br" / "ref" / "us_lenses.json").read_text(encoding="utf-8"))["lenses"]}


def monta_lente(id_, group, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None,
                domain=None, categories=None, piso_log=None) -> dict:
    """Monta o dicionário de uma lente no formato do lenses.json (docs/DATA_CONTRACTS.md).

      ramp        nome de uma escala de rampas() ou a própria lista de cores
      domain      [mínimo, máximo] da escala de cores; sem ele, percentis 2 e 98 dos valores
      scale       "linear" ou "log" (log para valores muito desiguais, como densidade); em log, zeros não contam no domínio
      piso_log    menor mínimo aceito na escala log
      categories  para lentes de categoria (clima, setor): lista de {"id", "name", "color"}"""
    lente = {"id": id_, "group": group, "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": scale,
             "higher_is": higher, "source": source, "description": desc, "values": vals}
    if categories:
        lente.update(categories=categories, ramp=[c["color"] for c in categories], domain=[0, len(categories) - 1])
    else:
        d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
        if scale == "log" and piso_log:
            d = [max(d[0], piso_log), d[1]]
        lente.update(ramp=rampas()[ramp] if isinstance(ramp, str) else ramp, domain=[round(d[0], 4), round(d[1], 4)])
    if note:
        lente["note"] = note
    return lente


@lru_cache(None)
def mundo() -> dict:
    """Resultado do passo world (grade, dono de cada hexágono, pontos por município), guardado em pipeline_br/_cache/."""
    with open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb") as f:
        return pickle.load(f)


class Passo:
    """O que um passo de dados municipais precisa. Abre os arquivos uma vez, junta lentes e colunas e grava no fim.

      nome      grupo provisório das lentes; o passo `temas` põe cada uma no tema definitivo
      pasta     onde estão os arquivos brutos, para fileinfo("arquivo.csv", url)
      coletado  data da coleta que vai para o sources.json
      piso_log  menor mínimo da escala de cores em lentes logarítmicas

    Atributos úteis: grid, owner (UF de cada hexágono, −1 fora do Brasil), share (parcelas), principal, cdoc e ci (tabela de
    municípios e posição de cada coluna), GEOS (códigos), pop (população de 2026), geo6 (código de 6 dígitos → 7)."""

    def __init__(self, nome: str, pasta: str | None = None, coletado: str = "2026-12-21", piso_log: float | None = None):
        from pipeline.core.hexgrid import HexGrid
        self.nome, self.coletado, self.piso_log = nome, coletado, piso_log
        self.pasta = ROOT / pasta if pasta else None
        self.W = mundo()
        self.grid, self.owner, self.mun_ids = HexGrid(**self.W["grid"]), self.W["owner"], self.W["mun_ids"]
        self.share, self.principal = parcelas(self.W["cell_mun_pts"], self.mun_ids)
        self.cdoc = le_json("counties")
        self.ci = {k: j for j, k in enumerate(self.cdoc["columns"])}
        g, cell = self.ci["geoid"], self.ci["cell"]
        for r in self.cdoc["rows"]:  # município pequeno demais para ter um ponto: vai inteiro para o hexágono da sede
            if not self.share.get(r[g]) and r[cell] is not None:
                self.share[r[g]] = [(r[cell], 1.0)]
                self.principal.setdefault(r[cell], r[g])
        self.GEOS = [r[g] for r in self.cdoc["rows"]]
        self.geo6 = {x[:6]: x for x in self.GEOS}
        self.pop = {k: v for k, v in self.coluna("population").items() if v}
        self.cols: dict[str, dict] = {}
        self.fields: list[dict] = []
        self.lenses: list[dict] = []

    # -- ler o que já existe
    def coluna(self, chave: str) -> dict:
        """Coluna da tabela de municípios como {código: valor}. Ex.: passo.coluna("land_km2")["5103403"]."""
        j, g = self.ci[chave], self.ci["geoid"]
        return {r[g]: r[j] for r in self.cdoc["rows"]}

    def nomes(self, corte: float = 0.85, alias: dict | None = None) -> Nomes:
        """Buscador de código por UF e nome (classe Nomes), com os nomes do mapa."""
        g, n, u = (self.ci[k] for k in ("geoid", "name", "state"))
        return Nomes({(r[u], norm(r[n])): r[g] for r in self.cdoc["rows"]}, alias, corte)

    # -- do município para o hexágono (ver as funções de mesmo nome acima)
    def spread(self, values: dict) -> list[float]:
        return spread(values, self.share, self.grid.size)

    def ratio_lens(self, num: dict, den: dict, scale=1.0, digits=3, min_den=0.0, minus=0.0) -> list:
        return ratio_lens(num, den, self.share, self.owner, scale, digits, min_den, minus)

    def by_major(self, values: dict, digits=None) -> list:
        """Valor do município que ocupa a maior parte do hexágono: para o que não se soma (mediana, categoria, índice)."""
        out = []
        for i in range(self.grid.size):
            v = values.get(self.principal.get(i)) if self.owner[i] >= 0 else None
            if v is None or (isinstance(v, float) and (v != v or v in (float("inf"), float("-inf")))):
                out.append(None)
            else:
                out.append(round(v, digits) if digits is not None else v)
        return out

    # -- acumular
    def add_col(self, key, label, fmt, unit, source, desc, values: dict, higher="neutral") -> None:
        """Coluna nova da tabela de municípios. `values` = {código: valor}; município ausente fica vazio.
        `fmt`: text, int, float, pct (fração de 0 a 1), usd, money ou km2. `higher`: good, bad ou neutral."""
        self.cols[key] = values
        self.fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source,
                            "description": desc})

    def add_lens(self, id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None,
                 domain=None, categories=None) -> None:
        """Lente nova do mapa; `vals` tem um valor por hexágono. Os argumentos estão em monta_lente()."""
        self.lenses.append(monta_lente(id_, self.nome, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale,
                                       note, domain, categories, self.piso_log))

    def fileinfo(self, name: str, url: str) -> dict:
        """Ficha de um arquivo da pasta do passo (ver fileinfo acima)."""
        return fileinfo(self.pasta / name, url, self.coletado)

    # -- gravar
    def gravar(self, fontes: list[dict]) -> None:
        """Junta tudo aos arquivos de web/data. Pode rodar de novo: o que tem o mesmo id ou a mesma chave é trocado."""
        doc = le_json("lenses")
        doc["lenses"] = junta_por_id(doc["lenses"], self.lenses)
        if self.lenses and not any(g["id"] == self.nome for g in doc["groups"]):
            doc["groups"].append({"id": self.nome, "name": self.nome})
        grava_json("lenses", doc)
        g = self.ci["geoid"]
        for f in self.fields:
            vals = self.cols[f["key"]]
            if f["key"] in self.cdoc["columns"]:
                j = self.cdoc["columns"].index(f["key"])
                self.cdoc["fields"][j] = f
                for r in self.cdoc["rows"]:
                    r[j] = vals.get(r[g])
            else:
                self.cdoc["columns"].append(f["key"])
                self.cdoc["fields"].append(f)
                for r in self.cdoc["rows"]:
                    r.append(vals.get(r[g]))
        grava_json("counties", self.cdoc)
        grava_fontes(fontes)
        print(f"{self.nome}: {len(self.lenses)} lentes, {len(self.fields)} colunas de municípios, {len(fontes)} fontes")


# Boa Esperança do Norte (MT), instalado em 1º/1/2025. Tem população estimada (5.983 em 2026), empregos, finanças e
# cadastros próprios, mas não tem PIB de 2023 nem Censo 2022. Onde a fonte ainda não o separa de Sorriso e Nova Ubiratã
# (óbitos, leitos), o valor fica VAZIO: preencher com zero diria "não houve óbito", o que ninguém mediu.
MUNICIPIO_NOVO = "5101837"


# --- números de referência: cada conceito nacional sai de uma função só ---------------------------------------------
# Seções da CNAE 2.0 (IBGE/CONCLA): letra → (nome oficial, nome curto, divisões de 2 dígitos, cor, setor dos painéis).
SECOES_CNAE = {
    "A": ("Agropecuária, produção florestal, pesca e aquicultura", "Agropecuária", range(1, 4), "#7fbf3f", "agriculture"),
    "B": ("Indústrias extrativas", "Extrativa (mineração, petróleo)", range(5, 10), "#8c6d4f", "mining"),
    "C": ("Indústrias de transformação", "Indústria de transformação", range(10, 34), "#d9823b", "manufacturing"),
    "D": ("Eletricidade e gás", "Eletricidade e gás", range(35, 36), "#f2c14e", "utilities"),
    "E": ("Água, esgoto, atividades de gestão de resíduos e descontaminação", "Água, esgoto e resíduos", range(36, 40), "#5fb7b0", "utilities"),
    "F": ("Construção", "Construção", range(41, 44), "#c0573e", "construction"),
    "G": ("Comércio; reparação de veículos automotores e motocicletas", "Comércio", range(45, 48), "#4fa3e0", "retail"),
    "H": ("Transporte, armazenagem e correio", "Transporte e logística", range(49, 54), "#3d6fb6", "transportation"),
    "I": ("Alojamento e alimentação", "Alojamento e alimentação", range(55, 57), "#e07bb0", "accommodation"),
    "J": ("Informação e comunicação", "Informação e comunicação", range(58, 64), "#9a7fe0", "information"),
    "K": ("Atividades financeiras, de seguros e serviços relacionados", "Finanças e seguros", range(64, 67), "#2e9e6a", "finance"),
    "L": ("Atividades imobiliárias", "Imobiliário", range(68, 69), "#a3a3a3", "real_estate"),
    "M": ("Atividades profissionais, científicas e técnicas", "Serviços profissionais e técnicos", range(69, 76), "#6c8ebf", "professional"),
    "N": ("Atividades administrativas e serviços complementares", "Serviços administrativos", range(77, 83), "#b3a36b", "admin"),
    "O": ("Administração pública, defesa e seguridade social", "Administração pública", range(84, 85), "#b07ce0", "public_admin"),
    "P": ("Educação", "Educação", range(85, 86), "#e8a33d", "education"),
    "Q": ("Saúde humana e serviços sociais", "Saúde e assistência social", range(86, 89), "#d84f5f", "health"),
    "R": ("Artes, cultura, esporte e recreação", "Artes, cultura e lazer", range(90, 94), "#c27ad6", "arts"),
    "S": ("Outras atividades de serviços", "Outros serviços", range(94, 97), "#8fa6bd", "other"),
    "T": ("Serviços domésticos", "Serviços domésticos", range(97, 98), "#6b6b6b", "other"),
    "U": ("Organismos internacionais e outras instituições extraterritoriais", "Organismos internacionais", range(99, 100), "#555555", "other"),
}
SECAO_DA_DIVISAO = {f"{d:02d}": s for s, v in SECOES_CNAE.items() for d in v[2]}


@lru_cache(None)
def rais_oficial_2025() -> dict[str, dict[str, int]]:
    """Empregos formais em 31/12/2025 pela definição OFICIAL do MTE: {código IBGE de 6 dígitos: {setor: vínculos}}.

    Os microdados da RAIS 2025 trazem 720.825 vínculos marcados como "abandonados" (campo do eSocial). O Sumário
    Executivo do MTE não os conta: 59.970.945 vínculos. Esta função lê raw_regional2/, já sem eles, e é a única
    fonte de total de empregos de 2025 no projeto. Os 3.065 vínculos sem município ficam de fora do mapa: a soma
    dos municípios é 59.967.880.
    """
    out: dict = defaultdict(lambda: defaultdict(int))
    for p in sorted((ROOT / "raw_regional2").glob("rais_2025_*.csv")):
        for r in csv.DictReader(open(p, encoding="utf-8")):
            sec = SECAO_DA_DIVISAO.get(r["divisao"])
            out[r["municipio"]][SECOES_CNAE[sec][4] if sec else "other"] += int(r["vinculos"])
    return {k: dict(v) for k, v in out.items()}


@lru_cache(None)
def populacao_estimada() -> dict[tuple[str, int], float]:
    """População estimada pelo IBGE em 1º de julho de 2024 e 2025 (SIDRA 6579): {(código, ano): pessoas}.

    É o denominador dos valores por habitante das finanças municipais, com o mesmo ano da declaração (DCA) da
    prefeitura. Os outros indicadores por habitante usam a coluna population (estimativa de 2026)."""
    return {(r["cod"], int(r["ano"])): float(r["pop"])
            for r in csv.DictReader(open(ROOT / "raw_ia" / "populacao_2024_2025.csv")) if r["pop"]}


MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()


@lru_cache(None)
def desocupacao_brasil() -> dict:
    """Taxa de desocupação do Brasil mais recente (PNAD Contínua, trimestre móvel, SIDRA 6381), a mesma do painel
    Conjuntura. Exemplo: {"taxa": 0.051, "ano": 2026, "periodo": "ago–out/2026"}."""
    linhas = [r for r in csv.DictReader(open(ROOT / "raw_conjuntura" / "sidra_6381.csv", encoding="utf-8"))]
    cod, val = "Trimestre Móvel (Código)", "Valor"
    ult = max((r for r in linhas if r[val] not in ("", "...", "-")), key=lambda r: r[cod])
    ano, mes = int(ult[cod][:4]), int(ult[cod][4:6])
    ini = MESES[(mes - 3) % 12] + (f"/{ano - 1}" if mes < 3 else "")
    return {"taxa": round(float(ult[val]) / 100, 4), "ano": ano, "periodo": f"{ini}–{MESES[mes - 1]}/{ano}"}
