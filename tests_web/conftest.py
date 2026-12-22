"""Teste do site num navegador de verdade (Chrome, por Playwright).

    pip install -r tests_web/requirements.txt
    python -m pytest tests_web            # usa o Chrome instalado (CHROME=/caminho) ou o do playwright install

Monta duas cópias do site numa pasta temporária, uma lendo web/data/*.json direto e outra com o pacote de carregamento
rápido (web/data/pack, como no site publicado), e abre as duas em tela de computador e de celular. Os testes olham só o
comportamento (abriu, fechou, carregou), não textos nem posições, para não quebrarem a cada mudança visual.
Quando um teste falha, a tela daquele momento fica em tests_web/_falhas/.
"""
from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FALHAS = Path(__file__).with_name("_falhas")
TELAS = {"computador": {"viewport": {"width": 1366, "height": 768}},
         "celular": {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}}
# Biblioteca externa que o painel "Pergunte" busca num CDN: fora do nosso controle (e bloqueada em algumas redes).
EXTERNO = re.compile(r"jsdelivr|duckdb", re.I)


def chrome() -> str | None:
    for c in (os.environ.get("CHROME"), "/usr/bin/google-chrome", "/usr/bin/chromium"):
        if c and Path(c).exists():
            return c
    return None  # o Chromium do `playwright install`


@pytest.fixture(scope="session")
def sites(tmp_path_factory):
    """{variante: url}: 'com_pacote' (como publicado) e 'sem_pacote' (só os JSON)."""
    base = tmp_path_factory.mktemp("site")
    procs, urls = [], {}
    for nome in ("com_pacote", "sem_pacote"):
        d = base / nome
        shutil.copytree(ROOT / "web", d, ignore=lambda p, n: {"pack", "dev"} & set(n) | ({"v1"} & set(n) if Path(p).name == "api" else set()))
        if nome == "com_pacote":  # no deploy a API é gerada antes do pacote; o site só lê o índice
            indice = ROOT / "web" / "api" / "v1" / "index.json"
            if not indice.exists():
                subprocess.run([sys.executable, str(ROOT / "pipeline_br" / "api_br.py")], check=True)
            (d / "api" / "v1").mkdir(parents=True, exist_ok=True)
            shutil.copy(indice, d / "api" / "v1" / "index.json")
        extra = [] if nome == "com_pacote" else ["--limpa-html"]
        subprocess.run([sys.executable, str(ROOT / "pipeline_br" / "empacota_br.py"), str(d), *extra], check=True)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            porta = s.getsockname()[1]
        procs.append(subprocess.Popen([sys.executable, str(ROOT / "tools" / "desempenho" / "servidor_pages.py"), str(d), str(porta)]))
        urls[nome] = f"http://127.0.0.1:{porta}/"
    for u in urls.values():
        for _ in range(100):
            try:
                urllib.request.urlopen(u, timeout=5).close()
                break
            except OSError:
                time.sleep(0.1)
    yield urls
    for p in procs:
        p.terminate()


@pytest.fixture(scope="session")
def navegador():
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=chrome())
        yield b
        b.close()


class Site:
    """Um site aberto num tamanho de tela, com a lista de problemas que o navegador relatou."""

    def __init__(self, navegador, url: str, tela: str):
        self.url, self.tela, self.problemas = url, tela, []
        self.ctx = navegador.new_context(**TELAS[tela], locale="pt-BR", timezone_id="America/Sao_Paulo")
        self.ctx.set_default_timeout(20_000)
        self.page = self.nova()

    def nova(self):
        p = self.ctx.new_page()
        p.on("console", self._console)
        p.on("pageerror", lambda e: self._anota(f"exceção: {e}"))
        p.on("response", lambda r: self._anota(f"HTTP {r.status}: {r.url}") if r.status >= 400 and self._nosso(r.url) else None)
        # troca de página cancela o que ainda baixava (ERR_ABORTED): não é defeito
        p.on("requestfailed", lambda r: self._anota(f"não carregou {r.url}: {r.failure}")
             if self._nosso(r.url) and "ERR_ABORTED" not in str(r.failure) else None)
        return p

    def _nosso(self, url):
        return urlparse(url).hostname in ("127.0.0.1", "localhost")

    def _anota(self, t):
        if not EXTERNO.search(t):
            self.problemas.append(t[:600])

    def _console(self, m):
        origem = (m.location or {}).get("url", "")
        if m.type == "error" and (not origem or self._nosso(origem)) and not EXTERNO.search(origem):
            self._anota(f"console: {m.text} ({origem})")

    def abre(self, hash_="", page=None):
        p = page or self.page
        p.goto(self.url + hash_)
        # o aviso #loading some (removido ou escondido) e o objeto do site existe, com as extensões instaladas
        p.wait_for_function("""() => { const l = document.getElementById('loading');
            return window.__app && window.__app.extensions && (!l || l.hidden || getComputedStyle(l).display === 'none' || getComputedStyle(l).opacity === '0'); }""",
                            timeout=90_000)
        return p

    def recomeca(self):
        """Volta a um estado limpo: sem painel, modo, lente nem tour."""
        self.abre()
        self.page.wait_for_timeout(500)
        for _ in range(2):
            self.page.keyboard.press("Escape")
        self.page.wait_for_timeout(200)


_abertos: dict = {}


@pytest.fixture(scope="session")
def _fabrica(sites, navegador):
    def pega(variante, tela):
        if (variante, tela) not in _abertos:
            s = Site(navegador, sites[variante], tela)
            s.recomeca()
            _abertos[variante, tela] = s
        return _abertos[variante, tela]
    yield pega
    for s in _abertos.values():
        s.ctx.close()


def pytest_generate_tests(metafunc):
    if "site" in metafunc.fixturenames:
        so = getattr(metafunc.function, "so", None)
        casos = so or [("com_pacote", "computador"), ("com_pacote", "celular"), ("sem_pacote", "computador"), ("sem_pacote", "celular")]
        metafunc.parametrize("site", casos, indirect=True, ids=lambda c: "-".join(c))


@pytest.fixture
def site(request, _fabrica):
    s = _fabrica(*request.param)
    s.problemas.clear()
    yield s
    assert not s.problemas, "o navegador relatou problemas:\n" + "\n".join(dict.fromkeys(s.problemas))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    r = (yield).get_result()
    if r.failed or getattr(r, "wasxfail", None):
        s = item.funcargs.get("site")
        if s:
            FALHAS.mkdir(exist_ok=True)
            nome = re.sub(r"[^\w-]+", "_", item.name)
            for k, p in enumerate(s.ctx.pages):
                try:
                    p.screenshot(path=str(FALHAS / f"{nome}-{r.when}{'' if k == 0 else k}.png"))
                except Exception:  # noqa: BLE001  página já fechada
                    pass
