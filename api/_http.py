import hmac, json, os


def ler(h, limite=12_000_000):
    n = int(h.headers.get("Content-Length") or 0)
    if n <= 0 or n > limite:
        raise ValueError("pedido vazio ou grande demais")
    return json.loads(h.rfile.read(n))


def responder(h, code, obj):
    b = json.dumps(obj, ensure_ascii=False).encode()
    h.send_response(code)
    h.send_header("Content-Type", "application/json; charset=utf-8")
    h.send_header("Cache-Control", "no-store")
    h.send_header("Content-Length", str(len(b)))
    h.end_headers()
    h.wfile.write(b)


def autorizado(h):
    """Protege a IA com a senha do app (variável APP_SENHA na Vercel), para ninguém gastar seus créditos."""
    senha = os.environ.get("APP_SENHA", "")
    if not senha:
        responder(h, 503, {"erro": "Configure a variável APP_SENHA na Vercel para liberar a IA."})
        return False
    if not hmac.compare_digest(h.headers.get("X-Senha", "").encode(), senha.encode()):
        responder(h, 401, {"erro": "senha"})
        return False
    return True
