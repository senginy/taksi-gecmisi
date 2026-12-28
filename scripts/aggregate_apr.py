#!/usr/bin/env python3
"""Son N günün yaklaşma dosyalarını (son 6000 ft) meydan bazında birleştirir: site/apr/index.json ve site/apr/<ICAO>.json.
Kullanım: aggregate_apr.py <yaklaşma gün klasörü> <site klasörü> <runways.csv> [N=10] [OFF=0]
OFF > 0: en yeni OFF gün atlanır, önceki N gün <site>/apr2 altına zeminsiz yazılır (“Son 20 gün” eki).
Her iniş için: iniş pisti (teker koyma noktası + son noktaların yönü), eşiğe kalan iz mesafesi (d),
finale katılış noktası, süzülüşün başladığı nokta (geriye doğru ilk düz uçuş: 0,8 NM'de 120 ft'ten az alçalma) ve
yalnız finalde (pist uzantısında, yanal ≤ 1500 m, eşiğe ≤ 12 NM) ve süzülüşteyken 3°'den sapma
(eşikte 50 ft, 318,4 ft/NM). Yükseklik, eşiği geçtikten sonraki en alçak hava noktasına göre yeniden sıfırlanır.
Yer izi olmayan inişlerde (ng) pist üstünde nokta yoksa yükseklik kaba kalır: cal=0, sapma hesaplanmaz.
LTFM yazılmaz (ana üs)."""
import sys, os, glob, json, math, csv, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cifp_lib
DAYS, SITE, RWY = sys.argv[1:4]; N = int(sys.argv[4]) if len(sys.argv) > 4 else 10; OFF = int(sys.argv[5]) if len(sys.argv) > 5 else 0
SUB = 'apr2' if OFF else 'apr'
SKIP = {'LTFM'}
BGC = 500
files = sorted(glob.glob(os.path.join(DAYS, '*.json')))[-(N + OFF):(-OFF or None)]
# FAA CIFP (ABD meydanları): önbellek <gün klasörü>/../cifp/<döngü>.txt
CF = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(DAYS)), 'cifp', '*.txt')))
CL = open(CF[-1]).read().splitlines() if CF else []; CYC = os.path.basename(CF[-1])[:6] if CF else None
CFX = cifp_lib.fixes(CL) if CL else {}
ads = {}
for fn in files:
    d = json.load(open(fn)); day = d['day']
    for ic, A in d['ads'].items():
        if ic in SKIP: continue
        a = ads.setdefault(ic, {'ref': A['ref'], 'elev': A.get('elev', 0), 'bg': {}, 'fl': {}, 'days': set()})
        a['days'].add(day)
        k = BGC // d['cell']
        for x, y, c in ([] if OFF else A['bg']):
            key = (x // k, y // k); a['bg'][key] = a['bg'].get(key, 0) + c
    for f in d['arr']:
        a = ads.get(f['ad'])
        if not a or not f.get('cs'): continue
        a['fl'].setdefault(f['cs'], []).append(dict(f, day=day))
rw = {}
for r in csv.reader(open(RWY, encoding='utf-8')):
    if r[2] in ads and r[9] and r[15] and r[7] != '1':
        rw.setdefault(r[2], []).append(r)
def proj(ref):
    la0, lo0 = ref; kx = math.cos(math.radians(la0)) * 111320; ky = 110540
    return lambda la, lo: ((lo - lo0) * kx, (la - la0) * ky)
def fnum(v):
    try: return float(v)
    except ValueError: return 0.0
def landing(R, f, ng=0):
    td = f['td']; q = f['pts'][-6:]
    vx, vy = td[0] - q[0][0], td[1] - q[0][1]; V = math.hypot(vx, vy) or 1; best = None
    for r in R:
        for name, T, E, dsp in ((r['le'], r['a'], r['b'], r['ld']), (r['he'], r['b'], r['a'], r['hd'])):
            dx, dy = E[0] - T[0], E[1] - T[1]; L = math.hypot(dx, dy) or 1; ux, uy = dx / L, dy / L
            if (vx * ux + vy * uy) / V < 0.94: continue
            Tx, Ty = T[0] + ux * dsp, T[1] + uy * dsp          # eşik (kaydırılmış eşik dahil)
            along = (td[0] - Tx) * ux + (td[1] - Ty) * uy; lat = abs(-(td[0] - Tx) * uy + (td[1] - Ty) * ux)
            if lat > (250 if ng else 120) or along < (-4000 if ng else -300) or along > L: continue
            if best is None or lat < best[0]: best = (lat, name, (Tx, Ty), (ux, uy), along)
    return best
os.makedirs(os.path.join(SITE, SUB), exist_ok=True)
index = {'updated': time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime()), 'days': [json.load(open(f))['day'] for f in files], 'ads': {}}
for ic, a in ads.items():
    P = proj(a['ref']); R = []
    for r in rw.get(ic, []):
        try:
            p1 = P(float(r[9]), float(r[10])); p2 = P(float(r[15]), float(r[16]))
            R.append({'le': r[8], 'he': r[14], 'a': [round(p1[0]), round(p1[1])], 'b': [round(p2[0]), round(p2[1])], 'w': round(int(r[4] or 150) * 0.3048),
                      'ld': fnum(r[13]) * 0.3048, 'hd': fnum(r[19]) * 0.3048})
        except ValueError: pass
    fl = {}
    for cs, L in a['fl'].items():
        out = []
        for f in sorted(L, key=lambda f: f['t']):
            ng = f.get('ng', 0); lb = landing(R, f, ng); pts = f['pts']
            off = lb[4] / 1852 if lb else 0.0
            dd = [p[3] - off for p in pts]
            # yükseklik düzeltmesi: ADS-B "yerde" bayrağı çoğu zaman teker koymadan birkaç saniye sonra gelir; pist üstündeki
            # (eşiği geçmiş) en alçak hava noktası yer seviyesi kabul edilir
            over = [p[2] for p, x in zip(pts, dd) if x <= 0]
            cal = 1 if (over or not ng) else 0              # yer izi yok ve pist üstünde nokta yok: yükseklik kaba, sapma/profil yok
            if over:
                lim = 700 if ng else 400                    # yer izi yoksa barometrik sapma büyük olabilir
                hz = max(-lim if ng else -100, min(lim, min(over)))
                pts = [[p[0], p[1], p[2] - hz] + p[3:] for p in pts]
            # süzülüş başlangıcı: eşikten geriye, 0,8 NM'de 120 ft'ten az alçalınan ilk yer
            g = 0
            for i in range(len(pts) - 1, -1, -1):
                if dd[i] < 0.3: continue                  # pist üstü (flare, teker koyma öncesi) sayılmaz
                j = i
                while j > 0 and dd[j] - dd[i] < 0.8: j -= 1
                if dd[j] - dd[i] < 0.8: break
                if pts[j][2] - pts[i][2] < 120: g = i; break
            P2 = []
            for i, p in enumerate(pts):
                dev = None
                if lb and cal and i >= g:
                    _, _, T, (ux, uy), _ = lb
                    al = -((p[0] - T[0]) * ux + (p[1] - T[1]) * uy); lt = abs(-(p[0] - T[0]) * uy + (p[1] - T[1]) * ux)
                    if 0 < al < 12 * 1852 and lt < 1500: dev = round(p[2] - (50 + 318.4 * al / 1852))
                P2.append([p[0], p[1], p[2], round(dd[i], 2), dev])
            # finale katılış: eşikten geriye, pist ekseninde (yanal ≤ max(250 m, along'un %4'ü)) ve pist yönünde (±15°) kalınan kesintisiz kısmın başı
            jn = None
            if lb:
                _, _, T, (ux, uy), _ = lb; k0 = None
                for i in range(len(P2) - 1, 0, -1):
                    p, q = P2[i - 1], P2[i]
                    al = -((p[0] - T[0]) * ux + (p[1] - T[1]) * uy); lt = abs(-(p[0] - T[0]) * uy + (p[1] - T[1]) * ux)
                    if al <= 0: continue
                    sx, sy = q[0] - p[0], q[1] - p[1]; L = math.hypot(sx, sy)
                    if lt > max(250, 0.04 * al) or (L > 30 and (sx * ux + sy * uy) / L < 0.966): break
                    k0 = i - 1
                if k0:                                   # 0: iz zaten finalde başlıyor, katılış görünmüyor
                    p = P2[k0]; al = -((p[0] - T[0]) * ux + (p[1] - T[1]) * uy)
                    if al > 1852: jn = [p[0], p[1], p[2], round(al / 1852, 1)]
            out.append({'day': f['day'], 'reg': f['reg'], 'type': f['type'], 't': f['t'], 'rwy': lb[1] if lb else '', 'ga': 1 if f.get('ga') else 0, 'j': jn, 'cal': cal, 'pts': P2})
        fl[cs] = out
    # CIFP: STAR ve yaklaşma noktaları (yerel m) ve her inişin yakınından geçtiği noktalar (yalnız iniş pistinin yaklaşmaları + STAR)
    cifp = None
    if CL:
        CR = cifp_lib.procs(CL, ic, CFX)
        if CR['fx']:
            fxl = {n: [round(P(v[0], v[1])[0]), round(P(v[0], v[1])[1]), v[2]] for n, v in CR['fx'].items()}
            for L2 in fl.values():
                for f in L2:
                    S = cifp_lib.rwfix(CR, f['rwy']) if f['rwy'] else set()
                    f['fx'] = cifp_lib.passed(f['pts'], {k: v for k, v in fxl.items() if k in S})
            cifp = {'cyc': CYC, 'fx': fxl, 'ap': CR['ap'], 'st': CR['st'], 'rwe': CR['rwe']}
    mx = max(a['bg'].values() or [1])
    bg = [[x, y, max(1, min(9, round(9 * math.log(c + 1) / math.log(mx + 1))))] for (x, y), c in a["bg"].items() if c > 3]
    outj = {'ad': ic, 'ref': a['ref'], 'elev': a['elev'], 'days': sorted(a['days']), 'rw': [{k: v for k, v in r.items() if k not in ('ld', 'hd')} for r in R], 'bgcell': BGC, 'bg': bg, 'fl': fl, **({'cifp': cifp} if cifp else {})}
    json.dump(outj, open(os.path.join(SITE, SUB, ic + '.json'), 'w'), separators=(',', ':'))
    index['ads'][ic] = {cs: len(L) for cs, L in fl.items()}
json.dump(index, open(os.path.join(SITE, SUB, 'index.json'), 'w'), separators=(',', ':'))
print('apr airports', len(ads), 'days', len(files))
