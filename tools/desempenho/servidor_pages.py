"""Servidor estático que imita o GitHub Pages nas medições de desempenho.

O `python -m http.server` não comprime nada; o GitHub Pages comprime com gzip os tipos de texto (HTML, CSS, JS, JSON,
SVG) e NÃO comprime binários (Parquet, imagens). Também manda ETag e `Cache-Control: max-age=600`. Este servidor faz o
mesmo, para que as medições "antes" e "depois" reflitam o site publicado.

O caminho /__contador[?zera] devolve (e zera) os bytes e requisições servidos, para a medição.

Uso: python tools/desempenho/servidor_pages.py <pasta web> <porta>
"""
from __future__ import annotations

import gzip
import hashlib
import json
import threading
import mimetypes
import sys
from functools import lru_cache
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

GZIP_TYPES = ("text/", "application/json", "application/javascript", "text/javascript", "image/svg+xml",
              "application/manifest+json")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("application/json", ".json")
mimetypes.add_type("application/vnd.apache.parquet", ".parquet")
mimetypes.add_type("application/octet-stream", ".bin")


@lru_cache(maxsize=512)
def _load(path: str, mtime: float) -> tuple[bytes, bytes, str]:
    raw = Path(path).read_bytes()
    gz = gzip.compress(raw, compresslevel=6, mtime=0)
    etag = '"' + hashlib.md5(raw).hexdigest()[:16] + '"'
    return raw, gz, etag


CONTADOR = {"bytes": 0, "requisicoes": 0, "por_status": {}}
_LOCK = threading.Lock()


class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # conexões reaproveitadas, como num servidor de verdade

    def log_message(self, *a):  # silencioso
        pass

    def send_response(self, code, message=None):
        with _LOCK:
            CONTADOR["requisicoes"] += 1
            CONTADOR["por_status"][str(code)] = CONTADOR["por_status"].get(str(code), 0) + 1
        super().send_response(code, message)

    def end_headers(self):
        with _LOCK:
            CONTADOR["bytes"] += sum(len(h) for h in getattr(self, "_headers_buffer", []))
        super().end_headers()

    def do_GET(self):  # noqa: N802
        if "/__contador" in self.path:  # medição: bytes e requisições servidos desde o último zero
            with _LOCK:
                body = json.dumps(CONTADOR).encode()
                if "zera" in self.path:
                    CONTADOR.update(bytes=0, requisicoes=0, por_status={})
            self.send_response_only(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            super().end_headers()
            self.wfile.write(body)
            return
        path = self.translate_path(self.path)
        p = Path(path)
        if p.is_dir():
            p = p / "index.html"
        if not p.is_file():
            self.send_error(404)
            return
        raw, gz, etag = _load(str(p), p.stat().st_mtime)
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "max-age=600")
            self.end_headers()
            return
        use_gz = ctype.startswith(GZIP_TYPES) and "gzip" in (self.headers.get("Accept-Encoding") or "")
        body = gz if use_gz else raw
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("ETag", etag)
        self.send_header("Cache-Control", "max-age=600")
        if use_gz:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.end_headers()
        self.wfile.write(body)
        with _LOCK:
            CONTADOR["bytes"] += len(body)


def main() -> None:
    root, port = sys.argv[1], int(sys.argv[2])
    import functools
    srv = ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=root))
    srv.serve_forever()


if __name__ == "__main__":
    main()
