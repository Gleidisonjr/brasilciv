"""Gera as imagens do README e a imagem de compartilhamento (og-image) a partir do site local.

    pip install playwright pillow       # usa o Google Chrome instalado; sem ele: playwright install chromium
    python tools/screenshots.py         # todas
    python tools/screenshots.py mapa og # só algumas

Saída: docs/media/mapa.jpg, lente.jpg, cidade.jpg, celular.jpg e web/og-image.jpg (1200×630). Rode de novo sempre que a
interface mudar e OLHE o resultado antes de commitar. O script sobe o próprio servidor, numa porta livre.
"""

from __future__ import annotations

import functools
import http.server
import io
import shutil
import sys
import threading
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "docs" / "media"
CHROME = next((c for c in ("/usr/bin/google-chrome", shutil.which("google-chrome"), shutil.which("chromium")) if c and Path(c).exists()), None)
DESKTOP = {"viewport": {"width": 1440, "height": 860}, "device_scale_factor": 1.5}
CELULAR = {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "is_mobile": True, "has_touch": True}
CARTAO = {"viewport": {"width": 1200, "height": 630}, "device_scale_factor": 1}

# nome: (tela, endereço depois da /, largura final em px, destino)
IMAGENS = {
    "mapa": (DESKTOP, "", 1600, MEDIA / "mapa.jpg"),
    "lente": (DESKTOP, "#lens=income", 1200, MEDIA / "lente.jpg"),
    "cidade": (DESKTOP, "#city=RM07601", 1200, MEDIA / "cidade.jpg"),  # Cuiabá
    "celular": (CELULAR, "#lens=income", 520, MEDIA / "celular.jpg"),
    "og": (CARTAO, "#at=1450,2330,0.25", 1200, ROOT / "web" / "og-image.jpg"),
}

# cartão de compartilhamento: só o mapa (deslocado pelo #at= para a direita), com o nome do projeto à esquerda
CSS_OG = """
body > *:not(#map):not(#og-titulo) { display: none !important; }
#og-titulo { position: fixed; inset: 0; z-index: 99; padding: 0 0 0 64px; display: flex; flex-direction: column; justify-content: center;
  background: linear-gradient(90deg, rgba(15,24,34,.96) 0%, rgba(15,24,34,.88) 34%, rgba(15,24,34,0) 62%); color: #efe4c6; }
#og-titulo b { font: 600 84px Palatino, "Palatino Linotype", "Book Antiqua", Georgia, serif; color: #ecd08e; letter-spacing: .02em; }
#og-titulo span { font: 400 33px/1.35 -apple-system, "Segoe UI", Roboto, system-ui, sans-serif; max-width: 500px; margin-top: 14px; }
#og-titulo i { font: 400 22px -apple-system, "Segoe UI", Roboto, system-ui, sans-serif; color: #b9ab88; margin-top: 30px; }
"""
HTML_OG = "<b>brasilciv</b><span>Um dataset interativo do Brasil: {mun} municípios, {fontes} fontes públicas</span><i>gleidisonjr.github.io/brasilciv</i>"


class Quieto(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def servidor() -> tuple[http.server.ThreadingHTTPServer, str]:
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quieto, directory=str(ROOT / "web")))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_address[1]}/"


def pronto(pg) -> None:
    """Espera os dados, as extensões e as artes desenhadas em segundo plano."""
    pg.wait_for_function("() => window.__app?.data?.world && window.__app.extensions", timeout=60_000)
    pg.wait_for_function("() => !document.querySelector('#loading') || getComputedStyle(document.querySelector('#loading')).display === 'none'"
                         " || +getComputedStyle(document.querySelector('#loading')).opacity === 0", timeout=60_000)
    pg.wait_for_timeout(3500)


def numeros() -> dict:
    sys.path.insert(0, str(ROOT / "tools"))
    import numeros_docs as nd
    return {"mun": nd.valor("municipios"), "fontes": nd.valor("fontes")}


def main(quais: list[str]) -> int:
    ruins = [q for q in quais if q not in IMAGENS]
    if ruins:
        print("não conheço:", *ruins, "· opções:", *IMAGENS)
        return 2
    MEDIA.mkdir(parents=True, exist_ok=True)
    srv, base = servidor()
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=CHROME, args=["--hide-scrollbars"])
            for nome in quais or list(IMAGENS):
                tela, hash_, largura, destino = IMAGENS[nome]
                ctx = nav.new_context(locale="pt-BR", **tela)
                pg = ctx.new_page()
                pg.goto(base + hash_, wait_until="domcontentloaded")
                pronto(pg)
                if nome == "og":
                    pg.add_style_tag(content=CSS_OG)
                    pg.evaluate("h => { const d = document.createElement('div'); d.id = 'og-titulo'; d.innerHTML = h; document.body.append(d); }",
                                HTML_OG.format(**numeros()))
                    pg.wait_for_timeout(500)
                pg.mouse.move(2, tela["viewport"]["height"] - 2)
                im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
                if im.width != largura:
                    im = im.resize((largura, round(im.height * largura / im.width)), Image.LANCZOS)
                im.save(destino, quality=84, optimize=True, progressive=True)
                print(f"{destino.relative_to(ROOT)}  {im.width}×{im.height}  {destino.stat().st_size / 1e3:.0f} kB")
                ctx.close()
            nav.close()
    finally:
        srv.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
