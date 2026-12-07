"""Coleta os pluviômetros do Cemaden (PED) de Jaú e da bacia e grava data/cemaden.json.
Credenciais vêm dos secrets CEMADEN_EMAIL e CEMADEN_SENHA; nunca são impressas."""
import json, os, sys, time, urllib.request, urllib.parse, datetime
MUNIS = {'3525300': 'Jaú', '3514106': 'Dois Córregos'}
AUTH = ['https://sgaa.cemaden.gov.br/SGAA/rest/controle-token/tokens',
        'https://ped.cemaden.gov.br/SGAA/rest/controle-token/tokens']
BASE = 'https://sws.cemaden.gov.br/PED/rest'
OUT = os.path.join(os.path.dirname(__file__), '..', 'data', 'cemaden.json')

def req(url, data=None, headers=None):
    h = {'Accept': 'application/json', 'User-Agent': 'chuva-jau/1.0', **(headers or {})}
    if data is not None:
        data = json.dumps(data).encode(); h['Content-Type'] = 'application/json'
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=40) as r:
        return json.loads(r.read().decode('utf-8'))

def token():
    cred = {'email': os.environ['CEMADEN_EMAIL'], 'password': os.environ['CEMADEN_SENHA']}
    last = None
    for u in AUTH:
        try:
            return req(u, cred)['token']
        except Exception as e:
            last = e; print('auth falhou em', urllib.parse.urlparse(u).netloc, type(e).__name__, getattr(e, 'code', ''))
    raise SystemExit(f'sem token: {last}')

def rows(x):
    if isinstance(x, list): return x
    for k in ('dados', 'data', 'result', 'estacoes'):
        if isinstance(x, dict) and isinstance(x.get(k), list): return x[k]
    return []

def num(v):
    try: return round(float(v), 3)
    except (TypeError, ValueError): return None

def crd(v):
    try: return round(float(v), 5)
    except (TypeError, ValueError): return None

BACIA_C = (-48.40, -22.36)  # centro aproximado da bacia a montante de Jaú (Dois Córregos)
BACIA_PTS = [[-48.509,-22.353],[-48.509,-22.302],[-48.415,-22.404],[-48.415,-22.353],[-48.415,-22.302],[-48.32,-22.404],[-48.32,-22.353]]

def bacia(H):
    import math
    rec = rows(req(f'{BASE}/pcds/pcds-dados-recentes?' + urllib.parse.urlencode({'rede': 11, 'uf': 'SP'}), headers=H))
    perto = {}
    for r in rec:
        la, lo = crd(r.get('latitude')), crd(r.get('longitude'))
        if not la or not lo: continue
        d = math.hypot((lo - BACIA_C[0]) * 103, (la - BACIA_C[1]) * 111)
        if d <= 45:
            ib = r.get('codibge') or r.get('cod_ibge') or r.get('ibge') or (''.join(ch for ch in str(r.get('codestacao') or '').split('-')[-1] if ch.isdigit())[:7] or None)
            perto.setdefault(r.get('codestacao'), {'cod': r.get('codestacao'), 'nome': r.get('nome') or r.get('nomeestacao'), 'cidade': r.get('cidade') or r.get('municipio'), 'ibge': ib, 'lat': la, 'lon': lo, 'km': round(d, 1)})
    print('bacia: estações a até 45 km', len(perto), 'chaves', sorted(rec[0].keys()) if rec else '')
    for ib in {str(e['ibge']) for e in perto.values() if e['ibge']}:
        time.sleep(2)
        try: acc = rows(req(f'{BASE}/pcds-acum/acumulados-recentes?' + urllib.parse.urlencode({'codibge': ib}), headers=H))
        except Exception as x: print('bacia acum', ib, type(x).__name__); continue
        for r in acc:
            cs = str(r.get('codestacao') or ''); e = perto.get(cs) or next((v for k, v in perto.items() if str(k).split('-')[-1] == cs.split('-')[-1]), None)
            if e: e.update(hora=r.get('datahora'), **{k: num(r.get(k)) for k in ('acc1hr', 'acc3hr', 'acc6hr', 'acc12hr', 'acc24hr', 'acc48hr', 'acc72hr')})
    om = None
    try:
        q = urllib.parse.urlencode({'latitude': ','.join(str(p[1]) for p in BACIA_PTS), 'longitude': ','.join(str(p[0]) for p in BACIA_PTS),
                                    'hourly': 'precipitation', 'past_hours': 72, 'forecast_hours': 12, 'timezone': 'GMT'})
        r = json.loads(urllib.request.urlopen(urllib.request.Request('https://api.open-meteo.com/v1/forecast?' + q, headers={'User-Agent': 'chuva-jau/1.0'}), timeout=30).read())
        L = r if isinstance(r, list) else [r]
        om = {'time': L[0]['hourly']['time'], 'media': [round(sum((x['hourly']['precipitation'][i] or 0) for x in L) / len(L), 2) for i in range(len(L[0]['hourly']['time']))]}
    except Exception as x: print('bacia open-meteo', type(x).__name__)
    est = sorted(perto.values(), key=lambda e: e['km'])
    print('bacia:', [(e['cidade'], e['km'], e.get('acc24hr')) for e in est])
    return {'gerado': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'estacoes': est, 'om': om}

def main():
    t = token(); H = {'token': t}; est = {}; cad = {}
    for ibge, cidade in MUNIS.items():
        q = urllib.parse.urlencode({'codibge': ibge})
        try: cad[ibge] = req(f'{BASE}/pcds-cadastro/dados-cadastrais?{q}', headers=H)
        except Exception as e: print('cadastro', cidade, type(e).__name__, getattr(e, 'code', ''))
        for r in rows(cad.get(ibge)):
            c = r.get('codestacao')
            if not c: continue
            e = est.setdefault(c, {'cod': c, 'cidade': cidade})
            e.setdefault('nome', r.get('nome') or r.get('nomeestacao'))
            la, lo = crd(r.get('latitude')), crd(r.get('longitude'))
            if la and lo: e['lat'], e['lon'] = la, lo
            if r.get('offset') is not None: e['offset'] = r['offset']
            if r.get('id_estacao'): e['id'] = r['id_estacao']
            for k in ('dh_ultima_remessa', 'dh_inicio_inativo'): e[k] = r.get(k)
            niv = {k: r[k] for k in r if any(w in k.lower() for w in ('alerta', 'atencao', 'atenção', 'transb', 'cota', 'nivel', 'nível'))}
            if niv: e['niveis'] = niv
        q = urllib.parse.urlencode({'rede': 11, 'uf': 'SP', 'codibge': ibge})
        try: rec = rows(req(f'{BASE}/pcds/pcds-dados-recentes?{q}', headers=H))
        except Exception as e: print('dados-recentes', cidade, type(e).__name__, getattr(e, 'code', '')); rec = []
        for r in rec:
            c = r.get('codestacao')
            if not c: continue
            e = est.setdefault(c, {'cod': c, 'cidade': cidade})
            e.update(nome=e.get('nome') or r.get('nome'), lat=e.get('lat') or crd(r.get('latitude')), lon=e.get('lon') or crd(r.get('longitude')))
            sid = r.get('id_sensor')
            if sid is not None:
                ul = e.setdefault('ultimo', {})
                k = str(sid); dh = r.get('datahora') or ''
                if k not in ul or dh >= ul[k][1]: ul[k] = [num(r.get('valor')), dh]
        q = urllib.parse.urlencode({'codibge': ibge})
        try: acc = rows(req(f'{BASE}/pcds-acum/acumulados-recentes?{q}', headers=H))
        except Exception as e: print('acumulados', cidade, type(e).__name__, getattr(e, 'code', '')); acc = []
        for r in acc:
            c = r.get('codestacao')
            if not c: continue
            e = est.setdefault(c, {'cod': c, 'cidade': cidade})
            e.update(hora=r.get('datahora'), **{k: num(r.get(k)) for k in ('acc1hr', 'acc3hr', 'acc6hr', 'acc12hr', 'acc24hr', 'acc72hr')})
    # nível do rio: estação hidrológica, sensor 20 = distância do sensor à água; nível = offset - valor
    agora = datetime.datetime.now(datetime.timezone.utc)
    for e in est.values():
        if not e['cod'].endswith('H') or e.get('offset') is None: continue
        time.sleep(5)
        q = urllib.parse.urlencode({'rede': 11, 'codigo': e['cod'], 'sensor': 20,
                                    'inicio': (agora - datetime.timedelta(hours=72)).strftime('%Y%m%d%H%M'), 'fim': agora.strftime('%Y%m%d%H%M')})
        try:
            r = urllib.request.Request(f'{BASE}/pcds/dados_pcd?{q}', headers={'token': t, 'User-Agent': 'chuva-jau/1.0'})
            txt = urllib.request.urlopen(r, timeout=60).read().decode('utf-8', 'replace')
            ser = []
            for ln in txt.splitlines():
                c = ln.split(';')
                if len(c) >= 9 and c[0] == e['cod']:
                    v = num(c[8])
                    if v is not None and c[9:10] in (['0000'], []): ser.append([c[6][:16].replace(' ', 'T') + 'Z', round(e['offset'] - v, 2)])
            e['nivel'] = ser
            todas = [ln.split(';') for ln in txt.splitlines() if ln.startswith(e['cod'])]
            e['bruto'] = {'linhas': len(todas), 'ultima': todas[-1][6:10] if todas else None}
            print('nível', e['cod'], len(ser), 'leituras', ser[-1] if ser else '', '| bruto', len(todas), 'linhas, última', (todas[-1][6], todas[-1][8:10]) if todas else '')
        except Exception as x: print('nível', e['cod'], type(x).__name__, getattr(x, 'code', ''))
    # chuva hora a hora das últimas 72 h (sensor 10, mm a cada 10 min) para o gráfico de cada pluviômetro
    for e in est.values():
        if not e['cod'].endswith('A') or e['cidade'] != 'Jaú': continue
        time.sleep(5)
        q = urllib.parse.urlencode({'rede': 11, 'codigo': e['cod'], 'sensor': 10,
                                    'inicio': (agora - datetime.timedelta(hours=72)).strftime('%Y%m%d%H%M'), 'fim': agora.strftime('%Y%m%d%H%M')})
        try:
            r = urllib.request.Request(f'{BASE}/pcds/dados_pcd?{q}', headers={'token': t, 'User-Agent': 'chuva-jau/1.0'})
            txt = urllib.request.urlopen(r, timeout=60).read().decode('utf-8', 'replace')
            hr = {}
            for ln in txt.splitlines():
                c = ln.split(';')
                if len(c) >= 9 and c[0] == e['cod']:
                    try: v = float(c[8])
                    except ValueError: continue
                    if 0 <= v < 150: k = c[6][:13].replace(' ', 'T') + ':00Z'; hr[k] = hr.get(k, 0) + v
            e['chuva'] = [[k, round(v, 1)] for k, v in sorted(hr.items())]
            print('chuva', e['cod'], len(hr), 'horas')
        except Exception as x: print('chuva', e['cod'], type(x).__name__, getattr(x, 'code', ''))
    out = {'atualizado': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
           'fonte': 'Cemaden/MCTI - Plataforma de Entrega de Dados', 'estacoes': sorted(est.values(), key=lambda e: e['cod'])}
    print(len(est), 'estações;', sum(1 for e in est.values() if e.get('acc24hr') is not None), 'com acumulado')
    if not est: sys.exit('nenhuma estação retornada')
    CAD = OUT.replace('cemaden.json', 'cemaden_cadastro.json')
    if not os.path.exists(CAD):
      try:
        sens = {}
        for tp in (1, 2, 3):
            try: sens[tp] = req(f'{BASE}/pcds-cadastro/sensores?' + urllib.parse.urlencode({'id_tipoestacao': tp}), headers=H)
            except Exception as e: print('sensores', tp, type(e).__name__, getattr(e, 'code', ''))
        json.dump({'cadastro': cad, 'sensores': sens}, open(CAD, 'w'), ensure_ascii=False, indent=1)
      except Exception as e: print('cadastro dump', type(e).__name__)
    # Nível pela mesma fonte do gráfico público do Cemaden (às vezes mais recente que o PED)
    for e in est.values():
        if not e['cod'].endswith('H') or not e.get('id') or e.get('offset') is None: continue
        try:
            u = 'https://resources.cemaden.gov.br/graficos/cemaden/hidro/resources/json/MedidaResource.php?' + urllib.parse.urlencode({'est': e['id'], 'sen': 20, 'pag': 72})
            ms = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'chuva-jau/1.0'}), timeout=30).read())
            nv = {t: v for t, v in e.get('nivel', [])}; novos = 0
            for m in ms:
                t = m['datahora'][:16].replace(' ', 'T') + 'Z'; v = num(m.get('valor'))
                if v is None or m.get('qualificacao') not in ('0000', None): continue
                if t not in nv: novos += 1
                nv[t] = round(e['offset'] - v, 2)
            e['nivel'] = sorted(nv.items())[-500:]; e['nivel'] = [list(x) for x in e['nivel']]
            e['grafico'] = {'linhas': len(ms), 'ultima': ms[-1]['datahora'] if ms else None, 'novas': novos}
            print('nível (gráfico)', len(ms), 'linhas, última', e['grafico']['ultima'], 'novas', novos)
        except Exception as x: print('nível (gráfico)', type(x).__name__)
    # Fotos da câmera da estação do rio (Cemaden publica uma a cada 30 min)
    for e in est.values():
        if not e['cod'].endswith('H') or not e.get('id'): continue
        try:
            u = 'https://resources.cemaden.gov.br/graficos/cemaden/hidro/resources/json/ImagemResource.php?' + urllib.parse.urlencode({'est': e['id'], 'pag': 12})
            fs = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'chuva-jau/1.0'}), timeout=30).read())
            e['fotos'] = [[f['datahora'][:16].replace(' ', 'T') + 'Z', 'https://resources.cemaden.gov.br/imghidro/' + f['path'].split('/sgrp/imghidro/')[1]] for f in fs if '/sgrp/imghidro/' in f.get('path', '')]
            print('fotos', e['cod'], len(e['fotos']), e['fotos'][0][0] if e['fotos'] else '')
        except Exception as x: print('fotos', e['cod'], type(x).__name__)
    # Chuva na bacia a montante: pluviômetros Cemaden num raio de 45 km + Open-Meteo em 7 pontos da bacia
    try: out['bacia'] = bacia(H)
    except Exception as x: print('bacia falhou', type(x).__name__, x)
    # Previsão do Open-Meteo guardada junto: reserva para navegadores que não conseguem buscar direto
    try:
        q = urllib.parse.urlencode({'latitude': -22.296, 'longitude': -48.558,
            'current': 'temperature_2m,precipitation,weather_code,wind_speed_10m,wind_direction_10m',
            'hourly': 'precipitation,precipitation_probability', 'forecast_hours': 13, 'timezone': 'America/Sao_Paulo'})
        r = urllib.request.Request('https://api.open-meteo.com/v1/forecast?' + q, headers={'User-Agent': 'chuva-jau/1.0'})
        out['om'] = json.loads(urllib.request.urlopen(r, timeout=30).read())
    except Exception as e:
        print('open-meteo falhou', type(e).__name__)
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))

if __name__ == '__main__':
    main()
