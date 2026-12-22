"""Teste funcional do site com Playwright (desktop 1366x768 e celular 390x844).

  - abre cada lente pela URL (#lens=<id>, numa página só, trocando o hash) e confere que o mapa mudou para ela;
  - abre algumas lentes direto pelo link (página nova com #lens=<id>) e confere que o hash continua com a lente;
  - clica em todos os botões do topo (abre e fecha cada painel);
  - confere que os dados em memória (todas as lentes com valores, counties) são iguais aos JSON originais;
  - falha se houver erro de console, exceção ou resposta HTTP >= 400.
Erros de hosts externos bloqueados neste ambiente (cdn.jsdelivr.net, usado pelo DuckDB do painel Pergunte) são
listados à parte: no site publicado eles carregam.

Uso: python tools/desempenho/testa_site.py <url base> [--saida pasta_de_screenshots]
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

CHROME = "/usr/bin/google-chrome"
EXTERNOS = ("cdn.jsdelivr.net", "ERR_TUNNEL_CONNECTION_FAILED", "duckdb")

IGUAIS = r"""async () => {
  const canon = (o) => JSON.stringify(o, (k, v) => (v && typeof v === "object" && !Array.isArray(v)
    ? Object.fromEntries(Object.keys(v).sort().map((x) => [x, v[x]])) : v));
  await window.__app.ensureLenses();
  const counties = await window.__app.loadCounties();
  const ol = await (await fetch("data/lenses.json")).json();
  const oc = await (await fetch("data/counties.json")).json();
  const out = { lenses: canon(window.__app.data.lenses) === canon(ol), counties: canon(counties) === canon(oc) };
  for (const n of ["world", "cities", "nation", "sources", "resources", "states"]) {
    const o = await (await fetch(`data/${n}.json`)).json();
    out[n] = canon(window.__app.data[n]) === canon(o);
  }
  for (const n of ["timeseries", "agro", "comex", "regional_mun", "receitas", "demografia_piramides"]) {
    const d = await window.__app.loadData(n);
    const o = await (await fetch(`data/${n}.json`)).json();
    // alguns painéis acrescentam campos próprios ao objeto (ex.: agro: ci, byGeo): compara só as chaves do arquivo
    const so = (x) => (x && typeof x === "object" && !Array.isArray(x) ? Object.fromEntries(Object.keys(o).map((k) => [k, x[k]])) : x);
    out[n] = canon(so(d)) === canon(o);
  }
  return out;
}"""


async def rodada(pw, url, vp, nome, shots):
    b = await pw.chromium.launch(executable_path=CHROME)
    ctx = await b.new_context(viewport=vp, device_scale_factor=1, is_mobile=vp["width"] < 500, has_touch=vp["width"] < 500)
    page = await ctx.new_page()
    erros, externos, http = [], [], []

    def console(m):
        if m.type == "error":
            (externos if any(x in m.text for x in EXTERNOS) else erros).append(m.text)
    page.on("console", console)
    page.on("pageerror", lambda e: (externos if any(x in str(e) for x in EXTERNOS) else erros).append(f"exceção: {e}"))
    page.on("response", lambda r: http.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    page.on("requestfailed", lambda r: (externos if any(x in r.url for x in EXTERNOS) else erros).append(f"falhou {r.url} {r.failure}"))
    await page.goto(url)
    await page.wait_for_function("!document.getElementById('loading') && window.__app", timeout=120_000)
    await page.wait_for_timeout(800)
    if shots:
        await page.screenshot(path=str(Path(shots) / f"{nome}-abertura.png"))
    ids = await page.evaluate("window.__app.data.lenses.lenses.map((l) => l.id)")
    ruins = []
    for lid in ids:
        await page.evaluate("(id) => { location.hash = 'lens=' + encodeURIComponent(id); }", lid)
        try:
            await page.wait_for_function("(id) => window.__app.state.lens && window.__app.state.lens.id === id && Array.isArray(window.__app.state.lens.values)",
                                         arg=lid, timeout=30_000)
        except Exception:
            ruins.append(lid)
    if shots:
        await page.evaluate("location.hash = 'lens=idhm'")
        await page.wait_for_timeout(600)
        await page.screenshot(path=str(Path(shots) / f"{nome}-lente-idhm.png"))
    await page.evaluate("location.hash = ''")
    await page.wait_for_timeout(300)
    botoes = await page.evaluate("[...document.querySelectorAll('#topbar .tb-buttons button')].map((b) => b.id).filter(Boolean)")
    for bid in botoes:
        await page.evaluate("(id) => document.getElementById(id).click()", bid)
        await page.wait_for_timeout(900)
        if shots and bid in ("btn-dados", "btn-timeline"):
            await page.screenshot(path=str(Path(shots) / f"{nome}-{bid}.png"))
        await page.keyboard.press("Escape")
        await page.evaluate("window.__app.mode && window.__app.setMode(null)")
        await page.wait_for_timeout(200)
    # painel Dados com uma lente cruzada usa todas as lentes; dados em memória iguais aos originais
    iguais = await page.evaluate(IGUAIS)
    # link direto com lente: o hash não pode perder a lente enquanto os valores chegam
    links = {}
    for lid in ("idhm", "forest", "ideb_2023"):
        if lid not in ids:
            continue
        p2 = await ctx.new_page()
        p2.on("console", console)
        p2.on("pageerror", lambda e: (externos if any(x in str(e) for x in EXTERNOS) else erros).append(f"exceção: {e}"))
        await p2.goto(url + f"#lens={lid}")
        await p2.wait_for_function("(id) => window.__app && window.__app.state.lens && window.__app.state.lens.id === id", arg=lid, timeout=60_000)
        await p2.wait_for_timeout(700)
        links[lid] = await p2.evaluate("location.hash")
        await p2.close()
    await b.close()
    return {"lentes": len(ids), "lentes_com_falha": ruins, "botoes": botoes, "erros": erros, "http_erros": http,
            "externos_bloqueados": len(externos), "dados_iguais": iguais, "links": links}


async def main():
    url = sys.argv[1]
    shots = sys.argv[sys.argv.index("--saida") + 1] if "--saida" in sys.argv else None
    if shots:
        Path(shots).mkdir(parents=True, exist_ok=True)
    ok = True
    async with async_playwright() as pw:
        for nome, vp in (("desktop", {"width": 1366, "height": 768}), ("celular", {"width": 390, "height": 844})):
            r = await rodada(pw, url, vp, nome, shots)
            falhou = r["lentes_com_falha"] or r["erros"] or r["http_erros"] or not all(r["dados_iguais"].values()) \
                or any("lens=" not in h for h in r["links"].values())
            ok &= not falhou
            print(nome, "OK" if not falhou else "FALHOU", r)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    asyncio.run(main())
