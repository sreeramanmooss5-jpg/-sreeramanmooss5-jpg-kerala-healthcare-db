#!/bin/bash
# Phase 2: Ayurveda-only, district-wide 4x4 map grid with deep-scan (tiles at Google's cap split into 4),
# depth 6 (~120 per search). Checkpointed: one CSV per district, skipped if present.
P=/home/user/kerala-healthcare-db; KIT=/home/user/gmaps-kit/google-maps-scraper-kit-master
LOG=$P/logs/ayurveda_grid_progress.log
# let phase 1 finish Alappuzha, then stop it (this grid supersedes it)
while ! grep -q "done Alappuzha" $P/logs/maps_progress.log; do sleep 30; done
pkill -f run_maps_districts.sh; sleep 2; pkill -f "d05_kottayam.csv"; sleep 5
echo "$(date -Is) phase 1 stopped after Alappuzha" >> $LOG
cd $KIT; python3 scripts/engine.py status >/dev/null || python3 scripts/engine.py start
ORDER="05:Kottayam 06:Idukki 07:Ernakulam 08:Thrissur 09:Palakkad 10:Malappuram 11:Kozhikode 12:Wayanad 13:Kannur 14:Kasaragod 01:Thiruvananthapuram 02:Kollam 03:Pathanamthitta 04:Alappuzha"
for e in $ORDER; do
  n=${e%%:*}; d=${e#*:}; out=$P/raw/maps/dg${n}_$(echo $d | tr 'A-Z ' 'a-z_').csv
  [ -s "$out" ] && { echo "$(date -Is) skip $d" >> $LOG; continue; }
  echo "$(date -Is) start $d" >> $LOG
  python3 scripts/scrape.py --keywords-file $P/raw/maps/keywords_ayurveda.txt --city "$d district, Kerala" \
     --grid 4 --deep-scan --depth 6 --country in --full --max-time 3000 --out "$out.tmp.csv" > $P/logs/dg${n}_run.log 2>&1
  rc=$?; [ -s "$out.tmp.csv" ] && mv "$out.tmp.csv" "$out"
  echo "$(date -Is) done $d rc=$rc rows=$(python3 -c "import csv;print(sum(1 for _ in csv.DictReader(open('$out',encoding='utf-8-sig'))))" 2>/dev/null)" >> $LOG
  (cd $P && bash scripts/rebuild_all.sh > $P/logs/last_rebuild.log 2>&1)
done
echo "$(date -Is) ALL DONE" >> $LOG
