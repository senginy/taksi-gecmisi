import urllib.request, re, io, zipfile, sys
UA = {'User-Agent': 'taksi-gecmisi (github.com/senginy)'}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
url = None
try:
    x = get('https://external-api.faa.gov/apra/cifp/chart?edition=current').decode('utf8', 'replace'); print(x[:600])
    m = re.search(r'url="([^"]+\.zip)"', x) or re.search(r'(https?://[^<"\s]+\.zip)', x); url = m and m.group(1)
except Exception as e: print('apra', e)
if not url:
    h = get('https://www.faa.gov/air_traffic/flight_info/aeronav/digital_products/cifp/download/').decode('utf8', 'replace')
    url = re.findall(r'href="([^"]+CIFP_\d{6}\.zip)"', h)[0]
print('URL', url)
z = zipfile.ZipFile(io.BytesIO(get(url))); print(z.namelist())
name = [n for n in z.namelist() if 'FAACIFP' in n.upper()][0]; L = z.read(name).decode('latin1').splitlines()
AD = {'KATL': (33.64, -84.43), 'KDEN': (39.86, -104.67), 'KJFK': (40.64, -73.78)}
def ll(s):
    try:
        la = int(s[1:3]) + int(s[3:5]) / 60 + int(s[5:9]) / 360000; lo = int(s[10:13]) + int(s[13:15]) / 60 + int(s[15:19]) / 360000
        return (-la if s[0] == 'S' else la, -lo if s[9] == 'W' else lo)
    except Exception: return None
out = [l for l in L[:5]]
for l in L:
    if len(l) < 50 or l[0] != 'S': continue
    if l[4] == 'P' and l[6:10] in AD: out.append(l); continue
    if (l[4:6] == 'EA' or l[4] == 'D'):
        p = ll(l[32:51])
        if p and any(abs(p[0] - a) < 1.2 and abs(p[1] - b) < 1.5 for a, b in AD.values()): out.append(l)
open('osm/cifp_sample.txt', 'w').write('\n'.join(out)); print(len(L), len(out))
