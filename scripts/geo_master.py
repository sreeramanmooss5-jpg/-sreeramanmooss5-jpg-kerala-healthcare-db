"""GEOGRAPHICAL_MASTER: 14 districts / 78 taluks from Wikipedia's rendered table; HQs geocoded via Nominatim (cached)."""
import pandas as pd, io, re, json, time, os, urllib.request, urllib.parse
P = "/home/user/kerala-healthcare-db"
t = [x for x in pd.read_html(io.StringIO(open(f"{P}/sources/wiki_taluks.html", encoding="utf-8").read()))
     if any('Taluk' in str(c) for c in x.columns)][0]
rows = []
for _, x in t.iterrows():
    raw = str(x["Name of the Taluk"]); m = re.search(r"\(HO:\s*([^)]+)\)", raw)
    name = re.sub(r"\s*\(HO:.*", "", raw).strip()
    rows.append({"district": str(x["Name of the District"]).strip(), "taluk": name, "hq": (m.group(1).strip() if m else name),
                 "villages": str(x["No. of villages"]), "rto": str(x["RTO Code"]),
                 "source": "https://en.wikipedia.org/wiki/List_of_taluks_of_Kerala"})
cf = f"{P}/sources/geocode_cache.json"; cache = json.load(open(cf)) if os.path.exists(cf) else {}
for r in rows:
    q = f"{r['hq']}, {r['district']} district, Kerala, India"
    if q not in cache:
        u = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "json", "limit": 1})
        try: res = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "kerala-healthcare-research/0.1"}), timeout=30))
        except Exception as e: res = []; print("fail", q, e)
        cache[q] = res[0] if res else None; time.sleep(1.1); json.dump(cache, open(cf, "w"))
    g = cache[q]; r["lat"], r["lon"] = (float(g["lat"]), float(g["lon"])) if g else (None, None)
json.dump(rows, open(f"{P}/checkpoints/geo_taluks.json", "w"), indent=1, ensure_ascii=False)
from collections import Counter
print(len(rows), "taluks in", len(set(r["district"] for r in rows)), "districts"); print(Counter(r["district"] for r in rows))
print("missing coords:", [r["hq"] for r in rows if r["lat"] is None])
