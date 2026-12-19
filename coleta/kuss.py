"""Coleta os lotes dos próximos leilões do Claudio Kuss (Curitiba) e grava public/data/lots.json.
Usa só os endpoints públicos do site, com pausas entre as chamadas."""
import datetime, html, json, os, re, sys, time, urllib.parse, urllib.request, zoneinfo

B = "https://www.claudiokussleiloes.com.br"
UA = {"User-Agent": "Mozilla/5.0 (ArremateCerto coleta)"}
OUT = os.path.join(os.path.dirname(__file__), "..", "public", "data", "lots.json")


def get(url, data=None, ref=None):
    h = dict(UA)
    if ref:
        h["Referer"] = ref
    body = urllib.parse.urlencode(data).encode() if data else None
    for t in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, body, h), timeout=40) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:
            if t == 2:
                raise
            time.sleep(3)


def leiloes():
    """Lê a agenda: id, título, cidade, data, local e visitação de cada leilão."""
    pg = get(B + "/proximos-leiloes")
    out = []
    for bloco in re.split(r'<div class="panel panel-default">', pg)[1:]:
        m = re.search(r"relacao-foto/(\d+)", bloco)
        if not m:
            continue
        txt = lambda rx: (lambda x: html.unescape(re.sub("<[^>]+>", " ", x.group(1))).strip() if x else "")(re.search(rx, bloco, re.S))
        tit = txt(r'<h2 align="left">(.*?)</h2>')
        quando = txt(r'<h2 style="margin-bottom:20px">(.*?)</h2>')
        dm = re.search(r"(\d{2})/(\d{2})/(\d{4})\s*-\s*(\d{1,2}):(\d{2})", quando)
        out.append({
            "id": m.group(1), "nome": re.sub(r"\s+", " ", tit), "cidade": quando.split(":")[0].strip(),
            "data": f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}T{int(dm.group(4)):02d}:{dm.group(5)}:00-03:00" if dm else "",
            "dataTxt": f"{dm.group(1)}/{dm.group(2)}/{dm.group(3)} {dm.group(4)}:{dm.group(5)}" if dm else "",
            "local": re.sub(r"\s+", " ", txt(r"<b>Local:</b>(.*?)</p>")),
            "visitacao": re.sub(r"\s+", " ", txt(r"<b>Visita[^<]*</b>(.*?)</p>")),
        })
    return out


BR = {'VW':'Volkswagen','GM':'Chevrolet','CHEV':'Chevrolet','CHEVROLET':'Chevrolet','M BENZ':'Mercedes-Benz','MMC':'Mitsubishi','FIAT':'Fiat','FORD':'Ford','HONDA':'Honda','RENAULT':'Renault','HYUNDAI':'Hyundai','CITROEN':'Citroën','PEUGEOT':'Peugeot','TOYOTA':'Toyota','NISSAN':'Nissan','JEEP':'Jeep','YAMAHA':'Yamaha','SHINERAY':'Shineray','KIA':'Kia','AUDI':'Audi','BMW':'BMW','VOLVO':'Volvo','CHERY':'Chery','JAC':'JAC','BYD':'BYD','IVECO':'Iveco','SCANIA':'Scania','CHRYSLER':'Chrysler','SUZUKI':'Suzuki','LR':'Land Rover','KAWASAKI':'Kawasaki','DAFRA':'Dafra','TROLLER':'Troller','DODGE':'Dodge','SR':'Semirreboque'}
MOTOB = {'YAMAHA','SHINERAY','JTZ','KAWASAKI','DAFRA','HAOJUE','TRIUMPH','HARLEY','KTM','ROYAL','BAJAJ','MOTTU','AVELLOZ','VOLTZ'}
HM = re.compile(r'^(CG|CB|BIZ|POP|XRE|NXR|PCX|ADV|ELITE|LEAD|NC|CRF|XR|SH|FAN|TITAN|NX|CBR|XL)\b')


def tipo(b, m):
    if b in ('SR','XINLING','BASHAN') or re.search(r'JOHN|DEERE|DEREE|NEW HOLLAND|RANDON|FACCHINI|TRATOR|PULVERIZ|REBOQUE|EMPILH|RETRO|COLHEIT|MASSEY|MASEY|VALTRA|MARCHESAN|STOUT', b+' '+m): return 'Outros'
    if b == 'DAF': return 'Caminhão'
    if b in MOTOB or (b == 'HONDA' and HM.search(m)) or (b == 'SUZUKI' and re.match(r'(GSX|DL|BURGMAN|INTRUDER|YES|EN)', m)) or (b == 'BMW' and re.match(r'(G|F|R|S) ?\d{3}', m)): return 'Moto'
    if b in ('IVECO','SCANIA') and 'DAILY' not in m or re.search(r'\b\d{1,2}\.\d{3}\b|ACCELO|ATEGO|AXOR|ACTROS|CARGO|DELIVERY|CONSTELLATION|WORKER|\bFH\b|\bVM\b|\b\d{4}\b ?[A-Z]?$', m) and b in ('VW','M BENZ','FORD','VOLVO','IVECO','SCANIA'): return 'Caminhão'
    return 'Carro'


def money(s):
    s = (s or '').replace('.', '').replace(',', '.').strip()
    try: return round(float(s))
    except ValueError: return 0


def cond(d):
    inf = html.unescape(d.get('tblInformacoes') or '').upper(); tx = html.unescape(d.get('tblTxtInfo') or '').upper(); tr = (d.get('tblTransf') or '').upper()
    for k, v in [('GRANDE MONTA','Grande monta'),('MÉDIA MONTA','Média monta'),('MEDIA MONTA','Média monta'),('PEQUENA MONTA','Pequena monta'),('SUCATA','Sucata'),('SINISTR','Sinistro')]:
        if k in inf: return v
    if 'SUCATA' in tr: return 'Sucata'
    if 'OU SINISTRO' in tx: return 'Financiamento ou sinistro'
    if 'RECUPERADO DE FINANCIAMENTO' in tx: return 'Recuperado de financiamento'
    return 'Conforme edital'


limpa = lambda x, n: html.unescape(re.sub('<[^>]+>', ' ', x or '')).strip()[:n]


def coletar(L):
    lid = L["id"]; ref = f"{B}/relacao-foto/{lid}"
    lst, pag = [], 1
    while True:
        p = json.loads(get(B + "/json_edital.php", {"leilaoID": lid, "op": "P", "pag": pag, "loteado": "S", "pesq": ""}, ref) or "[]")
        if not p: break
        lst += p; pag += 1; time.sleep(0.4)
        if pag > 200: break
    if not lst: return []
    pg = get(f"{B}/lance/{lid}/{lst[0]['seq']}", ref=ref)
    ids = json.loads(re.search(r"var idArray=(\[.*?\]);", pg).group(1))
    R = []
    for l in lst:
        bem = l['bem'].strip()
        if bem == 'RETIRADO': continue
        s = l['seq']
        try:
            d = json.loads(get(B + "/json_lance_info_lote.php", {"op": "D", "leilaoID": lid, "le_id": ids[int(s) - 1], "loteado": "S"}, f"{B}/lance/{lid}/{s}"))
            d.pop('descGeral', None)
        except Exception:
            d = {}
        time.sleep(0.4)
        if d.get('retirado') in ('S', 1, '1'): continue
        b, _, m = bem.partition('/'); b = b.replace('IMP ', '').strip(); m = m.strip() or bem
        ano = (l.get('ano') or d.get('tblAno') or '').strip(); am = re.findall(r'\d{2,4}', ano)
        anoM = int(am[-1]) if am else 0
        if anoM and anoM < 100: anoM += 2000 if anoM <= 30 else 1900
        cl = d.get('cl_id'); nf = int(d.get('numFotos') or 0)
        fotos = [f"{B}/fotos/{cl}_{t}.jpg" for t in range(1, nf + 1)] if cl else []
        foto = l.get('foto') if (l.get('foto') or '').startswith(B) else (fotos[0] if fotos else '')
        marca = BR.get(b, b.title())
        R.append({'id': f'ck{lid}-{s}', 'lote': l['lote'], 'tipo': tipo(b, m), 'marca': marca, 'modelo': f'{marca} {m}'.strip(),
            'bruto': bem, 'ano': anoM, 'anoTxt': ano, 'comb': html.unescape(d.get('tblComb') or l.get('comb') or ''), 'cor': (d.get('tblCor') or '').title(),
            'lance': money(l.get('valor')), 'lances': bool(l.get('valor')), 'adm': money(d.get('tblDespAdm')), 'cond': cond(d),
            'transf': html.unescape((d.get('tblTransf') or '').strip()).title(), 'ipva': html.unescape(d.get('tblIPVA') or ''), 'doc': html.unescape(d.get('tblCRLV') or ''),
            'acess': d.get('Acessorios') or [], 'info': limpa(d.get('tblInformacoes'), 300), 'obs': limpa(d.get('tblTxtInfo'), 400),
            'nf': nf, 'foto': foto, 'fotos': fotos, 'url': f'{B}/lance/{lid}/{s}',
            'comit': {'aym': 'Santander', 'pan': 'Banco PAN', 'omn': 'Omni', 'ita': 'Itaú'}.get(re.sub(r'.*logo_(\w+)\.png', r'\1', l.get('logo', '')), ''),
            'video': ('https://youtu.be/' + l['linkVideo']) if l.get('linkVideo') else '', 'leiloeiro': 'Claudio Kuss Leilões', 'cidade': L['cidade'] or 'Curitiba', 'uf': 'PR',
            'patio': L['local'], 'visitacao': L['visitacao'], 'data': L['data'], 'fonte': ref})
    return R


def main():
    ag = leiloes()
    print("leilões:", [(x['id'], x['dataTxt']) for x in ag], flush=True)
    lots, meta = [], []
    for L in ag:
        try:
            r = coletar(L)
        except Exception as e:
            print("falhou leilão", L['id'], e, file=sys.stderr); continue
        lots += r
        meta.append({'leiloeiro': 'Claudio Kuss Leilões', 'nome': L['nome'], 'data': L['dataTxt'], 'url': f"{B}/relacao-foto/{L['id']}", 'lotes': len(r)})
        print(L['id'], len(r), "lotes", flush=True)
    if not lots:
        sys.exit("nenhum lote coletado; mantendo o arquivo anterior")
    agora = datetime.datetime.now(zoneinfo.ZoneInfo('America/Sao_Paulo')).strftime('%d/%m/%Y %H:%M')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({'meta': {'atualizado': agora, 'leiloes': meta}, 'lots': lots}, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    print("total", len(lots))


if __name__ == '__main__':
    main()
