"""Guarda as fotos da câmera da estação do Rio Jaú (Cemaden) numa pasta (worktree do branch 'fotos').
Uso: python scripts/arquivar_fotos.py <pasta>. O Cemaden mantém só as ~100 últimas (cerca de 50 h)."""
import json, os, sys, urllib.request, urllib.parse
OUT = sys.argv[1]; EST = 6594
u = 'https://resources.cemaden.gov.br/graficos/cemaden/hidro/resources/json/ImagemResource.php?' + urllib.parse.urlencode({'est': EST, 'pag': 100})
fs = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'chuva-jau/1.0'}), timeout=60).read())
novas = 0
for f in fs:
    p = f.get('path', '')
    if '/sgrp/imghidro/' not in p: continue
    rel = p.split('/sgrp/imghidro/')[1]; dst = os.path.join(OUT, rel)
    if os.path.exists(dst): continue
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        img = urllib.request.urlopen(urllib.request.Request('https://resources.cemaden.gov.br/imghidro/' + rel, headers={'User-Agent': 'chuva-jau/1.0'}), timeout=60).read()
        open(dst, 'wb').write(img); novas += 1
    except Exception as x: print('foto', rel, type(x).__name__)
print('fotos novas', novas, 'de', len(fs))
