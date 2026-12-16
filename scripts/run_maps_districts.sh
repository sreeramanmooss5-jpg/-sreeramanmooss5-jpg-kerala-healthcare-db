#!/bin/bash
# Checkpointed Google Maps collection: one CSV per district, skipped if already present.
P=/home/user/kerala-healthcare-db; KIT=/home/user/gmaps-kit/google-maps-scraper-kit-master
cd $KIT
python3 scripts/engine.py status >/dev/null || python3 scripts/engine.py start
python3 -c "
import json
r=json.load(open('$P/checkpoints/geo_taluks.json'))
ds=[]; [ds.append(x['district']) for x in r if x['district'] not in ds]
for i,d in enumerate(ds,1):
    print(f'{i:02d}|{d}|'+'|'.join(f\"{x['hq']}, {d} district, Kerala\" for x in r if x['district']==d))
" | while IFS='|' read -r n d cities; do
  out=$P/raw/maps/d${n}_$(echo $d | tr 'A-Z ' 'a-z_').csv
  [ -s "$out" ] && { echo "$(date -Is) skip $d"; continue; }
  args=(); IFS='|' read -ra cs <<< "$cities"; for c in "${cs[@]}"; do args+=(--city "$c"); done
  echo "$(date -Is) start $d (${#cs[@]} taluk HQs)"
  python3 scripts/scrape.py --keywords-file $P/raw/maps/keywords_core.txt "${args[@]}" --depth 2 --country in --full \
     --max-time 3000 --out "$out" > $P/logs/d${n}_maps_run.log 2>&1
  echo "$(date -Is) done $d rc=$? rows=$(python3 -c "import csv,sys;print(sum(1 for _ in csv.DictReader(open('$out',encoding='utf-8-sig'))))" 2>/dev/null)"
done
