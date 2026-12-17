#!/usr/bin/env python3
"""FAA CIFP'nin güncel döngüsünü indirir (FAA APRA API), yalnız verilen ABD meydanlarının prosedür kayıtlarını ve
yakınlarındaki (±1,5°) enroute/VOR/NDB noktalarını önbelleğe yazar: <önbellek>/<döngü>.txt. Döngü değişmediyse indirmez.
Kullanım: cifp.py <önbellek klasörü> <ICAO ...>   (K*, P* meydanları kullanılır)"""
import sys, os, re, io, zipfile, urllib.request, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cifp_lib import ll
OUT = sys.argv[1]; ADS = sorted({a for a in sys.argv[2:] if a[:1] in 'KP'}); os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'taksi-gecmisi (github.com/senginy)'}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180).read()
x = get('https://external-api.faa.gov/apra/cifp/chart?edition=current').decode('utf8', 'replace')
url = re.search(r'url="([^"]+\.zip)"', x).group(1); cyc = re.search(r'CIFP_(\d{6})', url).group(1)
fn = os.path.join(OUT, cyc + '.txt')
have = set(open(fn).readline().split()[1:]) if os.path.exists(fn) else set()
if os.path.exists(fn) and set(ADS) <= have: print('cifp', cyc, 'önbellekte', file=sys.stderr); sys.exit(0)
z = zipfile.ZipFile(io.BytesIO(get(url))); L = z.read([n for n in z.namelist() if 'FAACIFP' in n.upper()][0]).decode('latin1').splitlines()
ref = {}
for l in L:   # meydan kayıtları (PA): referans noktası
    if len(l) > 51 and l[0] == 'S' and l[4] == 'P' and l[12] == 'A' and l[6:10] in ADS:
        p = ll(l[32:51]); 
        if p: ref[l[6:10]] = p
out = ['# ' + ' '.join(ADS)]
for l in L:
    if len(l) < 51 or l[0] != 'S': continue
    if l[4] == 'P' and l[6:10] in ref: out.append(l); continue
    if l[4:6] == 'EA' or l[4] == 'D':
        p = ll(l[32:51]) if l[32] in 'NS' else ll(l[55:74])
        if p and any(abs(p[0] - a) < 1.5 and abs(p[1] - b) < 2 for a, b in ref.values()): out.append(l)
open(fn, 'w').write('\n'.join(out) + '\n')
for f in glob.glob(os.path.join(OUT, '*.txt')):
    if f != fn: os.remove(f)
print('cifp', cyc, len(ref), 'meydan', len(out), 'satır', file=sys.stderr)
