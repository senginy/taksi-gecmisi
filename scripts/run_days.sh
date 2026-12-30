#!/bin/bash
# Eksik günleri (son 20 gün) işler. Kullanım: run_days.sh <gün klasörü> [tek gün YYYY-MM-DD]
set -u
DAYS=$1; ONE=${2:-}
mkdir -p "$DAYS"
curl -sL -o /tmp/airports.csv https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/airports.csv
curl -sL -o /tmp/runways.csv https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/runways.csv
python3 scripts/pist_duzelt.py /tmp/runways.csv || true
if [ -n "$ONE" ]; then LIST=$ONE; else LIST=$(for i in $(seq 20 -1 1); do date -u -d "$i days ago" +%Y-%m-%d; done); fi
mkdir -p "$DAYS/apr" "$DAYS/gps"
WEEK=$(date -u -d "7 days ago" +%Y-%m-%d)
for D in $LIST; do
  G=0; [[ "$D" < "$WEEK" ]] || [ -s "$DAYS/gps/$D.json" ] || G=1   # GPS doğruluğu yalnız son 7 gün
  [ -s "$DAYS/$D.json" ] && [ -s "$DAYS/apr/$D.json" ] && [ $G = 0 ] && continue
  T=v${D//-/.}-planes-readsb-prod-0
  U=https://github.com/adsblol/globe_history_${D:0:4}/releases/download/$T/$T.tar
  rm -f /tmp/day.tar; n=0
  for s in aa ab ac ad ae af ag; do
    code=$(curl -sIL -o /dev/null -w "%{http_code}" "$U.$s"); [ "$code" = 200 ] || break
    curl -sL --retry 5 --retry-delay 5 "$U.$s" >> /tmp/day.tar && n=$((n+1))
  done
  if [ "$n" = 0 ]; then echo "$D: arşiv yok (henüz yayımlanmamış olabilir)"; continue; fi
  [ -s "$DAYS/$D.json" ] || python3 scripts/process_day.py /tmp/day.tar "$D" "$DAYS/$D.json" data/fleet.json /tmp/airports.csv || rm -f "$DAYS/$D.json"
  [ -s "$DAYS/apr/$D.json" ] || python3 scripts/approach_day.py /tmp/day.tar "$D" "$DAYS/apr/$D.json" data/fleet.json /tmp/airports.csv || rm -f "$DAYS/apr/$D.json"
  [ $G = 0 ] || python3 scripts/gps_day.py /tmp/day.tar "$DAYS/gps/$D.json" || rm -f "$DAYS/gps/$D.json"
  rm -f /tmp/day.tar
done
# 20 günden eskileri at; 10 günden eskilerin zeminini (tüm trafik, en büyük kısım) sil: yalnız filo izleri kalır
ls "$DAYS"/*.json 2>/dev/null | sort | head -n -20 | xargs -r rm -f
ls "$DAYS"/apr/*.json 2>/dev/null | sort | head -n -20 | xargs -r rm -f
ls "$DAYS"/gps/*.json 2>/dev/null | sort | head -n -7 | xargs -r rm -f
python3 - "$DAYS" <<'PY'
import sys, glob, json
for p in ('/*.json', '/apr/*.json'):
    for f in sorted(glob.glob(sys.argv[1] + p))[:-10]:
        d = json.load(open(f))
        if any(a['bg'] for a in d['ads'].values()):
            for a in d['ads'].values(): a['bg'] = []
            json.dump(d, open(f, 'w'), separators=(',', ':'))
PY
