"""Pull OSM health facilities per Kerala district via Overpass; one JSON per district (checkpointed)."""
import json, os, sys, time, urllib.request, urllib.parse
P = "/home/user/kerala-healthcare-db"
D = ["Thiruvananthapuram","Kollam","Pathanamthitta","Alappuzha","Kottayam","Idukki","Ernakulam",
     "Thrissur","Palakkad","Malappuram","Kozhikode","Wayanad","Kannur","Kasaragod"]
Q = """[out:json][timeout:120];
area["ISO3166-2"="IN-KL"]->.k;
area["boundary"="administrative"]["admin_level"="5"]["name"~"^{d}"](area.k)->.a;
(nwr(area.a)["amenity"~"^(pharmacy|clinic|hospital|doctors|dentist)$"];
 nwr(area.a)["healthcare"];
 nwr(area.a)["shop"~"^(chemist|herbalist|medical_supply)$"];);
out center tags;"""
os.makedirs(f"{P}/raw/osm", exist_ok=True)
for i, d in enumerate(D, 1):
    out = f"{P}/raw/osm/d{i:02d}_{d.lower()}.json"
    if os.path.exists(out): print(d, "cached"); continue
    for attempt in range(4):
        try:
            req = urllib.request.Request("https://overpass-api.de/api/interpreter",
                  data=urllib.parse.urlencode({"data": Q.replace("{d}", d)}).encode(),
                  headers={"User-Agent": "kerala-healthcare-research/0.1"})
            data = json.load(urllib.request.urlopen(req, timeout=180))
            json.dump(data, open(out, "w")); print(d, len(data["elements"])); break
        except Exception as e:
            print(d, "retry", attempt, type(e).__name__, str(e)[:80]); time.sleep(15 * (attempt + 1))
    time.sleep(5)
