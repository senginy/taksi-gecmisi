"""runways.csv düzeltmeleri: OurAirports'ta pist adı eski kalan meydanlar.
Kullanım: pist_duzelt.py <runways.csv>
LTAC: üçüncü pist açılınca eski 03R/21L, 03C/21C oldu (DHMİ AIP AD 2.12). FTTJ: 04/22 -> 05/23.
OurAirports düzeltince (03C koordinatı gelince) LTAC satırları olduğu gibi bırakılır."""
import csv, sys
F = sys.argv[1]
R = list(csv.reader(open(F, encoding='utf-8')))
# ad, boy ft, en ft, eşik (enlem, boylam) x 2
LTAC = [('03L', 11125, 148, 40.117797, 32.983686, '21R', 40.142447, 33.007178),
        ('03C', 12310, 197, 40.114058, 32.983178, '21C', 40.141331, 33.009164),
        ('03R', 12303, 148, 40.100353, 32.989739, '21L', 40.127611, 33.015714)]
if not any(r[2] == 'LTAC' and r[8] == '03C' and r[9] for r in R):
    old = [r for r in R if r[2] == 'LTAC']
    if old:
        R = [r for r in R if r[2] != 'LTAC']
        for le, L, W, a, b, he, c, d in LTAC:
            r = [''] * len(R[0]); r[0], r[1], r[2] = 'fix' + le, old[0][1], 'LTAC'
            r[3], r[4], r[5], r[6], r[7] = str(L), str(W), 'ASP', '1', '0'
            r[8], r[9], r[10], r[12], r[14], r[15], r[16], r[18] = le, str(a), str(b), '36.2', he, str(c), str(d), '216.2'
            R.append(r)
for r in R:
    if r[2] == 'FTTJ' and r[8] == '04' and r[14] == '22': r[8], r[14] = '05', '23'
csv.writer(open(F, 'w', encoding='utf-8', newline='')).writerows(R)
