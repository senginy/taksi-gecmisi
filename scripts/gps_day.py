"""Bir günün ADS-B arşivinden GNSS doğruluk özeti. Kullanım: gps_day.py <tar> <çıktı.json>
Uçak, bir hücrede (1°) yerdeki değil FL100 üstü noktalarında NACp < 8 bildirdiyse o hücrede 'düşük' sayılır.
Gün boyu hiç iyi değer vermeyen uçaklar (eski/arızalı donanım) sayılmaz."""
import sys,tarfile,gzip,math,json,collections
from multiprocessing import Pool
import orjson
def one(b):
  try: j=orjson.loads(gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b)
  except Exception: return None
  cells={}; good=bad=0
  for p in j['trace']:
    o=p[8] if len(p)>8 else None
    if not o or p[3] is None or p[3]=='ground' or p[3]<10000: continue
    if o.get('version',0)<1 or not str(o.get('type','')).startswith('adsb_icao'): continue
    n=o.get('nac_p')
    if n is None: continue
    low=n<8
    if low: bad+=1
    else: good+=1
    k=(math.floor(p[1]),math.floor(p[2])); c=cells.setdefault(k,[0,0]); c[0]+=1; c[1]+=low
  if not cells: return None
  return good,bad,[(k[0],k[1],c[0],c[1]) for k,c in cells.items()]
def src(f):
  with tarfile.open(f,'r|') as t:
    for m in t:
      if 'traces/' in m.name and m.name.endswith('.json'): yield t.extractfile(m).read()
if __name__=='__main__':
  C={};n=used=chron=0;H=collections.Counter()
  with Pool(2) as P:
    for r in P.imap_unordered(one,src(sys.argv[1]),chunksize=16):
      n+=1
      if not r: continue
      g,b,L=r
      if g<20: chron+=1; continue
      used+=1
      for la,lo,k,l in L:
        c=C.setdefault(f'{la},{lo}',[0,0]); c[0]+=1
        if l>=2: c[1]+=1
  json.dump({'n':n,'used':used,'chronic':chron,'c':C},open(sys.argv[2],'w'),separators=(',',':'));print(n,used,chron,len(C))
