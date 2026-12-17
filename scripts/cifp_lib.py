"""FAA CIFP (ARINC 424 v18) okuyucu: bir meydanın STAR ve yaklaşma prosedürlerinde geçen noktalar.
Kamu malı veri; FAA şartı gereği seyrüsefer için kullanılmaz (UPA yalnız brifing/karşılaştırma)."""
import math
def ll(s):
    try:
        la = int(s[1:3]) + int(s[3:5]) / 60 + int(s[5:9]) / 360000; lo = int(s[10:13]) + int(s[13:15]) / 60 + int(s[15:19]) / 360000
        return (-la if s[0] == 'S' else la, -lo if s[9] == 'W' else lo)
    except (ValueError, IndexError): return None
def fixes(lines):
    """(bölüm, anahtar) → (lat, lon). PC: (meydan, ad); EA/D/DB: (ad, bölge)."""
    F = {}
    for l in lines:
        if len(l) < 51 or l[0] != 'S': continue
        sec = l[4]
        if sec == 'P' and l[12] in 'CN':
            p = ll(l[32:51]); 
            if p: F[('P' + l[12], l[6:10], l[13:18].strip())] = p
        elif sec == 'E' and l[5] == 'A':
            p = ll(l[32:51])
            if p: F[('EA', l[19:21], l[13:18].strip())] = p
        elif sec == 'D':
            p = ll(l[32:51]) if l[32] in 'NS' else ll(l[55:74])
            if p: F[('D' + l[5].strip(), l[19:21], l[13:17].strip())] = p
    return F
ROLE = {'A': 'IAF', 'B': 'IF', 'C': 'IAF', 'D': 'IAF', 'I': 'FACF', 'F': 'FAF', 'M': 'MAP'}
def procs(lines, ad, F):
    """Meydanın STAR (PE) ve yaklaşma (PF) kayıtları → {'fx': {ad: (lat, lon, rol)}, 'ap': [{id, rw, seq, tr}], 'st': {star: [ad...]}}"""
    fx, ap, st, done, rwe = {}, {}, {}, set(), {}
    for l in lines:   # pist kayıtları (PG): eşik rakımı (ft), sütun 67-71
        if len(l) > 71 and l[0] == 'S' and l[4] == 'P' and l[6:10] == ad and l[12] == 'G' and l[13:15] == 'RW':
            try: rwe[l[15:18].strip()] = int(l[66:71])
            except ValueError: pass
    def look(l):
        nm = l[29:34].strip(); s2 = l[36:38]; rg = l[34:36]
        if not nm or s2 == 'PG': return None, None
        key = ('PC', ad, nm) if s2 == 'PC' else ('PN', ad, nm) if s2 == 'PN' else ('EA', rg, nm) if s2 == 'EA' else (('D' + s2[1].strip()), rg, nm) if s2[0] == 'D' else None
        return nm, F.get(key) if key else None
    for l in lines:
        if len(l) < 50 or l[0] != 'S' or l[4] != 'P' or l[6:10] != ad or l[12] not in 'EF': continue
        nm, p = look(l)
        if not nm or not p: continue
        pid = l[13:19].strip(); rt = l[19]; tr = l[20:25].strip(); role = ROLE.get(l[42], '') if l[12] == 'F' else ''
        if l[12] == 'E':
            st.setdefault(pid, [])
            if nm not in st[pid]: st[pid].append(nm)
            fx.setdefault(nm, [p[0], p[1], 'STAR'])
        else:
            if pid[0] not in 'IRHLX': continue          # ILS, RNAV(GPS), RNP, LOC, LDA
            a = ap.setdefault(pid, {'id': pid, 'rw': pid[1:].rstrip('-XYZWABCDE') if len(pid) > 1 else '', 'seq': [], 'tr': {}, 'alt': {}})
            # irtifa kısıtı: açıklama (sütun 83: ' '/'@' at, '+', '-', 'B' arası, 'G'-'J' süzülüş), irtifa 1-2 (85-89, 90-94, ft MSL ya da FL)
            def av(t):
                t = t.strip()
                if t.startswith('FL'): return int(t[2:]) * 100 if t[2:].isdigit() else None
                return int(t) if t.isdigit() else None
            a1, a2 = av(l[84:89]), av(l[89:94])
            if a1 is not None and (nm not in a['alt'] or rt != 'A'): a['alt'][nm] = [l[82].strip() or '@', a1, a2]
            if rt != 'A' and pid in done: continue          # MAP sonrası (pas geçme) yolu alınmaz
            L = a['tr'].setdefault(tr, []) if rt == 'A' else a['seq']
            if role == 'MAP': done.add(pid); continue
            if nm not in L: L.append(nm)
            old = fx.get(nm)
            if not old or old[2] in ('', 'STAR') or (role in ('FAF', 'IF', 'FACF') and old[2] == 'IAF'): fx[nm] = [p[0], p[1], role or (old[2] if old else '')]
    return {'fx': fx, 'ap': list(ap.values()), 'st': st, 'rwe': rwe}
def rwfix(R, rw):
    """Bir pistin yaklaşmalarında (son yaklaşma + geçişler) geçen noktalar ve STAR noktaları."""
    S = set(n for v in R['st'].values() for n in v)
    for a in R['ap']:
        if a['rw'] == rw: S.update(a['seq']); S.update(n for v in a['tr'].values() for n in v)
    return S
def passed(pts, fxl, r=900):
    """İzin (yerel m, sıralı) yakınından (≤ r m) geçtiği noktalar, geçiş sırasıyla."""
    out = []
    for nm, (x, y, role) in fxl.items():
        best = None
        for i, p in enumerate(pts):
            d = math.hypot(p[0] - x, p[1] - y)
            if d <= r and (best is None or d < best[0]): best = (d, i)
        if best: out.append((best[1], nm))
    return [nm for _, nm in sorted(out)]
