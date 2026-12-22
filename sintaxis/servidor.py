"""Servidor local (solo biblioteca estándar)."""
import json
import pathlib
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .analisis import analizar_texto, analizar_tokens
from .arbol import PREAMBULO

WEB = (pathlib.Path(__file__).resolve().parent.parent / "web").resolve()
TIPOS = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}


class Manejador(BaseHTTPRequestHandler):
    def _enviar(self, codigo, cuerpo, tipo="application/json"):
        b = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        ruta = self.path.split("?")[0]
        if ruta == "/api/preambulo":
            return self._enviar(200, {"preambulo": PREAMBULO, "cierre": "\n\\end{document}\n"})
        f = (WEB / (ruta.lstrip("/") or "index.html")).resolve()
        if WEB in f.parents and f.is_file() and f.suffix in TIPOS:
            return self._enviar(200, f.read_bytes(), TIPOS[f.suffix])
        self._enviar(404, {"error": "No encontrado"})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 200_000:
                return self._enviar(413, {"error": "El texto es demasiado largo."})
            d = json.loads(self.rfile.read(n) or b"{}")
            if self.path == "/api/analizar":
                texto = str(d.get("texto") or "").strip()
                if not texto:
                    return self._enviar(400, {"error": "Escribe una oración."})
                if len(texto) > 3000:
                    return self._enviar(400, {"error": "Máximo 3000 caracteres por análisis."})
                return self._enviar(200, analizar_texto(texto, d.get("idioma"), d.get("opciones")))
            if self.path == "/api/reanalizar":
                return self._enviar(200, analizar_tokens(d["tokens"], d["idioma"], d.get("opciones")))
            self._enviar(404, {"error": "No encontrado"})
        except (ValueError, KeyError) as e:
            self._enviar(400, {"error": str(e)})
        except Exception as e:
            traceback.print_exc()
            self._enviar(500, {"error": f"{type(e).__name__}: {e}"})

    def log_message(self, *a):
        pass


def servir(puerto=8765, abrir=True):
    for p in range(puerto, puerto + 20):      # si el puerto está ocupado, se prueba el siguiente
        try:
            s = ThreadingHTTPServer(("127.0.0.1", p), Manejador)
            break
        except OSError:
            continue
    else:
        raise SystemExit("No hay ningún puerto libre. Usa --puerto.")
    url = f"http://localhost:{p}"
    print(f"Analizador sintáctico en {url}  (Ctrl+C para salir)", flush=True)
    if abrir:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
