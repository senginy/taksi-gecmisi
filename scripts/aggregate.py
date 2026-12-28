#!/usr/bin/env python3
"""Son N günün günlük dosyalarını meydan bazında birleştirir, site verisini yazar.
Kullanım: aggregate.py <gün klasörü> <site klasörü> <runways.csv> [N=10] [OFF=0]
OFF > 0: en yeni OFF gün atlanır, önceki N gün <site>/ad2 altına zeminsiz (bg) yazılır (uygulamada “Son 20 gün” seçilince inen ek)."""
import sys, os, glob, json, math, csv, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import taxiroute
DAYS, SITE, RWY = sys.argv[1:4]; N = int(sys.argv[4]) if len(sys.argv) > 4 else 10; OFF = int(sys.argv[5]) if len(sys.argv) > 5 else 0
SUB = 'ad2' if OFF else 'ad'
files = sorted(glob.glob(os.path.join(DAYS, '*.json')))[-(N + OFF):(-OFF or None)]
BGC = 16
ads = {}
for fn in files:
    d = json.load(open(fn)); day = d['day']
    for ic, A in d['ads'].items():
        a = ads.setdefault(ic, {'ref': A['ref'], 'bg': {}, 'fl': {}, 'days': set()})
        a['days'].add(day)
        k = BGC // d['cell']
        for x, y, c in ([] if OFF else A['bg']):
            key = (x // k, y // k); a['bg'][key] = a['bg'].get(key, 0) + c
    for f in d['flights']:
        a = ads.get(f['ad'])
        if not a or not f.get('cs'): continue
        a['fl'].setdefault(f['cs'], []).append(dict(f, day=day))
# pistler (OurAirports): yerel metre
rw = {}
for r in csv.reader(open(RWY, encoding='utf-8')):
    if r[2] in ads and r[9] and r[15] and r[7] != '1':
        rw.setdefault(r[2], []).append(r)
def proj(ref):
    la0, lo0 = ref; kx = math.cos(math.radians(la0)) * 111320; ky = 110540
    return lambda la, lo: ((lo - lo0) * kx, (la - la0) * ky)
def rwy_air(R, q):
    # hava noktaları: pist ekseninin uzantısına hizalı (yön ±15°, yanal ≤ 300 m)
    if len(q) < 2: return ''
    a, b = q[0], q[-1]; vx, vy = b[0] - a[0], b[1] - a[1]; V = math.hypot(vx, vy) or 1; best = None
    for r in R:
        ax, ay = r['a']; bx, by = r['b']; dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1
        c = (vx * dx + vy * dy) / V / L
        if abs(c) < 0.966: continue
        lat = max(abs(((p[0] - ax) * dy - (p[1] - ay) * dx) / L) for p in q)
        if lat > 300: continue
        if best is None or lat < best[0]: best = (lat, r, c > 0)
    if not best: return ''
    return best[1]['le'] if best[2] else best[1]['he']
def rwy_of(R, q):
    if len(q) < 2: return ''
    a, b = q[0], q[-1]; vx, vy = b[0] - a[0], b[1] - a[1]; m = q[len(q) // 2]; best = None
    for r in R:
        ax, ay = r['a']; bx, by = r['b']; dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1
        t = max(0, min(1, ((m[0] - ax) * dx + (m[1] - ay) * dy) / L / L)); dd = math.hypot(ax + dx * t - m[0], ay + dy * t - m[1])
        if best is None or dd < best[0]: best = (dd, r, (vx * dx + vy * dy) > 0)
    if not best or best[0] > 120: return ''
    return best[1]['le'] if best[2] else best[1]['he']
os.makedirs(os.path.join(SITE, SUB), exist_ok=True)
index = {'updated': time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime()), 'days': [json.load(open(f))['day'] for f in files], 'ads': {}}
for ic, a in ads.items():
    P = proj(a['ref'])
    R = []
    for r in rw.get(ic, []):
        try:
            p1 = P(float(r[9]), float(r[10])); p2 = P(float(r[15]), float(r[16]))
            R.append({'le': r[8], 'he': r[14], 'a': [round(p1[0]), round(p1[1])], 'b': [round(p2[0]), round(p2[1])], 'w': round(int(r[4] or 150) * 0.3048)})
        except ValueError: pass
    mx = max(a['bg'].values() or [1])
    bg = [[x, y, max(1, min(9, round(9 * math.log(c + 1) / math.log(mx + 1))))] for (x, y), c in a['bg'].items()]
    xs = sorted(c[0] * BGC for c in bg) or [0]; ys = sorted(c[1] * BGC for c in bg) or [0]
    q = lambda L, p: L[min(len(L) - 1, int(len(L) * p))]
    bb = [q(xs, .005) - 200, q(xs, .995) + 200, q(ys, .005) - 200, q(ys, .995) + 200]
    # taxiway adları: X-Plane Scenery Gateway taksi ağı (GPL); yoksa rota boş kalır
    gwf = os.path.join(DAYS, 'gw', ic + '.json'); GW = None
    try:
        g = json.load(open(gwf))
        if g.get('e'): GW = (taxiroute.graph(g, a['ref']), g)
    except Exception: pass
    def route(f, Rw=R):
        if not GW or f.get('air') or not f.get('cells'): return []
        try:
            if f.get('path') and len(f['path']) > 2: pth = f['path']
            else:
                rr = rwy_air(Rw, f['end']) if f.get('air') else rwy_of(Rw, f['end'])
                w = next((w for w in Rw if rr in (w['le'], w['he'])), None)
                if not w: return []
                thr, far = (w['a'], w['b']) if rr == w['le'] else (w['b'], w['a'])
                pth = taxiroute.chain(f['cells'], 8, thr if f['kind'] == 'arr' else far, f['kind'] == 'dep', (w['a'], w['b']))
            return taxiroute.match(pth, *GW[0])
        except Exception: return []
    fl = {}
    for cs, L in a['fl'].items():
        fl[cs] = [{'day': f['day'], 'kind': f['kind'], 'reg': f['reg'], 'type': f['type'], 't0': f['t0'], 't1': f['t1'], 'rwy': (rwy_air if f.get('air') else rwy_of)(R, f['end']), 'cells': f['cells'], **({'route': route(f)} if GW else {}), **({'air': 1} if f.get('air') else {})} for f in sorted(L, key=lambda f: f['t0'])]
    # taxiway ad etiketleri: her ad için en az 250 m aralıklı orta noktalar (haritada yazı)
    twl = []
    if GW:
        S = GW[0][0]; seen = {}
        for p, q, kind, nm in S:
            if kind != 't' or not nm: continue
            m = [round((p[0] + q[0]) / 2), round((p[1] + q[1]) / 2)]
            if any(math.hypot(m[0] - u[0], m[1] - u[1]) < 250 for u in seen.get(nm, [])): continue
            seen.setdefault(nm, []).append(m); twl.append([m[0], m[1], nm])
    out = {'ad': ic, 'ref': a['ref'], 'cell': 8, 'bgcell': BGC, 'days': sorted(a['days']), 'rw': R, 'bb': bb, 'bg': bg, 'fl': fl,
           **({'gw': {'scen': GW[1].get('scen'), 'date': GW[1].get('date')}, 'twl': twl} if GW else {})}
    json.dump(out, open(os.path.join(SITE, SUB, ic + '.json'), 'w'), separators=(',', ':'))
    index['ads'][ic] = {cs: {'dep': sum(f['kind'] == 'dep' for f in L), 'arr': sum(f['kind'] == 'arr' for f in L)} for cs, L in fl.items()}
json.dump(index, open(os.path.join(SITE, 'ad2/index.json' if OFF else 'index.json'), 'w'), separators=(',', ':'))
print('airports', len(ads), 'days', len(files))
