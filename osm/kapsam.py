import json, time, math, urllib.request, urllib.parse, sys
ADS = json.load(open('osm/ads.json')); CO = json.load(open('osm/coords.json'))
EPS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
UA = {'User-Agent': 'UPA taxiway coverage check (personal, low volume)', 'Accept': 'application/json'}
def q(ic, EP):
    la, lo = CO[ic]; d = 0.07; b = f'{la-d},{lo-d/max(0.2,math.cos(math.radians(la)))},{la+d},{lo+d/max(0.2,math.cos(math.radians(la)))}'
    s = f'''[out:json][timeout:110][bbox:{b}];
nwr["aeroway"="aerodrome"]["icao"="{ic}"]; out tags;
(way["aeroway"="taxiway"]; way["aeroway"="taxilane"];); out tags geom;
node["aeroway"="holding_position"]; out tags;
nwr["aeroway"="parking_position"]; out tags;
way["aeroway"="runway"]; out tags;'''
    r = urllib.request.urlopen(urllib.request.Request(EP, data=urllib.parse.urlencode({'data': s}).encode(), headers=UA), timeout=120)
    return json.load(r)['elements']
def hav(a, b):
    p1, p2 = math.radians(a['lat']), math.radians(b['lat']); dl = math.radians(b['lon'] - a['lon'])
    return 2 * 6371000 * math.asin(math.sqrt(math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2))
out = json.load(open('osm/kapsam.json')) if len(sys.argv) > 1 else {}
for ic in ADS:
    if ic in out and 'err' not in out[ic]: continue
    err = None
    for k in range(3):
        try: E = q(ic, EPS[k % 3]); break
        except Exception as e: err = EPS[k % 3].split('/')[2] + ': ' + (e.read()[:200].decode('utf8', 'replace') if hasattr(e, 'read') else '') + str(e); time.sleep(30)
    else: out[ic] = {'err': err}; print(ic, err, flush=True); json.dump(out, open('osm/kapsam.json', 'w')); continue
    tg = lambda e: e.get('tags', {})
    tw = [e for e in E if e['type'] == 'way' and tg(e).get('aeroway') in ('taxiway', 'taxilane')]
    L = lambda w: sum(hav(w['geometry'][i], w['geometry'][i+1]) for i in range(len(w['geometry'])-1)) if w.get('geometry') else 0
    txw = [w for w in tw if tg(w)['aeroway'] == 'taxiway']; ln = sum(L(w) for w in txw); lnr = sum(L(w) for w in txw if tg(w).get('ref'))
    out[ic] = {'ad': sum(1 for e in E if tg(e).get('aeroway') == 'aerodrome'), 'tw': len(txw), 'tl': len(tw) - len(txw), 'km': round(ln/1000, 1),
               'ref': round(100*lnr/ln) if ln else 0, 'names': len({tg(w)['ref'] for w in txw if tg(w).get('ref')}),
               'hold': sum(1 for e in E if tg(e).get('aeroway') == 'holding_position'),
               'park': sum(1 for e in E if tg(e).get('aeroway') == 'parking_position'),
               'rwy': sum(1 for e in E if tg(e).get('aeroway') == 'runway')}
    print(ic, out[ic], flush=True); json.dump(out, open('kapsam.json', 'w')); time.sleep(3)
