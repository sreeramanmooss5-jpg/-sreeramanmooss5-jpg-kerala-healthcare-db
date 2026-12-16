#!/bin/bash
# Rebuild every deliverable from the raw data collected so far (safe to run any time).
set -eo pipefail; cd /home/user/kerala-healthcare-db
python3 -I scripts/build.py | tail -1
python3 -I scripts/export_excel.py
python3 -I scripts/report.py
python3 -I /home/user/kerala-healthcare-db/scripts/export_contacts.py
cp db/kerala_healthcare.sqlite deliverables/
python3 -c "import sqlite3;c=sqlite3.connect('db/kerala_healthcare.sqlite');open('deliverables/kerala_healthcare.sql','w').write('\n'.join(c.iterdump()))"
date -Is > checkpoints/last_rebuild.txt; echo rebuild ok
