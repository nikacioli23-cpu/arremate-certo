import os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(__file__))
import anthropic  # noqa: E402
from _http import autorizado, ler, responder  # noqa: E402
from _ia import conversar  # noqa: E402

SISTEMA = ("Você é o consultor do Arremate Certo, especialista em leilões de veículos no Brasil (carros, motos e caminhões), "
           "com foco em Curitiba e região: avaliação de lotes, custos de conserto, taxas, documentação, monta, Detran-PR, revenda. "
           "Responda em português do Brasil, de forma direta e prática, com valores aproximados quando fizer sentido, e lembre de "
           "conferir o edital quando a resposta depender dele. Sem markdown pesado.")


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if not autorizado(self):
            return
        try:
            d = ler(self, 200_000)
            msgs = [{"role": m["role"], "content": str(m["content"])[:4000]}
                    for m in d.get("msgs", [])[-20:] if m.get("role") in ("user", "assistant") and m.get("content")]
            while msgs and msgs[0]["role"] != "user":
                msgs.pop(0)
            if not msgs:
                raise ValueError("sem pergunta")
            responder(self, 200, {"text": conversar(msgs, SISTEMA)})
        except anthropic.RateLimitError:
            responder(self, 429, {"erro": "rate_limited"})
        except anthropic.APIStatusError as e:
            responder(self, 502, {"erro": f"IA indisponível ({e.status_code})"})
        except Exception as e:
            responder(self, 400, {"erro": str(e)[:300]})
