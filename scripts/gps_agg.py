"""Son 7 günün GPS doğruluk özetleri -> site/gps.json. Kullanım: gps_agg.py <gps gün klasörü> <site>
k: {"enlem,boylam": [uçak, düşük]} (1 derecelik karenin güneybatı köşesi; günlerin toplamı)"""
import sys, glob, json, os
F = sorted(glob.glob(sys.argv[1] + '/*.json'))[-7:]
C = {}; D = []
for f in F:
    d = json.load(open(f)); D.append(os.path.basename(f)[:-5])
    for k, v in d['c'].items():
        c = C.setdefault(k, [0, 0]); c[0] += v[0]; c[1] += v[1]
C = {k: v for k, v in C.items() if v[0] >= 5}
if D: json.dump({'v': 1, 'days': D, 'src': 'adsb.lol (ODbL 1.0)', 'k': C}, open(sys.argv[2] + '/gps.json', 'w'), separators=(',', ':'))
print(D, len(C))
