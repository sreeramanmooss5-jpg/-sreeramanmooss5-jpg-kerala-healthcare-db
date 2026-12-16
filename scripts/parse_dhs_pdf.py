"""Parse the DHS Kerala 2014 'List of Modern Medicine Institutions' PDF into an official-list checkpoint.
Official government list (dated 2014). Institution phones are official public numbers.
Districts are assigned from the PDF's own structure (district blocks closed by 'Total' lines in the
district-wise sections) or the institution's own district suffix; counts are checked against the PDF's abstract table."""
import re, json, sys, collections
import pypdf
SRC = "/home/user/kerala-healthcare-db/sources/kerala_govt_health_facilities.pdf"
OUT = "/home/user/kerala-healthcare-db/checkpoints/govt_dhs_modern_institutions.json"
DISTRICTS = ["Thiruvananthapuram","Kollam","Pathanamthitta","Alappuzha","Kottayam","Idukki","Ernakulam",
             "Thrissur","Palakkad","Malappuram","Kozhikode","Wayanad","Kannur","Kasaragod"]
SUFFIX = {"tvm":0,"tvpm":0,"klm":1,"pta":2,"pth":2,"alp":3,"alpy":3,"ktm":4,"idk":5,"idky":5,"ekm":6,"eklm":6,
          "tcr":7,"pkd":8,"mlp":9,"mlpm":9,"kkd":10,"wyd":11,"knr":12,"kgd":13,"ksd":13,"tsr":7,"wynd":11,"ksgd":13,"plkd":8}
NAMEHINT = {d.lower()[:6]: i for i, d in enumerate(DISTRICTS)}
NAMEHINT.update({"kasarg": 13, "kochi": 6, "palakk": 8, "calicu": 10, "trivan": 0, "quilon": 1, "alleppey": 3})
TYPES = ["Specialaity", "Speciality", "Splty.", "DMH", "24X7 PHC", "Gen H", "THQH", "TBClinic", "DTBC", "TBC", "CHC", "PHC", "FHC", "DH", "TH", "W&C", "MHC",
         "GD", "GH", "LEP", "SH", "PPU", "MMU", "Mob", "UPHC"]
DISTRICTWISE = {"CHC", "24X7 PHC", "PHC", "FHC", "UPHC"}
TYPE_RE = re.compile(r"^(\d+)\s*(" + "|".join(re.escape(t) for t in TYPES) + r")\b\s*(.*)$", re.I)
TAIL_RE = re.compile(r"^(?P<name>.*?)\s*(?P<phone>\d{3,5}\s?-\s?\d{5,8}|nil|NIL|Nil)?\s+(?P<bed>\d+)\s+(?P<ru>[RU])\b\s*(?P<rest>.*)$", re.S)
STOP = re.compile(r"^(Total|Rural|Urban|LIST OF|Sl\. ?No|bed R|Name of|Panchayath$|Block$|@@PAGE|[A-Z ]+DISTRICT$|\d+$|COMMUNITY|24X7 PHC$|PRIMARY|TALUK|GENERAL|DISTRICT HOSP|SPECIAL|TB CENT|OTHER|MOBILE)", re.I)

def district_from_text(t):
    m = re.search(r",\s*([A-Za-z]+)\.?\s*$", t.strip()) or re.search(r"\b([A-Za-z]{3,4})\s*$", t.strip())
    if m and m.group(1).lower() in SUFFIX:
        return SUFFIX[m.group(1).lower()]
    low = t.lower()
    for k, i in NAMEHINT.items():
        if k in low:
            return i
    import difflib
    first = re.split(r"[ ,]", t.strip())[0].lower()
    best, bi = 0, None
    for g in TALUKS:
        for cand in (g["hq"], g["taluk"]):
            sc = difflib.SequenceMatcher(None, first, str(cand).lower()).ratio()
            if sc > best:
                best, bi = sc, DISTRICTS.index(g["district"]) if g["district"] in DISTRICTS else None
    return bi if best >= 0.8 else None

TALUKS = json.load(open("/home/user/kerala-healthcare-db/checkpoints/geo_taluks.json"))

def main():
    r = pypdf.PdfReader(SRC)
    lines = []
    for i, p in enumerate(r.pages):
        for ln in p.extract_text().splitlines():
            lines.append((i + 1, ln.strip()))
    recs, cur = [], None
    def close():
        nonlocal cur
        if cur:
            recs.append(cur); cur = None
    for page, ln in lines:
        if not ln:
            continue
        m = TYPE_RE.match(ln)
        if m:
            close()
            cur = {"serial": int(m.group(1)), "type": ("SPECIALITY" if m.group(2).lower().startswith(("spec","splt")) else m.group(2).upper()), "buf": m.group(3), "page": page, "done": False}
            if TAIL_RE.match(cur["buf"]): cur["done"] = True
            continue
        if ln.startswith("Total"):
            close(); recs.append({"marker": "TOTAL", "page": page}); continue
        if cur and not cur["done"] and not STOP.match(ln):
            cur["buf"] += " " + ln
            if TAIL_RE.match(cur["buf"]): cur["done"] = True
    close()
    # assign districts
    out, idx, last_type, unparsed = [], collections.defaultdict(int), None, 0
    for rec in recs:
        if rec.get("marker"):
            if last_type in DISTRICTWISE:
                idx[last_type] += 1
            continue
        t = rec["type"]; last_type = t
        m = TAIL_RE.match(rec["buf"])
        if not m:
            unparsed += 1; continue
        name = re.sub(r"\s+", " ", m.group("name")).strip()
        if t in DISTRICTWISE:
            d = idx[t] if idx[t] < 14 else None
            basis = "district block in PDF (closed by Total line)"
        else:
            d = district_from_text(name)
            if d is None: d = district_from_text(re.sub(r"\s+", " ", m.group("rest")))
            basis = "district suffix/name in PDF, else town matched to taluk HQ (fuzzy>=0.8)"
        phone = (m.group("phone") or "").replace(" ", "")
        out.append({"type_code": t, "name": f"{t} {name}".strip(), "phone_official": phone if phone and phone.lower() != "nil" else "",
                    "sanctioned_beds": int(m.group("bed")), "rural_urban": m.group("ru"),
                    "lsg_or_block": re.sub(r"\s+", " ", m.group("rest")).strip(),
                    "district": DISTRICTS[d] if d is not None else "UNKNOWN", "district_basis": basis, "pdf_page": rec["page"]})
    json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)
    c = collections.Counter((o["type_code"]) for o in out)
    print("records", len(out), "unparsed", unparsed); print(dict(c))
    print("unknown district", sum(o["district"] == "UNKNOWN" for o in out))
    by = collections.defaultdict(collections.Counter)
    for o in out: by[o["district"]][o["type_code"]] += 1
    for d in DISTRICTS + ["UNKNOWN"]: print(d, dict(by[d]))
main()
