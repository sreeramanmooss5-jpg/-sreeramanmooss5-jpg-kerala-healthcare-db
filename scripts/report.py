"""Deliverables E (market intelligence report) and F (research audit) as Markdown, from the database."""
import sqlite3, json, datetime
P = "/home/user/kerala-healthcare-db"
con = sqlite3.connect(f"{P}/db/kerala_healthcare.sqlite")
one = lambda s: con.execute(s).fetchone()[0]
M = json.load(open(f"{P}/checkpoints/metrics.json")); S = json.load(open(f"{P}/checkpoints/build_stats.json"))
done = M["districts_done"]; now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
ds = M["district_summary"]

def table(hdr, rows):
    out = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)

dense = sorted([r for r in ds if r[1] == "YES"], key=lambda r: -(r[3] + r[4]))
low_ph = con.execute("""SELECT g.district, g.taluk, (SELECT COUNT(*) FROM PHARMACIES p WHERE p.district=g.district AND p.taluk_nearest=g.taluk AND p.pharmacy_type LIKE 'AYURVEDA%') a,
   (SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS c WHERE c.district=g.district AND c.taluk_nearest=g.taluk AND c.medical_system LIKE '%AYURVEDA%') e
   FROM GEOGRAPHICAL_MASTER g WHERE g.district IN ({IN}) ORDER BY (a*1.0/(e+1)) ASC""".replace("{IN}", ",".join("'" + d + "'" for d in done))).fetchall()

rep = f"""# Kerala Healthcare & Ayurveda Market Intelligence: progress report

Generated {now}. **Status: in progress, {len(done)} of 14 districts collected from Google Maps.** Every figure below is a
count of records found in public sources so far. It is not a census, and a low count can mean low online presence rather than a small market.

## 1. Headline counts (records discovered, not market size)
{table(["Metric", "Value"], [(k.strip(), v) for k, v in M["metrics"].items()])}

## 2. District comparison (collected districts only)
{table(["District", "Maps", "Records", "Ayur hospitals", "Ayur clinics", "Ayur doctor listings", "Ayur pharmacies", "Allopathic pharmacies", "Distributors", "Manufacturers"], ds)}

## 3. Observations so far
- **Clinic and hospital density.** Highest Ayurveda establishment counts so far: {", ".join(f"{r[0]} ({r[3]+r[4]})" for r in dense[:3]) or "n/a"}.
- **Pharmacy-to-establishment ratio by taluk.** Lowest ratio of Ayurveda pharmacies to Ayurveda establishments (possible supply gaps, to be verified on the ground): {", ".join(f"{d}/{t} ({a} pharmacies : {e} establishments)" for d, t, a, e in low_ph[:4])}.
- **Distributors.** Most wholesalers found do not name a medical system in their listing, so whether they carry Ayurveda products is UNVERIFIED. Confirming brands and territories needs manufacturer dealer lists or direct contact (planned for Phase 7).
- **Government sector.** In Thiruvananthapuram, {one("SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE district='Thiruvananthapuram' AND ownership_type='GOVERNMENT'")} government establishments are identifiable from listing names. Kannur's official DMO(ISM) list holds {one("SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE source_id='SRC-KANNUR-DMO-ISM'")} institutions (HIGH confidence).

## 4. Data limitations (read before using any figure)
- **No public register of Kerala Ayurveda practitioners was reachable.** The doctor table therefore holds only practitioners who have their own Google listing ("Dr ..."), with registration fields marked NOT FOUND. Doctors without a listing are not yet represented at all.
- Drug licence numbers, GSTINs and brand lists are not on Maps listings. They stay "NOT PUBLICLY FOUND" or "UNVERIFIED" and are never guessed.
- Pharmacy type is classified from the business's own name and category. A pharmacy is AYURVEDA + ALLOPATHY only where both are evidenced; generic "Pharmacy" listings are marked allopathic with Ayurveda stock UNVERIFIED.
- Searches were centred on taluk headquarters. Panchayath and village-level searches (Level 4) are not yet run, so rural coverage is the weakest part of the data.
- Districts are assigned from coordinates using simplified official boundaries. Taluks are the nearest taluk headquarters (approximate).

## 5. Recommended next priorities
1. Finish Maps collection for all 14 districts (running), then panchayath-level searches for rural coverage.
2. Collect official DMO(ISM) institution lists for the other 13 districts (a Kannur-style page has not yet been found for each).
3. Doctor registry route: NCISM state lists, RTI to the Kerala State Medical Council (ISM), college alumni and association directories.
4. Manufacturer to distributor links from manufacturer "dealer/stockist locator" pages, entered as VERIFIED only from the manufacturer's own site.
"""
open(f"{P}/deliverables/Market_Intelligence_Report.md", "w").write(rep)

src = con.execute("SELECT source_id, source_type, access_status, url FROM SOURCE_REGISTRY").fetchall()
audit = f"""# Research audit (Deliverable F)

Generated {now}

| Measure | Value |
|---|---|
| Raw listings collected | {S.get('raw_rows', 0)} |
| Exact duplicates removed (same Google place) | {S.get('exact_duplicates_removed', 0)} |
| Excluded: outside Kerala / no coordinates | {S.get('outside_kerala_or_no_coords_excluded', 0)} |
| Unique in-Kerala records | {S.get('unique_records', 0)} |
| Possible duplicates flagged, not merged | {S.get('possible_duplicates_flagged', 0)} |
| Verified, HIGH (official list) | {one("SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE confidence='HIGH'")} |
| Partially verified, MEDIUM (website corroborates listing) | {one("SELECT COUNT(*) FROM ESTABLISHMENTS_RAW WHERE confidence='MEDIUM'")} |
| Unverified, LOW (single listing) | {one("SELECT COUNT(*) FROM ESTABLISHMENTS_RAW WHERE confidence='LOW'")} |
| Districts collected | {len(done)} / 14: {", ".join(done)} |

## Sources searched
{table(["Source", "Type", "Access status", "URL / file"], src)}

## Search log
The search log (district x search term, with results discovered and records added) is in the workbook's "Search Log" sheet and in `deliverables/csv/SEARCH_LOG.csv`.
"""
open(f"{P}/deliverables/Research_Audit.md", "w").write(audit)
print("report + audit written")
