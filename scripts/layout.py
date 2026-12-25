#!/usr/bin/env python3
"""Meydan yerleşimi (taksi haritası): X-Plane Scenery Gateway (GPL) apt.dat'ından kaplama yüzeyleri, pistler,
adlı taksi yolu eksenleri ve park yerleri. Kullanım: layout.py <önbellek klasörü> <site klasörü> <ICAO ...>
Önbellek 14 günde bir yenilenir; indirilemezse eskisi kalır. Çıktı: site/lay/<ICAO>.json, site/lay/index.json
Koordinat: ref'e göre yerel metre (aggregate.py ile aynı izdüşüm)."""
import sys, os, json, math, time, base64, io, zipfile, urllib.request, shutil
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union, linemerge
G = 'https://gateway.x-plane.com/apiv1/'; MAXAGE = 14 * 86400; VER = 1
def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(G + u, headers={'User-Agent': 'taksi-gecmisi (github.com/senginy)'}), timeout=90))
def apt_text(z):
    for n in z.namelist():
        if n.endswith('.dat'): return z.read(n).decode('utf8', 'replace')
        if n.endswith('.zip'):
            t = apt_text(zipfile.ZipFile(io.BytesIO(z.read(n))))
            if t: return t
def bez(a, ca, cb, b, n=8):
    U = [k / n for k in range(1, n + 1)]
    if ca is None and cb is None: return [b]
    if ca is None or cb is None:
        c = ca or cb
        return [tuple((1 - u) ** 2 * a[i] + 2 * u * (1 - u) * c[i] + u * u * b[i] for i in (0, 1)) for u in U]
    return [tuple((1 - u) ** 3 * a[i] + 3 * u * (1 - u) ** 2 * ca[i] + 3 * u * u * (1 - u) * cb[i] + u ** 3 * b[i] for i in (0, 1)) for u in U]
def lay(t):
    L = [l.split() for l in t.splitlines()]; L = [f for f in L if f]
    R = [f for f in L if f[0] == '100' and len(f) >= 21]
    ends = [(float(f[i]), float(f[i + 1])) for f in R for i in (9, 18)]
    if not ends: return None
    la0 = round(sum(e[0] for e in ends) / len(ends), 5); lo0 = round(sum(e[1] for e in ends) / len(ends), 5)
    kx = math.cos(math.radians(la0)) * 111320
    P = lambda la, lo: ((float(lo) - lo0) * kx, (float(la) - la0) * 110540)
    ri = lambda p: [round(p[0]), round(p[1])]
    rw = [{'le': f[8], 'he': f[17], 'a': ri(P(f[9], f[10])), 'b': ri(P(f[18], f[19])), 'w': round(float(f[1]))} for f in R]
    feats, cur, N, E, st = [], None, {}, [], []
    for f in L:
        c = f[0]
        if c in ('110', '120', '130'):
            cur = {'r': [[]]} if c == '110' else None
            if cur: feats.append(cur)
        elif c in ('111', '112', '113', '114', '115', '116'):
            if not cur: continue
            cur['r'][-1].append((P(f[1], f[2]), P(f[3], f[4]) if c in ('112', '114', '116') else None))
            if c not in ('111', '112'): cur['r'].append([])
        else:
            cur = None
            if c == '1201' and len(f) >= 5: N[f[4]] = P(f[1], f[2])
            elif c == '1202': E.append((f[1], f[2], f[4] if len(f) > 4 else '', ' '.join(f[5:]).strip()))
            elif c == '1300' and len(f) > 6 and f[4] in ('gate', 'tie_down', 'misc'): st.append(ri(P(f[1], f[2])) + [' '.join(f[6:])[:24]])
    mir = lambda p, b: None if b is None else (2 * p[0] - b[0], 2 * p[1] - b[1])
    pav = []
    for f in feats:
        rings = []
        for r in f['r']:
            if len(r) < 3: continue
            pts = [r[0][0]]
            for a, b in zip(r, r[1:] + r[:1]): pts += bez(a[0], a[1], mir(*b), b[0])
            rings.append(pts)
        if not rings: continue
        g = Polygon(rings[0]).buffer(0)
        for h in rings[1:]: g = g.difference(Polygon(h).buffer(0))
        pav.append(g.buffer(1))
    U = unary_union(pav).buffer(-1).simplify(1.2) if pav else None
    ge = [] if U is None or U.is_empty else list(U.geoms) if hasattr(U, 'geoms') else [U]
    ring = lambda r: [ri(p) for p in r.coords]
    tw = {}
    for a, b, k, n in E:
        if not k.startswith('runway') and n and a in N and b in N and N[a] != N[b]: tw.setdefault(n.upper(), []).append(LineString([N[a], N[b]]))
    def ln(S):
        m = linemerge(S) if len(S) > 1 else S[0]
        return [[ri(p) for p in z.simplify(1.5).coords] for z in (m.geoms if hasattr(m, 'geoms') else [m])]
    return {'v': VER, 'ref': [la0, lo0], 'rw': rw, 'st': st, 'tw': {n: ln(v) for n, v in tw.items()},
            'pav': [[ring(g.exterior)] + [ring(h) for h in g.interiors if Polygon(h).area > 150] for g in ge if g.geom_type == 'Polygon' and g.area > 400]}
if __name__ == '__main__':
    C, SITE, ADS = sys.argv[1], os.path.join(sys.argv[2], 'lay'), sorted(set(sys.argv[3:]))
    os.makedirs(C, exist_ok=True); os.makedirs(SITE, exist_ok=True); ix = {}; n = 0
    for ic in ADS:
        fn = os.path.join(C, ic + '.json'); d = None
        try: d = json.load(open(fn))
        except Exception: pass
        if not d or d.get('v') != VER or time.time() - d.get('got', 0) > MAXAGE:
            try:
                a = get('airport/' + ic)['airport']; sid = a.get('recommendedSceneryId')
                if sid:
                    p = get('scenery/%d' % sid)['scenery']
                    q = lay(apt_text(zipfile.ZipFile(io.BytesIO(base64.b64decode(p['masterZipBlob'])))))
                    if q: d = dict(q, scen=sid, date=(p.get('dateAccepted') or p.get('dateUploaded') or '')[:10], got=int(time.time())); json.dump(d, open(fn, 'w'), separators=(',', ':')); n += 1
            except Exception as e: print(ic, 'yerleşim hata', str(e)[:120], file=sys.stderr)
            time.sleep(.5)
        if d and (d['pav'] or d['tw']): shutil.copy(fn, os.path.join(SITE, ic + '.json')); ix[ic] = d['date']
    json.dump({'updated': time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime()), 'ads': ix}, open(os.path.join(SITE, 'index.json'), 'w'), separators=(',', ':'))
    print('yerleşim', len(ix), 'meydan,', n, 'indirildi', file=sys.stderr)
