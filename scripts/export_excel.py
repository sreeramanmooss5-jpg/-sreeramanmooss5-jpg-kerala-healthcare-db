"""Deliverable A: master Excel workbook (19 sheets) + Deliverable E/F stats JSON, from db/kerala_healthcare.sqlite."""
import sqlite3, json, datetime, os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

P = "/home/user/kerala-healthcare-db"
con = sqlite3.connect(f"{P}/db/kerala_healthcare.sqlite")
q = lambda sql: con.execute(sql)
one = lambda sql: con.execute(sql).fetchone()[0]
DISTRICTS = ["Thiruvananthapuram", "Kollam", "Pathanamthitta", "Alappuzha", "Kottayam", "Idukki", "Ernakulam",
             "Thrissur", "Palakkad", "Malappuram", "Kozhikode", "Wayanad", "Kannur", "Kasaragod"]
done = [d for d, in q("SELECT DISTINCT district FROM SEARCH_LOG")]
HDR = PatternFill("solid", fgColor="1F4E78"); HF = Font(color="FFFFFF", bold=True)

wb = Workbook(); wb.remove(wb.active)

def sheet(title, sql=None, rows=None, cols=None, link_cols=("google_maps_url", "source_url", "url", "website")):
    ws = wb.create_sheet(title[:31])
    if sql:
        cur = q(sql); cols = [c[0] for c in cur.description]; rows = cur.fetchall()
    ws.append(cols)
    for c in ws[1]: c.fill, c.font, c.alignment = HDR, HF, Alignment(wrap_text=True, vertical="top")
    li = [i for i, c in enumerate(cols) if c in link_cols]
    for r in rows:
        ws.append(list(r))
        for i in li:
            v = r[i]
            if isinstance(v, str) and v.startswith("http"):
                cell = ws.cell(row=ws.max_row, column=i + 1); cell.hyperlink = v; cell.font = Font(color="0563C1", underline="single")
    ws.freeze_panes = "B2"
    if rows: ws.auto_filter.ref = ws.dimensions
    for i, c in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = min(45, max(10, len(str(c)) + 2))
    return ws

AY = "medical_system LIKE '%AYURVEDA%'"
m = {
 "1. Ayurveda doctors identified (listings only; no public register reachable)": one("SELECT COUNT(*) FROM DOCTORS"),
 "2. Doctors with independently identifiable clinics (verified)": 0,
 "3. Doctors without an identifiable clinic": one("SELECT COUNT(*) FROM DOCTORS WHERE practice_classification NOT LIKE 'A.%'"),
 "4. Doctors employed by hospitals (verified)": 0,
 "5. Ayurveda hospitals": one(f"SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE establishment_type LIKE 'HOSPITAL%' AND {AY}"),
 "   of which government (name/category evidence)": one(f"SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE establishment_type LIKE 'HOSPITAL%' AND {AY} AND ownership_type='GOVERNMENT'"),
 "6. Ayurveda clinics (incl. govt dispensaries, practitioner listings)": one(f"SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE establishment_type LIKE 'CLINIC%' AND {AY}"),
 "   Ayurveda wellness / resort centres": one(f"SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE establishment_type LIKE 'WELLNESS%' AND {AY}"),
 "7. Ayurveda pharmacies (pure / Ayurveda-evidenced)": one("SELECT COUNT(*) FROM PHARMACIES WHERE pharmacy_type IN ('AYURVEDA','AYURVEDA + SIDDHA')"),
 "8. Combined Ayurveda + allopathic pharmacies (evidenced)": one("SELECT COUNT(*) FROM PHARMACIES WHERE pharmacy_type='AYURVEDA + ALLOPATHY'"),
 "9. Allopathic pharmacies (Ayurveda stock unverified)": one("SELECT COUNT(*) FROM PHARMACIES WHERE pharmacy_type LIKE 'ALLOPATHY%'"),
 "   Herbal medicine retailers (not counted as Ayurveda)": one("SELECT COUNT(*) FROM PHARMACIES WHERE pharmacy_type='HERBAL'"),
 "10. Distributors / wholesalers (all)": one("SELECT COUNT(*) FROM DISTRIBUTORS"),
 "    of which Ayurveda-evidenced by name/category": one("SELECT COUNT(*) FROM DISTRIBUTORS WHERE ayurveda_only_or_multi LIKE 'AYURVEDA%'"),
 "11. Multi-brand distributors (verified)": 0,
 "12. District-level stockists (verified)": 0,
 "13. Wholesalers (category says wholesaler)": one("SELECT COUNT(*) FROM DISTRIBUTORS WHERE distribution_category LIKE '%holesal%'"),
 "14. Manufacturers": one("SELECT COUNT(*) FROM MEDICINE_MANUFACTURERS"),
 "15. Integrated healthcare establishments (evidenced)": one("SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE pure_or_integrated='INTEGRATED'"),
 "Govt ISM institutions from official DMO(ISM) lists (Kannur only so far)": one("SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE establishment_type LIKE 'GOVERNMENT ISM%'"),
 "Govt modern-medicine institutions, DHS official list dated 2014": one("SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE establishment_type LIKE '%DHS official list 2014%'"),
 "Unique records (all types)": one("SELECT COUNT(*) FROM ESTABLISHMENTS_RAW"),
 "Records MEDIUM confidence (website corroborated)": one("SELECT COUNT(*) FROM ESTABLISHMENTS_RAW WHERE confidence='MEDIUM'"),
 "Records LOW confidence (single listing)": one("SELECT COUNT(*) FROM ESTABLISHMENTS_RAW WHERE confidence='LOW'"),
 "Records HIGH confidence (official list, current)": one("SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE confidence='HIGH'"),
 "Districts with Maps collection complete": f"{len(done)} / 14",
}
dash = [(k, v) for k, v in m.items()]
dash += [("", ""), ("Generated", datetime.datetime.now().isoformat(timespec="minutes")),
         ("Note", "Zero in a 'verified' row means not yet verified, NOT that none exist. Missing online records are not proof of absence.")]
ws = sheet("1. Executive Dashboard", rows=dash, cols=["Metric", "Value"]); ws.column_dimensions["A"].width = 75; ws.column_dimensions["B"].width = 30

sheet("2. All Ayurveda Doctors", "SELECT * FROM DOCTORS ORDER BY district, full_name")
sheet("3. Doctors Without Clinics", "SELECT * FROM DOCTORS WHERE practice_classification NOT LIKE 'A.%' ORDER BY district")
sheet("4. Doctors With Clinics", "SELECT * FROM DOCTORS WHERE practice_classification LIKE 'A.%' ORDER BY district")
sheet("5. Ayurveda Hospitals", f"SELECT * FROM CLINICS_AND_HOSPITALS WHERE establishment_type LIKE 'HOSPITAL%' AND {AY} ORDER BY district, name")
sheet("6. Ayurveda Clinics", f"SELECT * FROM CLINICS_AND_HOSPITALS WHERE establishment_type NOT LIKE 'HOSPITAL%' AND {AY} ORDER BY district, name")
sheet("7. Ayurveda Pharmacies", "SELECT * FROM PHARMACIES WHERE pharmacy_type IN ('AYURVEDA','AYURVEDA + SIDDHA') ORDER BY district, business_name")
sheet("8. Combined Ayur+Allo Pharm", "SELECT * FROM PHARMACIES WHERE pharmacy_type='AYURVEDA + ALLOPATHY' ORDER BY district")
sheet("9. Allopathic Pharmacies", "SELECT * FROM PHARMACIES WHERE pharmacy_type NOT IN ('AYURVEDA','AYURVEDA + SIDDHA','AYURVEDA + ALLOPATHY') ORDER BY district, pharmacy_type")
sheet("10. Ayurveda Distributors", "SELECT * FROM DISTRIBUTORS WHERE ayurveda_only_or_multi LIKE 'AYURVEDA%' ORDER BY district")
sheet("11. Wholesalers & Stockists", "SELECT * FROM DISTRIBUTORS ORDER BY district, distributor_name")
sheet("12. Medicine Manufacturers", "SELECT * FROM MEDICINE_MANUFACTURERS ORDER BY district")
sheet("13. Other Medical Profs", "SELECT * FROM OTHER_MEDICAL_PROFESSIONALS UNION ALL SELECT establishment_id, name, medical_system, '', 'NOT FOUND', '', establishment_type, district, address, phone, google_maps_url, source_url, source_id, confidence FROM CLINICS_AND_HOSPITALS WHERE NOT (" + AY + ")")
sheet("14. Distribution Networks", "SELECT * FROM DISTRIBUTION_NETWORK")
ds = []
for d in DISTRICTS:
    g = lambda sql: one(sql.replace("{D}", d.replace("'", "''")))
    ds.append([d, "YES" if d in done else "PENDING",
               g("SELECT COUNT(*) FROM ESTABLISHMENTS_RAW WHERE district='{D}'"),
               g(f"SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE district='{{D}}' AND establishment_type LIKE 'HOSPITAL%' AND {AY}"),
               g(f"SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS WHERE district='{{D}}' AND establishment_type NOT LIKE 'HOSPITAL%' AND {AY}"),
               g("SELECT COUNT(*) FROM DOCTORS WHERE district='{D}'"),
               g("SELECT COUNT(*) FROM PHARMACIES WHERE district='{D}' AND pharmacy_type LIKE 'AYURVEDA%'"),
               g("SELECT COUNT(*) FROM PHARMACIES WHERE district='{D}' AND pharmacy_type LIKE 'ALLOPATHY%'"),
               g("SELECT COUNT(*) FROM DISTRIBUTORS WHERE district='{D}'"),
               g("SELECT COUNT(*) FROM MEDICINE_MANUFACTURERS WHERE district='{D}'")])
sheet("15. District Summary", rows=ds, cols=["district", "maps_collection", "unique_records", "ayur_hospitals", "ayur_clinics",
      "ayur_doctor_listings", "ayur_pharmacies(incl combined)", "allopathic_pharmacies", "distributors_wholesalers", "manufacturers"])
sheet("16. Taluk Summary", f"""SELECT g.district, g.taluk, g.hq, g.villages_count,
  (SELECT COUNT(*) FROM ESTABLISHMENTS_RAW e WHERE e.taluk_nearest=g.taluk AND e.district=g.district) AS records,
  (SELECT COUNT(*) FROM CLINICS_AND_HOSPITALS e WHERE e.taluk_nearest=g.taluk AND e.district=g.district AND {AY}) AS ayur_establishments,
  (SELECT COUNT(*) FROM PHARMACIES e WHERE e.taluk_nearest=g.taluk AND e.district=g.district AND pharmacy_type LIKE 'AYURVEDA%') AS ayur_pharmacies,
  (SELECT COUNT(*) FROM PHARMACIES e WHERE e.taluk_nearest=g.taluk AND e.district=g.district) AS all_pharmacies,
  (SELECT COUNT(*) FROM DISTRIBUTORS e WHERE e.taluk_nearest IS NULL AND 0) + (SELECT COUNT(*) FROM DISTRIBUTORS e WHERE e.district=g.district AND
     abs(e.latitude-g.latitude)<0.15 AND abs(e.longitude-g.longitude)<0.15) AS distributors_within_15km,
  g.latitude, g.longitude FROM GEOGRAPHICAL_MASTER g ORDER BY g.district, g.taluk""")
sheet("17. Source Registry", "SELECT * FROM SOURCE_REGISTRY", link_cols=("url",))
sheet("18. Data Verification", """SELECT entity_type, confidence, verification_status, COUNT(*) AS records,
  SUM(possible_duplicate_of<>'') AS possible_duplicates, SUM(email<>'') AS with_email, SUM(phone<>'') AS with_phone,
  SUM(pin_code<>'') AS with_pin, SUM(operating_status<>'OPERATIONAL' AND operating_status<>'UNKNOWN') AS not_operational
  FROM ESTABLISHMENTS_RAW GROUP BY 1,2,3 ORDER BY 1,2""")
gaps = []
for d in DISTRICTS:
    st = "Maps: taluk-HQ searches done" if d in done else "Maps: PENDING"
    gaps.append([d, st, "NOT DONE", "NOT DONE (no public register found)", "NOT PARSED (district nic.in DMO-ISM page)",
                 "NOT DONE", "NOT DONE", "NOT DONE", "Village/panchayath-level & extra Malayalam term searches not run"])
gaps.append(["STATEWIDE", "", "", "Kerala State Medical Council (ISM) register: not publicly searchable online -> RTI / NCISM / association sources",
             "", "Drugs Control Dept licence lists not located online", "", "OSM Overpass: connection reset from this environment", ""])
sheet("19. Research Coverage Gaps", rows=gaps, cols=["district", "google_maps", "panchayath_level_search", "doctor_register",
      "govt_institution_list", "drug_licence_records", "justdial_indiamart_practo", "distribution_relationships", "remaining_gap"])
sheet("Search Log", "SELECT * FROM SEARCH_LOG ORDER BY district, search_term")
sheet("Geographical Master", "SELECT * FROM GEOGRAPHICAL_MASTER ORDER BY district, taluk")

os.makedirs(f"{P}/deliverables", exist_ok=True)
out = f"{P}/deliverables/Kerala_Healthcare_Ayurveda_Master.xlsx"; wb.save(out)
json.dump({"metrics": m, "districts_done": done, "district_summary": ds}, open(f"{P}/checkpoints/metrics.json", "w"), indent=1, default=str)
print("saved", out, "sheets:", len(wb.sheetnames))
