#!/usr/bin/env python3
"""X-Plane Scenery Gateway (GPL) meydan taksi ağını indirir: önerilen sahne paketinin apt.dat'ından
1201 düğüm, 1202 kenar (ad, ICAO boyut, taxiway/runway), 1204 aktif bölge (pist koruması).
Kullanım: gateway.py <önbellek klasörü> <ICAO ...>   (14 günden yeni önbellek tekrar indirilmez)"""
import sys, os, json, time, base64, io, zipfile, urllib.request
OUT = sys.argv[1]; ADS = sys.argv[2:]; G = 'https://gateway.x-plane.com/apiv1/'; MAXAGE = 14 * 86400
os.makedirs(OUT, exist_ok=True)
def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(G + u, headers={'User-Agent': 'taksi-gecmisi (github.com/senginy)'}), timeout=90))
def apt_text(z):
    for n in z.namelist():
        if n.endswith('.dat'): return z.read(n).decode('utf8', 'replace')
        if n.endswith('.zip'):
            t = apt_text(zipfile.ZipFile(io.BytesIO(z.read(n))))
            if t: return t
def parse(t):
    N, E = {}, []
    for l in t.splitlines():
        f = l.split()
        if not f: continue
        if f[0] == '1201' and len(f) >= 5: N[f[4]] = [round(float(f[1]), 7), round(float(f[2]), 7)]
        elif f[0] == '1202' and len(f) >= 4:
            k = f[4] if len(f) > 4 else 'taxiway'; nm = ' '.join(f[5:]).strip()
            E.append([f[1], f[2], 'r' if k.startswith('runway') else 't', k.split('_')[-1] if '_' in k else '', nm])
    return N, E
n = 0
for ic in ADS:
    fn = os.path.join(OUT, ic + '.json')
    if os.path.exists(fn) and time.time() - os.path.getmtime(fn) < MAXAGE: continue
    for k in range(3):
        try:
            a = get('airport/' + ic)['airport']; sid = a.get('recommendedSceneryId')
            if not sid: json.dump({'none': True}, open(fn, 'w')); break
            p = get('scenery/%d' % sid)['scenery']
            N, E = parse(apt_text(zipfile.ZipFile(io.BytesIO(base64.b64decode(p['masterZipBlob'])))))
            json.dump({'scen': sid, 'date': (p.get('dateAccepted') or p.get('dateUploaded') or '')[:10], 'n': N, 'e': E}, open(fn, 'w'), separators=(',', ':'))
            n += 1; break
        except Exception as e:
            print(ic, 'gateway hata', str(e)[:120], file=sys.stderr); time.sleep(10)
    time.sleep(1)
print('gateway', n, 'meydan indirildi', file=sys.stderr)
