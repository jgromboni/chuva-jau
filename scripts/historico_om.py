"""Chuva horária histórica (Open-Meteo archive, ERA5-Land/ERA5 e best match) em 7 pontos da bacia, 2014–hoje."""
import json, os, sys, urllib.request, urllib.parse, datetime, time
PTS=[[-48.509,-22.353],[-48.509,-22.302],[-48.415,-22.404],[-48.415,-22.353],[-48.415,-22.302],[-48.32,-22.404],[-48.32,-22.353]]
OUT=sys.argv[1]; os.makedirs(OUT,exist_ok=True)
fim=(datetime.date.today()-datetime.timedelta(days=2)).isoformat()
for nome,url,ini,extra in [('era5','https://archive-api.open-meteo.com/v1/archive','2014-09-01',{'models':'era5_land'}),
                           ('hf','https://historical-forecast-api.open-meteo.com/v1/forecast','2022-01-01',{})]:
    q={'latitude':','.join(str(p[1]) for p in PTS),'longitude':','.join(str(p[0]) for p in PTS),'start_date':ini,'end_date':fim,'hourly':'precipitation','timezone':'GMT',**extra}
    for t in range(3):
        try:
            r=json.loads(urllib.request.urlopen(urllib.request.Request(url+'?'+urllib.parse.urlencode(q),headers={'User-Agent':'chuva-jau/1.0'}),timeout=300).read())
            break
        except Exception as e: print(nome,'erro',e); time.sleep(60)
    else: continue
    L=r if isinstance(r,list) else [r]
    t=L[0]['hourly']['time']; P=[[x['hourly']['precipitation'][i] for x in L] for i in range(len(t))]
    json.dump({'time':t,'pts':PTS,'mm':P},open(f'{OUT}/{nome}.json','w'),separators=(',',':'))
    print(nome,len(t))
