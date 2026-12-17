"""Taksi izini X-Plane Gateway taksi ağına oturtup taxiway adlarının sırasını çıkarır.
path: yerel metre [[x,y],...] sıralı (yeni günlerde process_day 'path'; eski günlerde hücrelerden zincir)."""
import math
GR = 40.0      # m, ızgara indeksi
MAXD = 30.0    # m, ize en yakın kenar en çok bu kadar uzak olabilir
MAXANG = 35.0  # derece, iz yönü ile kenar yönü farkı
MINRUN = 45.0  # m, bundan kısa ad geçişleri gürültü sayılır

def graph(gw, ref):
    la0, lo0 = ref; kx = math.cos(math.radians(la0)) * 111320; ky = 110540
    P = {k: ((v[1] - lo0) * kx, (v[0] - la0) * ky) for k, v in gw['n'].items()}
    S = []
    for a, b, kind, size, name in gw['e']:
        if a in P and b in P and P[a] != P[b]: S.append((P[a], P[b], kind, name))
    idx = {}
    for i, (p, q, _, _) in enumerate(S):
        x0, x1 = sorted((p[0], q[0])); y0, y1 = sorted((p[1], q[1]))
        for gx in range(int((x0 - MAXD) // GR), int((x1 + MAXD) // GR) + 1):
            for gy in range(int((y0 - MAXD) // GR), int((y1 + MAXD) // GR) + 1):
                idx.setdefault((gx, gy), []).append(i)
    return S, idx

def chain(cells, cell, anchor, rev, rwy=None):
    """Sırasız hücre kümesinden (8 m) en yakın komşu zinciri. Başlangıç: pist ekseninde (rwy: (a,b) yerel m) anchor'a en yakın
    hücre; rev: zincir sonda anchor'a varacak şekilde ters çevrilir. Kapsama boşluklarında 300 m'ye kadar atlar."""
    pts = {(c[0], c[1]) for c in cells}
    if not pts: return []
    ax, ay = anchor[0] / cell, anchor[1] / cell
    cand = pts
    if rwy:
        (x1, y1), (x2, y2) = rwy; dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy) or 1
        on = {c for c in pts if abs(((c[0] + .5) * cell - x1) * dy - ((c[1] + .5) * cell - y1) * dx) / L < 40}
        if on: cand = on
    cur = min(cand, key=lambda c: (c[0] - ax) ** 2 + (c[1] - ay) ** 2); out = [cur]; pts.discard(cur)
    while pts:
        best = None
        for r in range(1, 6):
            cc = [(cur[0] + dx, cur[1] + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1) if max(abs(dx), abs(dy)) == r and (cur[0] + dx, cur[1] + dy) in pts]
            if cc: best = min(cc, key=lambda c: (c[0] - cur[0]) ** 2 + (c[1] - cur[1]) ** 2); break
        for dx in (-1, 0, 1):            # komşu hücreleri yut: iz 2-3 hücre genişliğinde
            for dy in (-1, 0, 1): pts.discard((cur[0] + dx, cur[1] + dy))
        if not best:
            if not pts: break
            best = min(pts, key=lambda c: (c[0] - cur[0]) ** 2 + (c[1] - cur[1]) ** 2)
            if (best[0] - cur[0]) ** 2 + (best[1] - cur[1]) ** 2 > (300 / cell) ** 2: break
        pts.discard(best); out.append(best); cur = best
    P = [[(c[0] + .5) * cell, (c[1] + .5) * cell] for c in out]
    return P[::-1] if rev else P

def match(path, S, idx):
    if len(path) < 3: return []
    # 10 m aralıkla yoğunlaştır
    D = [path[0]]
    for a, b in zip(path, path[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1]); n = int(d // 10)
        for k in range(1, n + 1): D.append([a[0] + (b[0] - a[0]) * k / (n + 1), a[1] + (b[1] - a[1]) * k / (n + 1)])
        D.append(b)
    lab = []
    for i, p in enumerate(D):
        a, b = D[max(0, i - 3)], D[min(len(D) - 1, i + 3)]; hx, hy = b[0] - a[0], b[1] - a[1]; hl = math.hypot(hx, hy)
        best = None
        for j in idx.get((int(p[0] // GR), int(p[1] // GR)), ()):
            s, e, kind, name = S[j]; dx, dy = e[0] - s[0], e[1] - s[1]; L2 = dx * dx + dy * dy
            t = max(0, min(1, ((p[0] - s[0]) * dx + (p[1] - s[1]) * dy) / L2)); d = math.hypot(s[0] + dx * t - p[0], s[1] + dy * t - p[1])
            if d > MAXD: continue
            if hl > 5:
                c = abs(hx * dx + hy * dy) / hl / math.sqrt(L2)
                if c < math.cos(math.radians(MAXANG)): continue
            if best is None or d < best[0]: best = (d, kind, name)
        lab.append(None if not best else ('RWY ' + best[2] if best[1] == 'r' else best[2]) or None)
    # ardışık aynı adları birleştir, kısa koşuları (gürültü) at
    runs = []
    for l in lab:
        if runs and runs[-1][0] == l: runs[-1][1] += 1
        else: runs.append([l, 1])
    runs = [r for r in runs if r[0] and r[1] * 10 >= MINRUN]
    out = []
    for l, n in runs:
        if not out or out[-1] != l: out.append(l)
    # baş ve sondaki pist (iniş/kalkış pisti) adı tekrarı gereksiz; aradakiler pist geçişi
    while out and out[0].startswith('RWY '): out.pop(0)
    while out and out[-1].startswith('RWY '): out.pop()
    return out
