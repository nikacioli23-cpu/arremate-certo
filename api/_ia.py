"""Avaliação de lotes com Claude. Usado pelo GitHub Actions (coleta/avaliar.py) e pelas funções da Vercel."""
import base64, io, json, re, urllib.request
import anthropic

MODELO = "claude-opus-5-5"
FOTOS_OK = "https://www.claudiokussleiloes.com.br/fotos/"
_client = None


def client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic(max_retries=4)  # lê ANTHROPIC_API_KEY
    return _client


def baixar(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def grade(urls, w=320, h=240):
    """Junta até 6 fotos numa imagem 3x2 (JPEG base64). Só aceita fotos do site do leiloeiro."""
    from PIL import Image
    ims = []
    for u in [u for u in urls if u.startswith(FOTOS_OK)][:6]:
        try:
            im = Image.open(io.BytesIO(baixar(u))).convert("RGB")
            im.thumbnail((w, h))
            ims.append(im)
        except Exception:
            pass
    if not ims:
        return None
    cols = 3
    rows = (len(ims) + cols - 1) // cols
    g = Image.new("RGB", (cols * w, rows * h), (20, 20, 20))
    for i, im in enumerate(ims):
        g.paste(im, ((i % cols) * w + (w - im.width) // 2, (i // cols) * h + (h - im.height) // 2))
    b = io.BytesIO()
    g.save(b, "JPEG", quality=72, optimize=True)
    return base64.standard_b64encode(b.getvalue()).decode()


def prompt(l, com_foto):
    fipe = l.get("fipe") or 0
    desc = " | ".join(x for x in [l.get("info"), l.get("desc") or l.get("obs")] if x) or "sem descrição; use o perfil típico de dano para essa condição"
    return f"""Você é um avaliador experiente de veículos de leilão no Brasil. Avalie este lote.
Lote:
- Tipo: {l.get('tipo') or 'Carro'}
- Veículo (como está no edital): {l.get('bruto') or l.get('modelo')} {l.get('anoTxt') or l.get('ano') or ''} (ano fabricação/modelo)
- Combustível: {l.get('comb') or 'não informado'}
- Quilometragem: {l.get('km') or 'não informada'}
- Valor FIPE: {fipe if fipe else 'desconhecido: pesquise na tabela FIPE atual (veiculos.fipe.org.br ou sites que a reproduzem) a versão mais próxima e use o valor dela'}
- Condição no leilão: {l.get('cond')}
- Descrição do edital: {desc}
- Itens: {', '.join(l.get('acess') or []) or 'não informado'}
- Leilão em Curitiba/PR.
{'- A imagem anexada junta até 6 fotos do lote (frente, laterais, traseira, interior, motor): examine cada uma e aponte todo dano visível.' if com_foto else ''}
Estime os custos para deixá-lo pronto para revenda em Curitiba, com preços de mercado atuais (peças paralelas ou originais de boa procedência, mão de obra de oficina independente). Se a foto não mostrar dano e o lote for recuperado de financiamento, considere revisão, pneus, polimento e pequenos reparos.
Responda SOMENTE com JSON neste formato, sem texto antes ou depois:
{{"fipe":number,"fipe_versao":"versão FIPE usada","fipe_fonte":"URL da fonte ou vazio","resumo":"2 a 3 frases sobre o estado e a recomendação","desvalorizacao_leilao_pct":number (quanto abaixo da FIPE um veículo assim, com histórico de leilão nessa condição, é revendido em Curitiba depois de pronto),"reparos":[{{"item":"peça ou parte do veículo","categoria":"Funilaria"|"Pintura"|"Mecânica"|"Elétrica"|"Vidros"|"Pneus e rodas"|"Interior"|"Revisão"|"Estética","o_que_fazer":"trocar, reparar, pintar, revisar...","custo_peca":number,"custo_mao":number}}] (um item por reparo, incluindo revisão básica e itens de segurança),"conferir":[string] (o que não dá para ver nas fotos e deve ser checado na visitação, como motor, câmbio, chaves, airbag),"imprevistos_pct":number entre 10 e 30,"ipva_debitos":number,"riscos":[string],"confianca":"baixa"|"média"|"alta"}}"""


def _json(txt):
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        raise ValueError("a IA não devolveu JSON")
    return json.loads(m.group(0))


def avaliar(l, imagem_b64=None, media_type="image/jpeg"):
    """Devolve o dicionário da avaliação. imagem_b64: grade pronta; se None, monta a partir de l['fotos']."""
    if imagem_b64 is None and l.get("fotos"):
        imagem_b64 = grade(l["fotos"])
    content = []
    if imagem_b64:
        content.append({"type": "image", "source": {"type": "base64", "media_type": media_type, "data": imagem_b64}})
    content.append({"type": "text", "text": prompt(l, bool(imagem_b64))})
    messages = [{"role": "user", "content": content}]
    tools = [] if l.get("fipe") else [{"type": "web_search_20260318", "name": "web_search", "max_uses": 4}]
    for _ in range(4):
        r = client().beta.messages.create(
            model=MODELO,
            max_tokens=8000,
            thinking={"type": "adaptive"},
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            tools=tools,
            messages=messages,
        )
        if r.stop_reason == "pause_turn":  # busca na web ainda em andamento
            messages.append({"role": "assistant", "content": r.content})
            continue
        if r.stop_reason == "refusal":
            raise RuntimeError("a IA recusou avaliar este lote")
        txt = "".join(b.text for b in r.content if b.type == "text")
        a = _json(txt)
        a["_modelo"] = r.model
        return a
    raise RuntimeError("a avaliação não terminou")


def conversar(msgs, sistema):
    """Consultor: devolve o texto da resposta."""
    r = client().beta.messages.create(
        model=MODELO,
        max_tokens=4000,
        thinking={"type": "adaptive"},
        output_config={"effort": "low"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=sistema,
        messages=msgs,
    )
    if r.stop_reason == "refusal":
        return "Não consigo responder essa pergunta."
    return "".join(b.text for b in r.content if b.type == "text")
