"""Contact directory: publicly listed business contact details (Google Maps listing + the business's own website).
No owner names, reviews or reviewer data are exported. Blank = not publicly found (never filled by assumption)."""
import sqlite3, glob, collections
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
P = "/home/user/kerala-healthcare-db"
con = sqlite3.connect(glob.glob(f"{P}/db/*.sqlite")[0])
COLS = [("name","Name"),("entity_type","Type"),("medical_system","Medical system"),("google_category","Google category"),
        ("phone","Phone"),("email","Email (from business website)"),("address","Address"),("pin_code","PIN"),
        ("district","District"),("taluk_nearest","Nearest taluk (approx.)"),("website","Website"),("google_maps_url","Google Maps link"),
        ("social_links","Social links"),("operating_status","Status on Maps"),("confidence","Confidence"),("possible_duplicate_of","Possible duplicate of")]
rows = con.execute(f"SELECT {','.join(c for c,_ in COLS)} FROM ESTABLISHMENTS_RAW WHERE medical_system LIKE '%AYUR%' AND entity_type IN ('DOCTOR_LISTING','CLINIC','HOSPITAL','WELLNESS','PHARMACY','MEDICAL_SUPPLY_RETAIL') ORDER BY district, entity_type, name").fetchall()
wb = Workbook(); ws0 = wb.active; ws0.title = "Summary"
hdr_fill = PatternFill("solid", fgColor="1F4E78")
def sheet(ws, data):
    ws.append([h for _, h in COLS])
    for c in ws[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = hdr_fill
    for r in data: ws.append(list(r))
    ws.freeze_panes = "B2"; ws.auto_filter.ref = ws.dimensions
    for col, w in zip("ABCDEFGHIJKLMNOP", [40,22,18,24,18,30,60,8,18,20,35,40,40,14,11,16]): ws.column_dimensions[col].width = w
sheet(wb.create_sheet("All Kerala"), rows)
byd = collections.defaultdict(list)
for r in rows: byd[r[8] or "UNKNOWN"].append(r)
ws0.append(["District", "Records", "With phone", "With email", "With address", "With website"])
for c in ws0[1]: c.font = Font(bold=True)
tot = [0]*5
for d in sorted(byd):
    rr = byd[d]; vals = [len(rr), sum(bool(x[4]) for x in rr), sum(bool(x[5]) for x in rr), sum(bool(x[6]) for x in rr), sum(bool(x[10]) for x in rr)]
    ws0.append([d] + vals); tot = [a+b for a, b in zip(tot, vals)]
    sheet(wb.create_sheet(d[:31]), rr)
ws0.append(["TOTAL"] + tot)
g = con.execute("SELECT name, establishment_type, medical_system, district, municipality_or_panchayath, phone, beds, source_url, confidence, verification_status FROM CLINICS_AND_HOSPITALS WHERE verification_status LIKE '%matched official DMO(ISM) list%' OR (establishment_type LIKE 'GOVERNMENT%' AND (establishment_type LIKE '%ISM%' OR medical_system LIKE '%AYUR%')) ORDER BY district, establishment_type, name").fetchall()
wg = wb.create_sheet("Govt Ayurveda-ISM (official)", 1)
wg.append(["Name","Type","Medical system","District","LSG / block","Official phone","Beds","Source","Confidence","Verification note"])
for c in wg[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = hdr_fill
for r in g: wg.append(list(r))
wg.freeze_panes = "B2"; wg.auto_filter.ref = wg.dimensions
ws0.append(["Government institutions from official lists (separate sheet)", len(g), sum(bool(x[5]) for x in g)])
ws0.append([]); ws0.append(["Blank cells mean the detail was not publicly listed; nothing is filled in by assumption."])
ws0.append(["Emails come only from the business's own website; listings without a website have no email."])
ws0.append(["Scope: Ayurveda doctors, clinics, hospitals, wellness centres and pharmacies only. Manufacturers and distributors are excluded (a vaidyasala listed only as a manufacturer is excluded too)."])
ws0.append(["Coverage is limited to the districts and searches run so far; see the master workbook's Search Log."])
out = f"{P}/deliverables/Kerala_Ayurveda_Doctors_Clinics_Pharmacies.xlsx"; wb.save(out)
print("saved", out); print("TOTAL records/phone/email/address/website:", tot)
