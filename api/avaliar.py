import os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(__file__))
import anthropic  # noqa: E402
from _http import autorizado, ler, responder  # noqa: E402
from _ia import avaliar  # noqa: E402

CAMPOS = ("id", "tipo", "modelo", "bruto", "ano", "anoTxt", "comb", "km", "fipe", "cond", "info", "obs", "desc", "acess", "fotos")


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if not autorizado(self):
            return
        try:
            d = ler(self)
            l = {k: d.get("lot", {}).get(k) for k in CAMPOS}
            img = d.get("imagem")
            if img and len(img) > 10_000_000:
                raise ValueError("imagem grande demais")
            responder(self, 200, avaliar(l, img or None))
        except anthropic.RateLimitError:
            responder(self, 429, {"erro": "rate_limited"})
        except anthropic.APIStatusError as e:
            responder(self, 502, {"erro": f"IA indisponível ({e.status_code})"})
        except Exception as e:
            responder(self, 400, {"erro": str(e)[:300]})
