# X-Plane Scenery Gateway (GPL) taksi ağı kapsamı: 1201 düğüm, 1202 kenar (ad, ICAO boyut), 1204 aktif bölge (hold short)
import json, time, math, base64, io, zipfile, urllib.request
ADS = json.load(open('osm/ads.json')); G = 'https://gateway.x-plane.com/apiv1/'
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(G + u, headers={'User-Agent': 'UPA coverage check'}), timeout=90); return json.load(r)
def hav(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0]); dl = math.radians(b[1] - a[1])
    return 2 * 6371000 * math.asin(math.sqrt(math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2))
def apt_text(z):
    for n in z.namelist():
        if n.endswith('.dat'): return z.read(n).decode('utf8', 'replace')
        if n.endswith('.zip'):
            t = apt_text(zipfile.ZipFile(io.BytesIO(z.read(n))))
            if t: return t
out = {}
for ic in ADS:
    err = None
    for k in range(3):
        try:
            a = get('airport/' + ic)['airport']; sid = a.get('recommendedSceneryId')
            if not sid: out[ic] = {'none': True}; break
            p = get('scenery/%d' % sid)['scenery']
            t = apt_text(zipfile.ZipFile(io.BytesIO(base64.b64decode(p['masterZipBlob']))))
            N, E, hs = {}, [], 0
            for l in t.splitlines():
                f = l.split()
                if not f: continue
                if f[0] == '1201': N[f[4]] = (float(f[1]), float(f[2]))
                elif f[0] == '1202': E.append((f[1], f[2], f[4] if len(f) > 4 else '', ' '.join(f[5:])))
                elif f[0] == '1204': hs += 1
            tw = [e for e in E if e[2].startswith('taxiway')]
            ln = lambda e: hav(N[e[0]], N[e[1]]) if e[0] in N and e[1] in N else 0
            L = sum(ln(e) for e in tw); Ln = sum(ln(e) for e in tw if e[3].strip())
            out[ic] = {'scen': sid, 'date': (p.get('dateAccepted') or p.get('dateUploaded') or '')[:10], 'edges': len(tw), 'km': round(L/1000, 1),
                       'ref': round(100*Ln/L) if L else 0, 'names': len({e[3].strip() for e in tw if e[3].strip()}), 'act': hs,
                       'size': sorted({e[2].split('_')[-1] for e in tw if '_' in e[2]})}
            break
        except Exception as e: err = str(e)[:200]; time.sleep(10)
    else: out[ic] = {'err': err}
    print(ic, out[ic], flush=True); json.dump(out, open('osm/gateway.json', 'w')); time.sleep(2)
