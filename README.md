# Kerala Healthcare & Ayurveda Market Intelligence Database

Pipeline that collects, classifies and organises publicly listed healthcare businesses and
professionals in Kerala: Ayurveda doctors, clinics, hospitals, pharmacies, distributors and
manufacturers across all 14 districts. Every record keeps a source and a confidence level.

**This repository holds code and documentation only.** Scraped records, the database and the
generated workbooks contain business and professional contact details and are kept out of git
(see `.gitignore`).

## What is here

| Path | Purpose |
|---|---|
| `scripts/schema.sql` | Relational schema: 10 tables (doctors, clinics/hospitals, pharmacies, distributors, manufacturers, other professionals, distribution network, doctor–establishment links, source registry, geography) plus a search log |
| `scripts/geo_master.py` | Builds the geographic master: 14 districts / 78 taluks (Wikipedia list) with HQ coordinates (Nominatim) |
| `scripts/run_maps_districts.sh` | Checkpointed Google Maps collection: one run per district, searching from every taluk HQ with `scripts/keywords_core.txt` (English + Malayalam) |
| `scripts/build.py` | Loads raw data, dedupes, assigns districts by official boundary polygons, classifies conservatively, cross-references official lists, writes SQLite + CSVs |
| `scripts/export_excel.py` | Master Excel workbook: dashboard, per-category sheets, district/taluk summaries, source registry, verification, coverage gaps |
| `scripts/report.py` | Market intelligence report and research audit (Markdown) |
| `scripts/rebuild_all.sh` | Rebuilds every output from whatever raw data exists |
| `scripts/osm_pull.py` | OpenStreetMap (Overpass) pull per district; connections were reset from the collection environment, so not yet used |
| `sources/source_inventory.json` | Official and secondary sources checked, with access status |
| `checkpoints/geo_taluks.json` | Taluk master with coordinates |
| `patches/scrape_py_proxy_dns.patch` | Change to the Google Maps Scraper Kit so website email/social lookups work behind a proxy where local DNS is unavailable |

## Classification rules (conservative by design)

- A label is set only when the listing's own name or category evidences it. Otherwise the field reads `UNVERIFIED`, `UNKNOWN` or `NOT PUBLICLY FOUND`.
- A pharmacy is `AYURVEDA + ALLOPATHY` only when both are evidenced. "Herbal" alone is never classed as Ayurveda.
- Registration numbers, drug licences and GSTINs are never inferred.
- Similar names are flagged as possible duplicates, never merged automatically.
- Confidence: **HIGH** = official list (e.g. a district DMO-ISM page); **MEDIUM** = listing corroborated by the business's own website; **LOW** = single listing.

## Requirements

Python 3.9+, `pandas`, `openpyxl`, `shapely`, and the Google Maps Scraper Kit (engine running locally),
with the patch in `patches/` applied when running behind a proxy. Paths in the scripts assume the project
lives at `/home/user/kerala-healthcare-db`; adjust `P` at the top of each script.

## Known limitations

- No public, searchable register of Kerala Ayurveda (ISM) practitioners was found, so doctor registration data is not yet collected.
- Searches are centred on taluk headquarters. Panchayath- and village-level searches are still to do.
- Missing online records are not evidence that a business does not exist.

## Data handling

Only publicly listed business and professional contact details are collected. Respect each source's
terms, robots.txt and rate limits. Do not commit scraped data to a public repository.
