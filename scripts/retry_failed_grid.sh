#!/bin/bash
# After the grid pass, rerun each district whose run reported failed tiles (rc!=0); results dedupe on place_id.
P=/home/user/kerala-healthcare-db; KIT=/home/user/gmaps-kit/google-maps-scraper-kit-master; LOG=$P/logs/ayurveda_grid_progress.log
while ! grep -q "ALL DONE" $LOG; do sleep 60; done
cd $KIT
grep ' done ' $LOG | grep -v 'rc=0' | sed -E 's/.* done (.*) rc=.*/\1/' | sort -u | while read -r d; do
  n=$(ls $P/raw/maps/ | grep -i "^dg[0-9]*_$(echo $d | tr 'A-Z ' 'a-z_').csv" | sed -E 's/dg([0-9]+)_.*/\1/')
  out=$P/raw/maps/dg${n}_$(echo $d | tr 'A-Z ' 'a-z_')_retry.csv; [ -s "$out" ] && continue
  echo "$(date -Is) retry $d" >> $LOG
  python3 scripts/scrape.py --keywords-file $P/raw/maps/keywords_ayurveda.txt --city "$d district, Kerala" \
     --grid 4 --deep-scan --depth 6 --country in --full --max-time 3000 --out "$out" > $P/logs/dg${n}_retry.log 2>&1
  echo "$(date -Is) retry-done $d rc=$?" >> $LOG
  (cd $P && bash scripts/rebuild_all.sh > $P/logs/last_rebuild.log 2>&1)
done
echo "$(date -Is) RETRIES DONE" >> $LOG
