"""Mede o carregamento do site (antes × depois) com Playwright + Chrome, em perfil limpo.

Para cada cenário de rede (sem limite e "4G rápido": 9 Mbps de descida, 1,5 Mbps de subida, 170 ms de latência, via
CDP Network.emulateNetworkConditions) roda N vezes e guarda a mediana de:
  - tempo até o mapa: do início da navegação até o aviso "Explorando o território…" sumir e o canvas ser desenhado
    (dois quadros de animação depois que o aviso sai);
  - bytes transferidos e nº de requisições até o mapa (Resource Timing da página) e no total (até a rede ficar
    parada 2 s), depois de abrir todos os painéis e na visita repetida (contados pelo servidor de teste, que também
    vê o que o Service Worker baixa);
  - memória JS (heap usado, CDP Runtime.getHeapUsage depois de coleta de lixo) com o mapa pronto e no fim;
  - tempo para abrir cada painel do topo e para trocar para algumas lentes;
  - visita repetida (mesmo perfil, recarregando a página) e revisita com o cache HTTP vencido (só o Service
    Worker guarda algo), abrindo o painel Dados.
O Service Worker fica bloqueado nas medições de 1ª visita: a limitação de rede da CDP não vale para ele.
Também registra o tamanho de cada arquivo de web/data (bruto e com gzip, que é o que o GitHub Pages envia para JSON).

Uso: python tools/desempenho/mede.py <url base> <pasta web> <saída.json> [--runs 5] [--rotulo antes]
O servidor deve imitar o Pages: tools/desempenho/servidor_pages.py.
"""
from __future__ import annotations

import argparse
import asyncio
import gzip
import json
import statistics
import time
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

CHROME = "/usr/bin/google-chrome"
REDES = {
    "sem_limite": None,
    "4g_rapido": {"offline": False, "latency": 170, "downloadThroughput": 9_000_000 / 8,
                  "uploadThroughput": 1_500_000 / 8},
}
LENTES_TESTE = ["idhm", "forest", "ideb_2023"]  # trocadas depois da abertura (se existirem)

INIT = r"""
(() => {
  performance.setResourceTimingBufferSize(2000);
  window.__perf = { mapReady: null, longtasks: [] };
  try {
    new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__perf.longtasks.push([e.startTime, e.duration]); })
      .observe({ type: "longtask", buffered: true });
  } catch (e) {}
  const check = () => {
    if (window.__perf.mapReady != null) return true;
    if (document.readyState !== "loading" && document.body && !document.getElementById("loading")) {
      requestAnimationFrame(() => requestAnimationFrame(() => {
        if (window.__perf.mapReady == null) {
          const res = performance.getEntriesByType("resource");
          window.__perf.mapReady = performance.now();
          window.__perf.resAtReady = res.length;
          window.__perf.bytesAtReady = res.reduce((s, e) => s + (e.transferSize || 0), 0)
            + (performance.getEntriesByType("navigation")[0]?.transferSize || 0);
        }
      }));
      return true;
    }
    return false;
  };
  const mo = new MutationObserver(() => { if (check()) mo.disconnect(); });
  document.addEventListener("DOMContentLoaded", () => { if (!check()) mo.observe(document.body, { childList: true, subtree: false }); });
})();
"""


class Rede:
    """Acompanha as requisições pela CDP (bytes, contagem, em voo, erros)."""

    def __init__(self):
        self.req = {}
        self.inflight = set()
        self.bytes = 0
        self.n = 0
        self.status = {}
        self.last = time.monotonic()
        self.falhas = []

    def attach(self, cdp):
        cdp.on("Network.requestWillBeSent", self._sent)
        cdp.on("Network.responseReceived", self._resp)
        cdp.on("Network.loadingFinished", self._done)
        cdp.on("Network.loadingFailed", self._fail)

    def _sent(self, e):
        rid = e["requestId"]
        if e["request"]["url"].startswith("data:"):
            return
        self.req[rid] = e["request"]["url"]
        self.inflight.add(rid)
        self.last = time.monotonic()

    def _resp(self, e):
        self.status[e["requestId"]] = (e["response"]["url"], e["response"]["status"], e["response"].get("fromDiskCache"),
                                       e["response"].get("fromServiceWorker"))

    def _done(self, e):
        rid = e["requestId"]
        if rid in self.inflight:
            self.inflight.discard(rid)
            self.bytes += e.get("encodedDataLength", 0)
            self.n += 1
        self.last = time.monotonic()

    def _fail(self, e):
        rid = e["requestId"]
        if rid in self.inflight:
            self.inflight.discard(rid)
            self.n += 1
            if not e.get("canceled"):
                self.falhas.append((self.req.get(rid), e.get("errorText")))
        self.last = time.monotonic()

    async def ociosa(self, quieto=2.0, maximo=120.0):
        t0 = time.monotonic()
        while time.monotonic() - t0 < maximo:
            if not self.inflight and time.monotonic() - max(self.last, t0) >= quieto:
                return True
            await asyncio.sleep(0.1)
        return False


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def contador(url, zera=False):
    """Bytes (corpo + cabeçalhos) e requisições que o servidor entregou: inclui o que o Service Worker baixa, que a
    CDP da página não vê."""
    with _OPENER.open(url + "__contador" + ("?zera" if zera else "")) as r:
        return json.loads(r.read())


async def heap(cdp, gc=True):
    if gc:
        await cdp.send("HeapProfiler.collectGarbage")
    h = await cdp.send("Runtime.getHeapUsage")
    return round(h["usedSize"] / 1e6, 2)


async def pronto_desde(page, t0):
    """ms desde t0 até a última resposta de rede ou tarefa longa iniciada depois de t0 (ou o fim síncrono do clique)."""
    return await page.evaluate("""(t0) => {
      let end = window.__perf.clickEnd || t0;
      for (const e of performance.getEntriesByType("resource")) if (e.startTime >= t0) end = Math.max(end, e.responseEnd);
      for (const [s, d] of window.__perf.longtasks) if (s + d >= t0) end = Math.max(end, s + d);
      return end - t0;
    }""", t0)


async def uma_rodada(pw, url, rede_cfg, viewport, medir_paineis=True):
    browser = await pw.chromium.launch(executable_path=CHROME, args=["--no-first-run", "--disable-extensions"])
    # Service Worker bloqueado: a limitação de rede da CDP vale só para a página, não para o worker, e a 1ª visita
    # tem de ser comparada nas mesmas condições. O ganho do Service Worker é medido à parte (revisita()).
    ctx = await browser.new_context(viewport=viewport, device_scale_factor=1, service_workers="block")
    await ctx.add_init_script(INIT)
    page = await ctx.new_page()
    erros = []
    page.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: erros.append(str(e)))
    cdp = await ctx.new_cdp_session(page)
    rede = Rede()
    rede.attach(cdp)
    await cdp.send("Network.enable")
    if rede_cfg:
        await cdp.send("Network.emulateNetworkConditions", rede_cfg)
    out = {}
    contador(url, zera=True)
    await page.goto(url, wait_until="commit")
    await page.wait_for_function("window.__perf && window.__perf.mapReady != null", timeout=180_000)
    p = await page.evaluate("window.__perf")
    out["tempo_ate_mapa_ms"] = round(p["mapReady"])
    out["bytes_ate_mapa"] = p["bytesAtReady"]
    out["requisicoes_ate_mapa"] = p["resAtReady"] + 1
    out["heap_mapa_mb"] = await heap(cdp)
    await rede.ociosa()
    c = contador(url)
    out["bytes_total"] = c["bytes"]
    out["requisicoes_total"] = c["requisicoes"]
    out["heap_ocioso_mb"] = await heap(cdp)
    lentes = {}
    for lid in LENTES_TESTE:
        ok = await page.evaluate("(id) => !!window.__app?.lensById?.get(id)", lid)
        if not ok:
            continue
        t0 = await page.evaluate("""(id) => { const t = performance.now(); window.__perf.clickEnd = null;
            window.__app.setLens(id); window.__perf.clickEnd = performance.now(); return t; }""", lid)
        await page.wait_for_function("(id) => window.__app.state.lens && window.__app.state.lens.id === id", arg=lid, timeout=60_000)
        await rede.ociosa(quieto=0.5)
        await page.evaluate("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))")
        lentes[lid] = round(await pronto_desde(page, t0))
    await page.evaluate("window.__app.setLens(null)")
    out["lentes_ms"] = lentes
    paineis = {}
    if medir_paineis:
        ids = await page.evaluate("[...document.querySelectorAll('#topbar .tb-buttons button.btn-ext')].map((b) => b.id).filter(Boolean)")
        for bid in ids:
            t0 = await page.evaluate("""(id) => { const t = performance.now(); window.__perf.clickEnd = null;
                document.getElementById(id).click(); window.__perf.clickEnd = performance.now(); return t; }""", bid)
            await rede.ociosa(quieto=0.6)
            await page.evaluate("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))")
            paineis[bid] = round(await pronto_desde(page, t0))
            await page.keyboard.press("Escape")
            await page.evaluate("window.__app.setMode && window.__app.mode && window.__app.setMode(null)")
            await page.wait_for_timeout(150)
        c = contador(url)
        out["bytes_com_paineis"] = c["bytes"]
        out["requisicoes_com_paineis"] = c["requisicoes"]
        out["heap_com_paineis_mb"] = await heap(cdp)
    out["paineis_ms"] = paineis
    # visita repetida: mesmo perfil, recarrega
    await page.evaluate("window.__perf.mapReady = null")
    contador(url, zera=True)
    await page.reload(wait_until="commit")
    await page.wait_for_function("window.__perf && window.__perf.mapReady != null", timeout=180_000)
    p = await page.evaluate("window.__perf")
    out["repetida_tempo_ate_mapa_ms"] = round(p["mapReady"])
    await rede.ociosa()
    c = contador(url)
    out["repetida_bytes_total"] = c["bytes"]
    out["repetida_requisicoes_total"] = c["requisicoes"]
    out["repetida_por_status"] = c["por_status"]
    out["http_erros"] = sorted({f"{s[1]} {s[0]}" for s in rede.status.values() if s[1] >= 400})
    out["falhas_rede"] = rede.falhas
    out["erros_console"] = erros
    await browser.close()
    return out


async def revisita(pw, url):
    """Volta ao site depois que o cache HTTP venceu (simulado limpando o cache do navegador, mas não o do Service
    Worker): abre o mapa e o painel Dados e conta o que o servidor entregou. Sem limite de rede."""
    browser = await pw.chromium.launch(executable_path=CHROME, args=["--no-first-run", "--disable-extensions"])
    ctx = await browser.new_context(viewport={"width": 1366, "height": 768})
    await ctx.add_init_script(INIT)
    page = await ctx.new_page()
    cdp = await ctx.new_cdp_session(page)
    rede = Rede()
    rede.attach(cdp)
    await cdp.send("Network.enable")

    async def abre():
        await page.wait_for_function("window.__perf && window.__perf.mapReady != null", timeout=180_000)
        await page.wait_for_function("!!document.getElementById('btn-dados')", timeout=60_000)
        await rede.ociosa(quieto=1.0)
        t0 = await page.evaluate("""() => { const t = performance.now(); window.__perf.clickEnd = null;
            document.getElementById('btn-dados').click(); window.__perf.clickEnd = performance.now(); return t; }""")
        await rede.ociosa(quieto=0.6)
        return round(await pronto_desde(page, t0))

    await page.goto(url, wait_until="commit")
    await page.wait_for_function("window.__perf && window.__perf.mapReady != null", timeout=180_000)
    await page.wait_for_timeout(2500)  # o Service Worker (se houver) assume a página
    await page.reload(wait_until="commit")
    await abre()
    await cdp.send("Network.clearBrowserCache")
    contador(url, zera=True)
    await page.reload(wait_until="commit")
    t = await abre()
    c = contador(url)
    await browser.close()
    return {"revisita_cache_vencido_dados_ms": t, "revisita_cache_vencido_bytes": c["bytes"],
            "revisita_cache_vencido_requisicoes": c["requisicoes"]}


def mediana(rodadas):
    """Mediana campo a campo (números e dicionários de números)."""
    res = {}
    for k, v in rodadas[0].items():
        if isinstance(v, (int, float)):
            res[k] = statistics.median([r[k] for r in rodadas])
        elif isinstance(v, dict) and all(isinstance(x, (int, float)) for x in v.values()):
            res[k] = {kk: statistics.median([r[k].get(kk, 0) for r in rodadas]) for kk in v}
    return res


def arquivos(web: Path):
    out = {}
    for f in sorted((web / "data").rglob("*")):
        if f.is_file():
            raw = f.read_bytes()
            gz = len(gzip.compress(raw, 6)) if f.suffix in (".json", ".js") else len(raw)
            out[str(f.relative_to(web))] = {"bytes": len(raw), "bytes_enviados_pages": gz,
                                           "gzip": f.suffix in (".json", ".js")}
    return out


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("web")
    ap.add_argument("saida")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--rotulo", default="")
    ap.add_argument("--redes", default=",".join(REDES), help="cenários de rede, separados por vírgula")
    ap.add_argument("--sem-paineis", action="store_true", help="não abre os painéis (medição rápida)")
    ap.add_argument("--viewport", default="1366x768", help="LxA; 390x844 simula um celular")
    a = ap.parse_args()
    doc = {"rotulo": a.rotulo, "data": time.strftime("%Y-%m-%d %H:%M"), "runs": a.runs, "url": a.url,
           "metodo": __doc__.strip().splitlines()[0], "redes": {k: v for k, v in REDES.items()},
           "viewport": a.viewport, "cenarios": {}}
    vw, vh = (int(x) for x in a.viewport.split("x"))
    async with async_playwright() as pw:
        for nome, cfg in REDES.items():
            if nome not in a.redes.split(","):
                continue
            rodadas = []
            for i in range(a.runs):
                r = await uma_rodada(pw, a.url, cfg, {"width": vw, "height": vh}, medir_paineis=not a.sem_paineis)
                if cfg is None and not a.sem_paineis:
                    r.update(await revisita(pw, a.url))
                print(nome, i, r["tempo_ate_mapa_ms"], r["bytes_ate_mapa"], r["bytes_total"], r["heap_ocioso_mb"],
                      r["erros_console"][:2], r["http_erros"][:3], flush=True)
                rodadas.append(r)
            doc["cenarios"][nome] = {"mediana": mediana(rodadas), "rodadas": rodadas}
    doc["arquivos_data"] = arquivos(Path(a.web))
    Path(a.saida).write_text(json.dumps(doc, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
