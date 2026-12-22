"""O que uma pessoa faz no site: abre, troca de lente, abre painéis, busca, recebe um link. Ver conftest.py."""
from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PUBLICADO = [("com_pacote", "computador"), ("com_pacote", "celular")]

# Funções usadas nos testes, dentro da página. "Visível" = tem tamanho, não está escondido e toca a janela.
JS = r"""
window.__t = window.__t || (() => {
  const visivel = (e) => {
    if (!e || !e.isConnected || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
    const r = e.getBoundingClientRect();
    return r.width > 1 && r.height > 1 && r.right > 0 && r.bottom > 0 && r.left < innerWidth && r.top < innerHeight;
  };
  // dá para tocar no meio do botão? (dentro da tela e sem outra coisa por cima)
  const tocavel = (e) => {
    if (!visivel(e)) return false;
    const r = e.getBoundingClientRect();
    if (r.left < -1 || r.right > innerWidth + 1 || r.top < -1 || r.bottom > innerHeight + 1) return false;
    const t = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);
    return !!t && (e.contains(t) || t.contains(e));
  };
  const nomes = new WeakMap(); let n = 0;
  const nome = (e) => e.id || (nomes.has(e) ? nomes.get(e) : (nomes.set(e, `${e.tagName}.${String(e.className).split(" ")[0]}#${++n}`), nomes.get(e)));
  // painéis, janelas e menus que estão na tela
  const abertos = () => [...document.querySelectorAll("[role=dialog],[role=menu],[role=region],aside,.panel,.modal")]
    .filter((e) => visivel(e) && !e.closest("#lens-dock,#minimap-wrap,#toast")).map(nome);
  const botoes = () => Object.fromEntries([...document.querySelectorAll("[id^=btn-]")]
    .map((b) => [b.id, `${b.getAttribute("aria-expanded")}/${b.getAttribute("aria-pressed")}/${b.className}`]));
  const retrato = () => ({ abertos: abertos(), botoes: botoes(), modo: window.__app.mode, hash: location.hash });
  // sobe pelos pais procurando uma área que a pessoa consiga rolar. Para o lado, no computador, só vale se a barra de
  // rolagem aparece: com ela escondida, quem usa mouse não descobre que há mais botões
  const dedo = matchMedia("(pointer: coarse)").matches;
  const rolavel = (e) => {
    for (let p = e.parentElement; p; p = p.parentElement) {
      const s = getComputedStyle(p);
      if (/auto|scroll/.test(s.overflowX) && (dedo || s.scrollbarWidth !== 'none') && p.scrollWidth > p.clientWidth + 1) return true;
      if (/auto|scroll/.test(s.overflowY) && p.scrollHeight > p.clientHeight + 1) return true;
    }
    return false;
  };
  const alcanca = (e) => {
    if (tocavel(e)) return true;
    if (!rolavel(e)) return false;
    e.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
    return tocavel(e);
  };
  // espera a tela sossegar (o endereço, por exemplo, muda um pouco depois de fechar um painel) e devolve o retrato
  const parado = async (ms = 400, limite = 4000) => {
    let a = JSON.stringify(retrato()), t = performance.now(); const fim = t + limite;
    while (performance.now() - t < ms && performance.now() < fim) {
      await new Promise((r) => setTimeout(r, 50));
      const b = JSON.stringify(retrato());
      if (b !== a) { a = b; t = performance.now(); }
    }
    return JSON.parse(a);
  };
  // compara campo a campo: a ordem das chaves muda na ida e volta entre o navegador e o Python
  const difere = (a) => {
    const b = retrato(), x = [...a.abertos].sort().join(), y = [...b.abertos].sort().join();
    return x !== y || (a.modo ?? null) !== (b.modo ?? null) || a.hash !== b.hash || Object.keys({ ...a.botoes, ...b.botoes }).some((k) => a.botoes[k] !== b.botoes[k]);
  };
  return { visivel, tocavel, alcanca, abertos, retrato, parado, difere };
})();
"""


def ajuda(page):
    page.evaluate(JS)


def ids_dos_botoes(page) -> list[str]:
    return page.evaluate("[...document.querySelectorAll('[id^=btn-]')].map((b) => b.id)")


# ------------------------------------------------------------------------------------------------ abertura
def test_abre_e_desenha_o_mapa(site):
    p = site.page
    assert p.evaluate("window.__app.extensions.length") > 5, "poucas extensões carregadas"
    assert p.evaluate("performance.getEntriesByType('resource').some((r) => r.name.includes('/data/pack/'))") == ("com_pacote" in _variante(site))
    # o mapa tem muitas cores: um canvas vazio ou de uma cor só reprova
    cores = p.evaluate("""() => { const c = document.getElementById('map'), t = document.createElement('canvas'); t.width = 80; t.height = 80;
        const x = t.getContext('2d'); x.drawImage(c, 0, 0, 80, 80); const d = x.getImageData(0, 0, 80, 80).data, s = new Set();
        for (let i = 0; i < d.length; i += 4) s.add((d[i] >> 4) << 8 | (d[i + 1] >> 4) << 4 | d[i + 2] >> 4); return s.size; }""")
    assert cores > 20, f"o mapa parece vazio ({cores} cores)"
    # nada empurra a página para o lado
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "a página rola para o lado"


def _variante(site) -> str:
    from conftest import _abertos
    return next(k[0] for k, v in _abertos.items() if v is site)


# ------------------------------------------------------------------------------------------------ lentes
def test_todas_as_lentes(site):
    """Cada lente de lenses.json, uma a uma: escolhe, espera os valores e confere com o arquivo original."""
    p = site.page
    original = json.loads((ROOT / "web/data/lenses.json").read_text(encoding="utf-8"))["lenses"]
    ids = p.evaluate("window.__app.data.lenses.lenses.map((l) => l.id)")
    assert ids == [x["id"] for x in original]
    ruins = p.evaluate("""async (alvo) => {
        const app = window.__app, ruins = [];
        const espera = async (f, ms) => { const t = performance.now(); while (!f()) { if (performance.now() - t > ms) return false; await new Promise(requestAnimationFrame); } return true; };
        for (const [id, n, soma] of alvo) {
          app.setLens(id);
          if (!await espera(() => app.state.lens?.id === id && Array.isArray(app.state.lens.values), 15000)) { ruins.push(`${id}: não carregou`); continue; }
          await new Promise(requestAnimationFrame);
          const v = app.state.lens.values.filter((x) => x != null);
          const s = v.reduce((a, x) => a + (typeof x === "number" ? x : 0), 0);
          if (v.length !== n || Math.abs(s - soma) > 1e-6 * Math.max(1, Math.abs(soma))) ruins.push(`${id}: valores diferentes do arquivo`);
          const leg = document.getElementById("legend");
          if (!leg || leg.hidden || !leg.textContent.trim()) ruins.push(`${id}: sem legenda`);
        }
        app.setLens(null);
        return ruins; }""", [[x["id"], sum(v is not None for v in x["values"]), sum(v for v in x["values"] if isinstance(v, (int, float)))] for x in original])
    assert not ruins, "\n".join(ruins)


# ------------------------------------------------------------------------------------------------ botões
def fecha(page, bid: str, antes: dict) -> bool:
    """Tenta fechar como uma pessoa faria: Esc, o botão Fechar do painel, o mesmo botão de novo."""
    fechou = """([id, antes]) => { const a = window.__t.retrato(), b = document.getElementById(id);
        return !a.modo && a.abertos.every((x) => antes.abertos.includes(x) || x === 'legend') && b?.getAttribute('aria-expanded') !== 'true'; }"""

    def espera():
        try:
            page.wait_for_function(fechou, arg=[bid, antes], timeout=1200)
            return True
        except Exception:  # noqa: BLE001
            return False
    for tentativa in ("esc", "esc", "x", "botao"):
        if tentativa == "esc":
            page.keyboard.press("Escape")
        elif tentativa == "x":
            page.evaluate("""(antes) => { for (const e of document.querySelectorAll('[aria-label^=Fechar],[data-close]'))
                if (window.__t.visivel(e)) { e.click(); break; } }""", antes)
        else:
            page.evaluate("(id) => document.getElementById(id).click()", bid)
        if espera():
            return True
    return False


def test_todos_os_botoes_abrem_e_fecham(site):
    """Todo botão com id btn-*, esteja solto ou dentro de um menu: o clique faz algo e dá para voltar atrás."""
    p = site.page
    site.recomeca()
    ajuda(p)
    ids = ids_dos_botoes(p)
    assert len(ids) >= 10, f"só {len(ids)} botões encontrados"
    ruins = []
    for bid in ids:
        # escondido de propósito neste tamanho de tela (o próprio botão com display:none), ou link comum
        if p.evaluate("(id) => { const b = document.getElementById(id); return !b || b.tagName === 'A' || getComputedStyle(b).display === 'none'; }", bid):
            continue
        if bid == "btn-inicio":  # com o Brasil inteiro à vista ele não muda nada; tem teste próprio logo abaixo
            continue
        antes = p.evaluate("window.__t.parado()")
        n = len(site.problemas)
        p.evaluate("(id) => document.getElementById(id).click()", bid)
        try:
            p.wait_for_function("(a) => window.__t.difere(a)", arg=antes, timeout=8000)
        except Exception:  # noqa: BLE001
            ruins.append(f"{bid}: o clique não fez nada")
            continue
        p.wait_for_timeout(350)  # deixa o conteúdo do painel carregar (e errar, se for o caso)
        alterna = p.evaluate("(id) => document.getElementById(id)?.hasAttribute('aria-pressed') && !document.getElementById(id).hasAttribute('aria-expanded')", bid)
        if alterna and not p.evaluate("(a) => window.__app.mode || window.__t.abertos().some((x) => !a.abertos.includes(x))", antes):
            p.evaluate("(id) => document.getElementById(id).click()", bid)  # liga/desliga simples: volta com outro clique
        elif not fecha(p, bid, antes):
            ruins.append(f"{bid}: abriu, mas não fechou ({[x for x in p.evaluate('window.__t.abertos()') if x not in antes['abertos']]})")
            site.recomeca()
            ajuda(p)
        ruins += [f"{bid}: {x}" for x in site.problemas[n:]]
    assert not ruins, "\n".join(ruins)


def test_marca_volta_ao_brasil_inteiro(site):
    """Com o mapa aproximado, clicar na marca mostra o Brasil inteiro de novo."""
    p = site.page
    site.recomeca()
    zoom = "() => window.__app.cam.scale"
    p.wait_for_timeout(600)
    inicio = p.evaluate(zoom)
    p.evaluate("window.__app.municipio.set('5103403', { origem: 'teste' })")
    p.mouse.move(200, 400)
    for _ in range(6):
        p.mouse.wheel(0, -400)
        p.wait_for_timeout(80)
    p.wait_for_function("(z) => window.__app.cam.scale > z * 1.3", arg=inicio, timeout=6000)
    p.evaluate("document.getElementById('btn-inicio').click()")
    p.wait_for_function("(z) => Math.abs(window.__app.cam.scale / z - 1) < 0.1", arg=inicio, timeout=8000)


def test_botoes_do_topo_alcancaveis(site):
    """Nenhum botão pode ficar fora da tela sem forma de chegar nele: ou está à vista, ou numa área que rola, ou dentro
    de um menu cujo botão está à vista (até dois níveis: menu do celular → grupo)."""
    p = site.page
    site.recomeca()
    convite = p.get_by_role("button", name="Explorar o mapa")  # cartão da primeira visita: dispensável, cobre o mapa
    if convite.count() and convite.first.is_visible():
        convite.first.click()
        p.wait_for_timeout(300)
    ajuda(p)
    ids = p.evaluate("[...document.querySelectorAll('[id^=btn-]')].filter((b) => getComputedStyle(b).display !== 'none').map((b) => b.id)")
    achados = set(p.evaluate("(ids) => ids.filter((i) => window.__t.alcanca(document.getElementById(i)))", ids))

    def abridores():
        return p.evaluate("""() => [...document.querySelectorAll('button[aria-haspopup],button[aria-expanded],summary')]
            .filter((b) => b.getAttribute('aria-expanded') !== 'true' && window.__t.alcanca(b))
            .map((b) => { if (!b.dataset.t) b.dataset.t = String(Math.random()).slice(2); return b.dataset.t; })""")

    def explora(nivel):
        for t in abridores():
            if set(ids) <= achados:
                return
            if t in vistos:
                continue
            vistos.add(t)
            p.evaluate("(t) => document.querySelector(`[data-t=\"${t}\"]`)?.click()", t)
            p.wait_for_timeout(250)
            achados.update(p.evaluate("(ids) => ids.filter((i) => { const b = document.getElementById(i); return b && window.__t.alcanca(b); })", ids))
            if nivel < 2 and p.evaluate("(t) => document.querySelector(`[data-t=\"${t}\"]`)?.getAttribute('aria-haspopup') !== 'dialog'", t):
                explora(nivel + 1)
            p.keyboard.press("Escape")
            p.wait_for_timeout(120)
    vistos: set = set()
    explora(1)
    fora = [i for i in ids if i not in achados]
    assert not fora, f"sem como alcançar em {site.tela}: {', '.join(fora)}"


test_botoes_do_topo_alcancaveis.so = PUBLICADO


# ------------------------------------------------------------------------------------------------ busca
def test_busca_um_municipio(site):
    """Digita o nome de um município que não é estandarte do mapa, escolhe o resultado e a câmera vai até ele."""
    p = site.page
    site.recomeca()
    nome = p.evaluate("""async () => { const c = await window.__app.loadCounties(), i = c.columns.indexOf('name'), k = c.columns.indexOf('population');
        const cid = new Set(window.__app.data.cities.map((x) => x.name)), quantos = {};
        for (const r of c.rows) quantos[r[i]] = (quantos[r[i]] || 0) + 1;
        return c.rows.filter((r) => !cid.has(r[i]) && quantos[r[i]] === 1).sort((a, b) => b[k] - a[k])[20][i]; }""")
    campo = p.locator("#search-input")
    if not campo.is_visible():  # no celular a busca pode ficar atrás de um botão
        p.locator("[aria-label*=usca i]:visible").first.click()
    campo.click()
    campo.press_sequentially(nome, delay=15)
    achado = p.locator("[role=option]:visible", has_text=nome).first
    achado.wait_for()
    antes = p.evaluate("[window.__app.cam.x, window.__app.cam.y, window.__app.cam.scale]")
    achado.click()
    p.wait_for_function("(a) => Math.abs(window.__app.cam.x - a[0]) + Math.abs(window.__app.cam.y - a[1]) + Math.abs(window.__app.cam.scale - a[2]) > 0.01", arg=antes)
    p.wait_for_timeout(900)
    p.keyboard.press("Escape")


test_busca_um_municipio.so = PUBLICADO + [("sem_pacote", "computador")]


# ------------------------------------------------------------------------------------------------ links
def test_link_profundo(site):
    """Um link compartilhado abre na lente e na cidade certas, e o endereço não se perde enquanto os dados chegam."""
    lentes = json.loads((ROOT / "web/data/lenses.json").read_text(encoding="utf-8"))["lenses"]
    grupos = {x["group"]: x["id"] for x in lentes}
    cidade = json.loads((ROOT / "web/data/cities.json").read_text(encoding="utf-8"))[3]["id"]
    p = site.nova()
    try:
        site.abre(f"#lens={list(grupos.values())[-1]}&city={cidade}", p)
        p.wait_for_function("(a) => window.__app.state.lens?.id === a[0] && window.__app.state.selectedCity?.id === a[1]", arg=[list(grupos.values())[-1], cidade])
        p.wait_for_timeout(900)
        assert "lens=" in p.evaluate("location.hash"), "o endereço perdeu a lente"
        if p.evaluate("!!window.__app.municipio"):  # município atual, quando o módulo existir
            geo = p.evaluate("window.__app.loadCounties().then((c) => String(c.rows[100][c.columns.indexOf('geoid')]))")
            p.goto("about:blank")
            site.abre(f"#municipio={geo}", p)
            p.wait_for_function("(g) => { const m = window.__app.municipio.get(); return String(m?.geoid ?? m) === g; }", arg=geo)
    finally:
        p.close()


test_link_profundo.so = PUBLICADO + [("sem_pacote", "computador")]


def test_link_do_municipio_com_internet_lenta(site):
    """O endereço não pode perder a chave do painel enquanto os módulos ainda baixam (já aconteceu no site no ar)."""
    p = site.page.context.new_page()
    try:
        p.route("**/js/ext/**", lambda r: (p.wait_for_timeout(120), r.continue_()))
        for chave in ("municipio", "gasto", "agro"):
            p.goto("about:blank")
            site.abre(f"#{chave}=5103403", page=p)
            p.wait_for_function("(k) => new URLSearchParams(location.hash.slice(1)).get(k) === '5103403' && window.__app.municipio.get() === '5103403'", arg=chave, timeout=15_000)
    finally:
        p.close()


test_link_do_municipio_com_internet_lenta.so = PUBLICADO


def test_paginas_e_links_internos(site):
    """As outras páginas (catálogo, sobre) abrem sem erro e nenhum link interno aponta para o vazio. O que só existe
    depois da publicação (api/v1) fica de fora."""
    faltam = []
    for f in sorted((ROOT / "web").glob("*.html")):
        if f.name == "index.html":
            continue
        p = site.nova()
        p.goto(site.url + f.name)
        p.wait_for_load_state("networkidle")
        assert p.evaluate("document.body.innerText.trim().length") > 200, f"{f.name} abriu vazia"
        for h in set(p.evaluate("[...document.querySelectorAll('a[href]')].map((a) => a.href)")):
            alvo = re.sub(r"[?#].*", "", h)
            if alvo.startswith(site.url) and "api/v1/" not in alvo:
                try:
                    urllib.request.urlopen(alvo, timeout=10).close()
                except OSError as e:
                    faltam.append(f"{f.name} → {alvo}: {e}")
        p.close()
    assert not faltam, "\n".join(faltam)


test_paginas_e_links_internos.so = PUBLICADO
