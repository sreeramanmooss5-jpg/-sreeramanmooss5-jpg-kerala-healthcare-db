"""Build the Kerala healthcare database from collected raw sources.

Reads raw/maps/d*.csv (Google Maps via the local scraper kit), checkpoints/geo_taluks.json and
sources/ind_adm2.geojson; writes db/kerala_healthcare.sqlite, deliverables/csv/*.csv and a stats JSON.
Prints only counts: scraped values stay in the files.
Classification is conservative: a label is set only when the listing's own text evidences it;
otherwise the field says UNVERIFIED / UNKNOWN. Nothing is inferred into registration or licence fields.
"""
import csv, glob, json, os, re, sqlite3, datetime, hashlib, math, collections
from shapely.geometry import shape, Point
from shapely.prepared import prep

P = "/home/user/kerala-healthcare-db"
TODAY = datetime.date.today().isoformat()
DISTRICTS = ["Thiruvananthapuram", "Kollam", "Pathanamthitta", "Alappuzha", "Kottayam", "Idukki", "Ernakulam",
             "Thrissur", "Palakkad", "Malappuram", "Kozhikode", "Wayanad", "Kannur", "Kasaragod"]

# ---------- geography ----------
gj = json.load(open(f"{P}/sources/ind_adm2.geojson"))
POLY = {}
for f in gj["features"]:
    n = f["properties"].get("shapeName")
    if n in DISTRICTS and n not in POLY:
        POLY[n] = prep(shape(f["geometry"]))
assert len(POLY) == 14, POLY.keys()
TALUKS = json.load(open(f"{P}/checkpoints/geo_taluks.json"))

def district_of(lat, lon):
    pt = Point(lon, lat)
    for d, pg in POLY.items():
        if pg.contains(pt):
            return d
    return None

def nearest_taluk(lat, lon, district):
    best, bd = None, 1e9
    for t in TALUKS:
        if t["district"] != district:
            continue
        dd = (t["lat"] - lat) ** 2 + ((t["lon"] - lon) * math.cos(math.radians(lat))) ** 2
        if dd < bd:
            best, bd = t["taluk"], dd
    return best

# ---------- classification ----------
AYUR = re.compile(r"ayur|ആയുർ|ആയുര്|vaidya|vaidhya|വൈദ്യ|oushadh|aushadh|ousadh|ഔഷധ|panchakarm|പഞ്ചകർ|kottakkal|"
                  r"arya vaidya|nagarjuna|kerala ayurveda|sitaram|vaidyaratnam|pankajakasthuri|kandamkulathy|ashtavaidya|"
                  r"marma|kalari|dhanwantar|dhanvantar", re.I)
HOMEO = re.compile(r"homoeo|homeo|ഹോമിയോ", re.I)
SIDDHA = re.compile(r"siddha|സിദ്ധ", re.I)
UNANI = re.compile(r"unani|യുനാനി", re.I)
DENTAL = re.compile(r"dental|dentist|ദന്ത", re.I)
PHYSIO = re.compile(r"physio", re.I)
ALLO = re.compile(r"allopath|english medicine|medicals\b|chemist|druggist|surgicals|\bmbbs\b|\bmd\b|polyclinic|"
                  r"multi ?speciality|super ?speciality|medical college", re.I)
HERBAL = re.compile(r"herbal|herb\b|ഹെർബൽ", re.I)
WHOLESALE = re.compile(r"wholesal|distribut|stockist|agenc|\bc ?& ?f\b|super stockist|dealer|supplier|traders|enterprises", re.I)
GOVT = re.compile(r"\bgovt\b|government|സർക്കാർ|\bgad\b|\bnhm\b|district ayurveda hospital|taluk ayurveda|"
                  r"ayurveda dispensary|esi\b|\bphc\b|\bchc\b|primary health|community health|family health centre", re.I)
DR = re.compile(r"^\s*(dr\.?|ഡോ)", re.I)

def cat_family(cat):
    c = (cat or "").lower()
    if any(k in c for k in ["pharmacy", "drug store", "drugstore", "chemist", "medical store", "മെഡിക്കൽ സ്റ്റോർ",
                            "oriental medicine store", "herbal medicine store", "herb shop", "organic drug"]):
        return "PHARMACY"
    if any(k in c for k in ["wholesal", "distribution", "supplier", "medical supply", "surgical supply", "exporter"]):
        return "TRADE"
    if any(k in c for k in ["pharmaceutical company", "manufacturer"]):
        return "MANUFACTURER"
    if any(k in c for k in ["hospital", "ആശുപത്രി", "nursing home", "medical center", "medical centre"]):
        return "HOSPITAL"
    if any(k in c for k in ["clinic", "ക്ലിനിക", "practitioner", "പ്രാക്ടീഷണര", "doctor", "homeopath",
                            "pregnancy care", "eye care", "consultant", "physiotherap", "dentist"]):
        return "CLINIC"
    if any(k in c for k in ["resort", "retreat", "wellness", "spa", "yoga"]):
        return "WELLNESS"
    return "OTHER"

def classify(r):
    name, cat, cats = r["title"], r["category"], r.get("categories", "")
    text = " ".join([name, cat, cats])
    basis = []
    fam = cat_family(cat)
    # medical system: from name/category text only
    systems = []
    if AYUR.search(text): systems.append("AYURVEDA")
    if HOMEO.search(text): systems.append("HOMOEOPATHY")
    if SIDDHA.search(text): systems.append("SIDDHA")
    if UNANI.search(text): systems.append("UNANI")
    allo = bool(ALLO.search(text))
    if allo: systems.append("MODERN_MEDICINE")
    if DENTAL.search(text): systems.append("DENTAL")
    if PHYSIO.search(text): systems.append("PHYSIOTHERAPY")
    if "ayurvedic" in cat.lower() or "ആയുർവേദ" in cat: systems = ["AYURVEDA"] + [s for s in systems if s != "AYURVEDA"]
    if len(systems) > 1: system = "INTEGRATED(" + "+".join(dict.fromkeys(systems)) + ")"
    elif systems: system = systems[0]
    else: system = "UNKNOWN"
    basis.append(f"family={fam} from google category")
    if systems: basis.append("system evidenced by name/category keywords")

    etype = fam
    if fam in ("PHARMACY", "TRADE") and WHOLESALE.search(text) and fam != "MANUFACTURER":
        etype = "DISTRIBUTOR_WHOLESALER" if (fam == "TRADE" or "wholesal" in text.lower()) else fam
    if fam == "TRADE" and etype == "TRADE":
        etype = "DISTRIBUTOR_WHOLESALER" if re.search(r"wholesal|distribut", cat, re.I) else "MEDICAL_SUPPLY_RETAIL"
    if fam == "CLINIC" and DR.search(name):
        etype = "DOCTOR_LISTING"
    if fam == "OTHER" and AYUR.search(text) and re.search(r"pharmac|ഫാർമസി|shop|store|kada|കട", text, re.I):
        etype = "PHARMACY"; basis.append("pharmacy inferred from name keyword")
    if fam == "OTHER" and AYUR.search(text) and re.search(r"hospital|ആശുപത്രി|clinic|vaidyasala|വൈദ്യശാല|nursing", text, re.I):
        etype = "CLINIC" if not re.search(r"hospital|ആശുപത്രി", text, re.I) else "HOSPITAL"
    return etype, system, "; ".join(basis)

def pharmacy_class(r, system):
    t = " ".join([r["title"], r["category"], r.get("categories", "")]).lower()
    ay = system.startswith("AYURVEDA") or "AYURVEDA" in system
    al = "MODERN_MEDICINE" in system
    if ay and al:
        return "4. Ayurveda and allopathic combined pharmacy", "AYURVEDA + ALLOPATHY", "YES", "YES", "YES"
    if "SIDDHA" in system and ay:
        return "6. Siddha and Ayurveda pharmacy", "AYURVEDA + SIDDHA", "YES", "UNVERIFIED", "UNVERIFIED"
    if ay and "wholesal" in t:
        return "10. Ayurvedic medicine wholesale shop", "AYURVEDA", "YES", "UNVERIFIED", "UNVERIFIED"
    if ay and re.search(r"hospital|ആശുപത്രി|vaidyasala|വൈദ്യശാല", t):
        return "7/8. Ayurveda pharmacy attached to hospital/clinic (name indicates; attachment UNVERIFIED)", "AYURVEDA", "YES", "UNVERIFIED", "UNVERIFIED"
    if ay and re.search(r"pharmac|ഫാർമസി|oushadh|aushadh|ഔഷധ", t):
        return "1. Pure Ayurveda pharmacy (name/category evidence; stock UNVERIFIED)", "AYURVEDA", "YES", "UNVERIFIED", "UNVERIFIED"
    if ay:
        return "2. Ayurveda medicine retail shop", "AYURVEDA", "YES", "UNVERIFIED", "UNVERIFIED"
    if re.search(r"herbal medicine store|herb shop", t) or HERBAL.search(r["title"]):
        return "12. Herbal medicine retailer (not classed Ayurveda without evidence)", "HERBAL", "UNVERIFIED", "UNVERIFIED", "UNVERIFIED"
    if "HOMOEOPATHY" in system:
        return "Homoeopathy pharmacy (outside 12-class Ayurveda scheme)", "HOMOEOPATHY", "NO EVIDENCE", "NO EVIDENCE", "NO"
    if "veterinary" in t:
        return "Veterinary pharmacy (out of scope)", "VETERINARY", "NO EVIDENCE", "NO EVIDENCE", "NO"
    return ("Allopathic / general pharmacy (Ayurveda stock UNVERIFIED; candidate for class 5 after verification)",
            "ALLOPATHY (inferred from generic pharmacy category)", "UNVERIFIED", "LIKELY", "UNVERIFIED")

def pin_of(addr):
    m = re.findall(r"\b(6[789]\d{4})\b", addr or "")
    return m[-1] if m else ""

def norm_phone(p):
    d = re.sub(r"\D", "", p or "")
    if d.startswith("91") and len(d) == 12: d = d[2:]
    if d.startswith("0") and len(d) == 11: d = d[1:]
    return "+91" + d if len(d) == 10 else (p or "")

def norm_name(n):
    return re.sub(r"[^a-z0-9ഀ-ൿ]", "", (n or "").lower())

def rid(prefix, key):
    return prefix + "-" + hashlib.sha1(key.encode()).hexdigest()[:10].upper()

GSTIN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

# ---------- load ----------
os.makedirs(f"{P}/db", exist_ok=True); os.makedirs(f"{P}/deliverables/csv", exist_ok=True)
dbf = f"{P}/db/kerala_healthcare.sqlite"
if os.path.exists(dbf): os.remove(dbf)
con = sqlite3.connect(dbf); con.executescript(open(f"{P}/scripts/schema.sql").read())

stats = collections.Counter(); seen = {}; rows = []; search_log = collections.defaultdict(lambda: [0, 0, 0])
sources = []
for f in sorted(glob.glob(f"{P}/raw/maps/d*.csv")):
    stem = os.path.basename(f)[:-4]
    sid = "SRC-GMAPS-" + stem.upper()
    code, _, rest = stem.partition("_")
    dname = rest.replace("_retry", "").replace("_", " ").title()
    method = (f"Grid search (4x4 tiles, deep-scan, depth 6), 6 Ayurveda terms (EN+ML), district {dname}"
              + (" - retry of failed tiles" if stem.endswith("_retry") else "")) if code.startswith("dg") \
        else f"Taluk-HQ-centred searches, 13 terms (EN+ML), depth 2, district {dname}"
    sources.append((sid, os.path.basename(f), "Google Maps business listings (local scraper kit, public listing data)",
                    method,
                    datetime.date.fromtimestamp(os.path.getmtime(f)).isoformat(), TODAY, "LOW-MEDIUM (commercial listing; self-reported by businesses)", "ACCESSIBLE", ""))
    for r in csv.DictReader(open(f, encoding="utf-8-sig")):
        stats["raw_rows"] += 1
        key = r.get("place_id") or r.get("cid") or r.get("data_id") or (r["title"] + r["address"])
        term = r.get("input_id", "")
        search_log[(dname, term)][0] += 1
        if key in seen:
            stats["exact_duplicates_removed"] += 1
            seen[key]["_terms"].add(term)
            continue
        try: lat, lon = float(r["latitude"]), float(r["longitude"])
        except ValueError: lat = lon = None
        dist = district_of(lat, lon) if lat is not None else None
        if dist is None:
            stats["outside_kerala_or_no_coords_excluded"] += 1
            continue
        r["_terms"] = {term}; r["_sid"] = sid; r["_lat"], r["_lon"], r["_dist"] = lat, lon, dist
        r["_search_district"] = dname
        seen[key] = r; rows.append(r); search_log[(dname, term)][1] += 1

# fuzzy duplicate flagging (never merged): same normalised name + same phone, or same name within ~75 m
by_name = collections.defaultdict(list)
for r in rows: by_name[norm_name(r["title"])].append(r)
for k, grp in by_name.items():
    for i, a in enumerate(grp):
        for b in grp[:i]:
            close = abs(a["_lat"] - b["_lat"]) < 0.0007 and abs(a["_lon"] - b["_lon"]) < 0.0007
            if (a["phone"] and norm_phone(a["phone"]) == norm_phone(b["phone"])) or close:
                a["_dup"] = b.get("place_id") or b.get("cid"); stats["possible_duplicates_flagged"] += 1; break

ins = lambda t, d: con.execute(f"INSERT INTO {t} ({','.join(d)}) VALUES ({','.join('?' * len(d))})", list(d.values()))
for s in json.load(open(f"{P}/sources/source_inventory.json")) + sources:
    con.execute("INSERT INTO SOURCE_REGISTRY VALUES (?,?,?,?,?,?,?,?,?)", s)
for t in TALUKS:
    ins("GEOGRAPHICAL_MASTER", {"geo_id": rid("GEO", t["district"] + t["taluk"]), "level": "TALUK", "district": t["district"],
        "taluk": t["taluk"], "hq": t["hq"], "latitude": t["lat"], "longitude": t["lon"], "villages_count": t["villages"],
        "rto_code": t["rto"], "source_id": "SRC-WIKI-TALUKS"})

out = collections.defaultdict(list)
for r in rows:
    etype, system, basis = classify(r)
    pin = pin_of(r["address"]); phone = norm_phone(r["phone"])
    email = r.get("emails", "").split(",")[0].strip() if r.get("emails") else ""
    socials = "; ".join(x for x in [r.get(k, "") for k in ("instagram", "facebook", "linkedin", "youtube", "x", "tiktok")] if x)
    conf = "MEDIUM" if (r.get("website") and (email or socials)) else "LOW"   # website corroborated by the kit's crawl
    status = {"": "UNKNOWN"}.get(r.get("status", ""), r.get("status", "UNKNOWN"))
    taluk = nearest_taluk(r["_lat"], r["_lon"], r["_dist"])
    pid = r.get("place_id") or r.get("cid") or r["title"]
    base = dict(name=r["title"], district=r["_dist"], taluk=taluk, pin=pin, addr=r["address"], lat=r["_lat"], lon=r["_lon"],
                phone=phone, email=email, web=r.get("website", ""), url=r.get("link", ""), status=status, conf=conf, sid=r["_sid"])
    stats[f"etype:{etype}"] += 1
    ins("ESTABLISHMENTS_RAW", {"record_id": rid("REC", pid), "name": r["title"], "google_category": r["category"],
        "google_categories": r.get("categories", ""), "entity_type": etype, "medical_system": system, "district": r["_dist"],
        "taluk_nearest": taluk, "pin_code": pin, "address": r["address"], "latitude": r["_lat"], "longitude": r["_lon"],
        "phone": phone, "email": email, "website": r.get("website", ""), "google_maps_url": r.get("link", ""), "place_id": pid,
        "operating_status": status, "review_count": r.get("review_count") or None, "review_rating": r.get("review_rating") or None,
        "social_links": socials, "search_terms": "; ".join(sorted(r["_terms"])), "source_id": r["_sid"], "collected_date": TODAY,
        "confidence": conf, "verification_status": "SINGLE SOURCE (Google Maps)" + ("; website corroborated" if conf == "MEDIUM" else ""),
        "possible_duplicate_of": r.get("_dup", ""), "classification_basis": basis})
    common_ver = "SINGLE SOURCE (Google Maps)" + ("; website corroborated" if conf == "MEDIUM" else "")
    if etype == "PHARMACY":
        pc, ptype, s_ay, s_mod, both = pharmacy_class(r, system)
        stats[f"pharm:{ptype}"] += 1
        ins("PHARMACIES", {"pharmacy_id": rid("PH", pid), "business_name": r["title"], "pharmacy_classification": pc,
            "pharmacy_type": ptype, "sells_ayurveda": s_ay, "sells_modern_medicine": s_mod, "sells_both": both,
            "drug_licence_number": "NOT PUBLICLY FOUND", "brands_stocked": "UNVERIFIED",
            "buys_direct_from_manufacturer": "UNKNOWN", "buys_via_distributor": "UNKNOWN", "address": r["address"],
            "district": r["_dist"], "taluk_nearest": taluk, "pin_code": pin, "latitude": r["_lat"], "longitude": r["_lon"],
            "phone": phone, "email": email, "website": r.get("website", ""), "google_maps_url": r.get("link", ""),
            "operating_status": status, "source_url": r.get("link", ""), "source_id": r["_sid"], "confidence": conf,
            "verification_status": common_ver, "verification_date": TODAY})
    elif etype in ("HOSPITAL", "CLINIC", "WELLNESS"):
        own = "GOVERNMENT" if GOVT.search(r["title"] + " " + r["category"]) else ("PRIVATE" if "private" in r["category"].lower() else "UNKNOWN")
        pk = "YES (name/category)" if re.search(r"panchakarm|പഞ്ചകർ", r["title"] + r["category"] + r.get("categories", ""), re.I) else "UNVERIFIED"
        ins("CLINICS_AND_HOSPITALS", {"establishment_id": rid("EST", pid), "name": r["title"], "establishment_type": etype + " / " + r["category"],
            "medical_system": system, "pure_or_integrated": "INTEGRATED" if system.startswith("INTEGRATED") else ("PURE AYURVEDA" if system == "AYURVEDA" else system),
            "ownership_type": own, "panchakarma": pk, "inpatient": "UNVERIFIED", "outpatient": "UNVERIFIED", "beds": "NOT DISCLOSED",
            "address": r["address"], "district": r["_dist"], "taluk_nearest": taluk, "pin_code": pin, "latitude": r["_lat"],
            "longitude": r["_lon"], "phone": phone, "email": email, "website": r.get("website", ""), "google_maps_url": r.get("link", ""),
            "social_links": socials, "operating_status": status, "source_url": r.get("link", ""), "source_id": r["_sid"],
            "confidence": conf, "verification_status": common_ver, "verification_date": TODAY})
        stats[f"est:{etype}:{'AYUR' if 'AYURVEDA' in system else 'OTHER'}:{own}"] += 1
    elif etype == "DISTRIBUTOR_WHOLESALER":
        ins("DISTRIBUTORS", {"distributor_id": rid("DIS", pid), "distributor_name": r["title"], "distribution_category": r["category"],
            "brands": "UNVERIFIED", "products": "UNVERIFIED", "districts_covered": "UNVERIFIED (located in " + r["_dist"] + ")",
            "office_address": r["address"], "district": r["_dist"], "pin_code": pin, "latitude": r["_lat"], "longitude": r["_lon"],
            "phone": phone, "email": email, "website": r.get("website", ""), "gstin": "NOT PUBLICLY FOUND", "gstin_format_valid": "",
            "drug_wholesale_licence": "NOT PUBLICLY FOUND",
            "ayurveda_only_or_multi": "AYURVEDA (name/category evidence)" if system == "AYURVEDA" else ("MULTI-CATEGORY (evidence)" if system.startswith("INTEGRATED") else "UNKNOWN"),
            "distributes_allopathic": "UNVERIFIED", "supplies_pharmacies": "UNVERIFIED", "supplies_hospitals": "UNVERIFIED",
            "supplies_clinics": "UNVERIFIED", "supplies_institutions": "UNVERIFIED", "google_maps_url": r.get("link", ""),
            "operating_status": status, "source_url": r.get("link", ""), "source_id": r["_sid"], "confidence": conf,
            "verification_status": common_ver, "verification_date": TODAY})
        stats[f"dist:{'AYUR' if 'AYURVEDA' in system else 'OTHER'}"] += 1
    elif etype == "MANUFACTURER":
        ins("MEDICINE_MANUFACTURERS", {"manufacturer_id": rid("MFR", pid), "company_name": r["title"], "manufacturing_location": r["address"],
            "district": r["_dist"], "licences": "NOT PUBLICLY FOUND", "brands": "UNVERIFIED", "product_categories": r["category"],
            "medical_system": system, "phone": phone, "email": email, "website": r.get("website", ""), "google_maps_url": r.get("link", ""),
            "source_url": r.get("link", ""), "source_id": r["_sid"], "confidence": conf, "verification_status": common_ver})
    elif etype == "DOCTOR_LISTING":
        if "AYURVEDA" in system or system == "UNKNOWN" and "alternative medicine" in r["category"].lower():
            ins("DOCTORS", {"doctor_id": rid("DOC", pid), "full_name": r["title"], "registration_number": "NOT FOUND (no public ISM register accessible)",
                "registration_authority": "Kerala State Medical Council (ISM) - register not publicly searchable", "registration_status": "UNVERIFIED",
                "qualification": "UNVERIFIED", "specialisation": "UNVERIFIED", "district": r["_dist"], "town": taluk, "clinic_name": "",
                "professional_phone": phone, "professional_email": email, "website": r.get("website", ""), "google_maps_url": r.get("link", ""),
                "practice_classification": "F. Practising at a listed location; clinic ownership not evidenced" ,
                "practice_status_confidence": "LOW (single business listing)", "medical_system": system if system != "UNKNOWN" else "AYURVEDA/ALTERNATIVE (category)",
                "source_url": r.get("link", ""), "source_id": r["_sid"], "verification_date": TODAY, "confidence": "LOW"})
            stats["doctors_ayur_listing"] += 1
        else:
            ins("OTHER_MEDICAL_PROFESSIONALS", {"professional_id": rid("PRO", pid), "name": r["title"], "medical_system": system,
                "registration_number": "NOT FOUND", "practice_details": r["category"], "district": r["_dist"], "address": r["address"],
                "phone": phone, "google_maps_url": r.get("link", ""), "source_url": r.get("link", ""), "source_id": r["_sid"], "confidence": "LOW"})
            stats["other_professional_listing"] += 1
    else:
        stats["other_or_out_of_scope"] += 1

# ---------- official government ISM institution lists (HIGH) + cross-reference to Maps ----------
import difflib
gov_f = f"{P}/checkpoints/govt_ism_institutions.json"
gov = json.load(open(gov_f)) if os.path.exists(gov_f) else []
def gkey(n):
    n = n.lower().replace("govt.", "government").replace("govt", "government")
    return re.sub(r"[^a-z]", "", n)
# match only against Google Maps listings, never against the DHS modern-medicine list rows
maps_est = con.execute("SELECT establishment_id, name, district FROM CLINICS_AND_HOSPITALS WHERE source_id LIKE 'SRC-GMAPS-%'").fetchall()
GENERIC = re.compile(r"government|govt|ayurved[a-z]*|ayurvedic|dispensary|hospital|homoeo[a-z]*|siddha|unani|naturopathy|yoga|ism|district|taluk|"
                     r"panchakarma|centre|center|clinic|aushadhalaya|vaidyasala|nrhm|nhm|nam|special|speciality|unit|research|institute|the|of|and")
def placekey(n): return re.sub(r"[^a-z]", "", GENERIC.sub(" ", n.lower()))
# one-to-one: candidate pairs need a similar full name AND a matching place part; best pairs assigned first
cand = []
for gi, g in enumerate(gov):
    pg = placekey(g["name"])
    for eid, n, d in maps_est:
        if d != g["district"] or not pg: continue
        sc = difflib.SequenceMatcher(None, gkey(g["name"]), gkey(n)).ratio()
        if sc < 0.85: continue
        pn = placekey(n)
        if pn and (pg in pn or pn in pg or difflib.SequenceMatcher(None, pg, pn).ratio() >= 0.9):
            cand.append((sc, gi, eid))
assign, used = {}, set()
for sc, gi, eid in sorted(cand, reverse=True):
    if gi in assign or eid in used: continue
    assign[gi] = (eid, sc); used.add(eid)
for gi, g in enumerate(gov):
    best, score = assign.get(gi, (None, 0))
    matched = score >= 0.85
    if matched:
        con.execute("UPDATE CLINICS_AND_HOSPITALS SET confidence='HIGH', ownership_type='GOVERNMENT', verification_status=verification_status||'; matched official DMO(ISM) list', verification_date=? WHERE establishment_id=?", (TODAY, best))
        stats["govt_official_matched_to_maps"] += 1
    else:
        ins("CLINICS_AND_HOSPITALS", {"establishment_id": rid("GOV", g["district"] + g["name"] + str(gi)), "name": g["name"],
            "establishment_type": "GOVERNMENT ISM INSTITUTION (official list)", "medical_system": "AYURVEDA" if re.search(r"ayur", g["name"], re.I) else "ISM (per official list)",
            "pure_or_integrated": "PURE AYURVEDA" if re.search(r"ayur", g["name"], re.I) else "UNKNOWN", "ownership_type": "GOVERNMENT",
            "district": g["district"], "source_url": g["source_url"], "source_id": g["source_id"], "confidence": "HIGH",
            "verification_status": "OFFICIAL LIST (no Google Maps match yet)", "verification_date": TODAY})
        stats["govt_official_unmatched_added"] += 1
con.commit()

# ---------- official DHS modern-medicine institution list (2014) ----------
dhs_f = f"{P}/checkpoints/govt_dhs_modern_institutions.json"
dhs = json.load(open(dhs_f)) if os.path.exists(dhs_f) else []
DHS_TYPE = {"GEN H": "General Hospital", "DH": "District Hospital", "DMH": "District Mental Health/Hospital", "SPECIALITY": "Speciality Hospital",
            "THQH": "Taluk Headquarters Hospital", "TH": "Taluk Hospital", "CHC": "Community Health Centre", "24X7 PHC": "24x7 Primary Health Centre",
            "PHC": "Primary Health Centre", "DTBC": "District TB Centre", "TBC": "TB Centre", "TBCLINIC": "TB Clinic", "MMU": "Mobile Medical Unit",
            "MOB": "Mobile Unit", "GD": "Government Dispensary", "GH": "Government Hospital (other)"}
for gi, g in enumerate(dhs):
    ayur = bool(re.search(r"ayur", g["name"], re.I))
    ins("CLINICS_AND_HOSPITALS", {"establishment_id": rid("DHS", g["district"] + g["name"] + str(gi)), "name": g["name"],
        "establishment_type": "GOVERNMENT " + DHS_TYPE.get(g["type_code"], g["type_code"]) + " (DHS official list 2014)",
        "medical_system": "AYURVEDA (per institution name)" if ayur else "ALLOPATHY / MODERN MEDICINE (per DHS list)",
        "pure_or_integrated": "UNKNOWN", "ownership_type": "GOVERNMENT", "beds": str(g["sanctioned_beds"]) + " sanctioned (2014)",
        "municipality_or_panchayath": g["lsg_or_block"] if g["type_code"] not in ("CHC", "24X7 PHC", "PHC") else "",
        "district": g["district"], "phone": g["phone_official"], "source_url": "https://wiki.openstreetmap.org/w/images/c/ca/Kerala_Govt_Health_Facilities.pdf",
        "source_id": "SRC-OSM-HEALTH-PDF", "confidence": "MEDIUM",
        "verification_status": "OFFICIAL LIST DATED 2014 (p." + str(g["pdf_page"]) + "); current operating status not verified; district basis: " + g["district_basis"],
        "verification_date": TODAY})
    stats["dhs_2014_institutions_added"] += 1
con.commit()

for (d, term), (disc, added, _) in search_log.items():
    con.execute("INSERT INTO SEARCH_LOG (district,locality,search_term,source,date_searched,results_discovered,records_added,records_requiring_verification,coverage_gaps) VALUES (?,?,?,?,?,?,?,?,?)",
                (d, "all taluk HQs of district", term, "Google Maps", TODAY, disc, added, added, "village/panchayath-level searches not yet run"))
con.commit()
stats["unique_records"] = len(rows)
json.dump(stats, open(f"{P}/checkpoints/build_stats.json", "w"), indent=1, ensure_ascii=False)
for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
    cur = con.execute(f"SELECT * FROM {t}")
    with open(f"{P}/deliverables/csv/{t}.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow([c[0] for c in cur.description]); w.writerows(cur)
    print(f"{t}: {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]}")
print({k: v for k, v in stats.items() if not k.startswith(("etype", "est", "pharm", "dist"))})
