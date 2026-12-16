-- Kerala Healthcare & Ayurveda Market Intelligence Database: relational schema (SQLite dialect, portable to Postgres).
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS SOURCE_REGISTRY (
  source_id TEXT PRIMARY KEY, url TEXT, source_type TEXT, description TEXT,
  collection_date TEXT, verification_date TEXT, reliability TEXT, access_status TEXT, notes TEXT);

CREATE TABLE IF NOT EXISTS GEOGRAPHICAL_MASTER (
  geo_id TEXT PRIMARY KEY, level TEXT, district TEXT, taluk TEXT, hq TEXT, municipality TEXT, panchayath TEXT,
  village TEXT, pin_code TEXT, latitude REAL, longitude REAL, aliases TEXT, villages_count TEXT, rto_code TEXT,
  source_id TEXT REFERENCES SOURCE_REGISTRY(source_id));

CREATE TABLE IF NOT EXISTS ESTABLISHMENTS_RAW (      -- every unique discovered listing before table routing
  record_id TEXT PRIMARY KEY, name TEXT, google_category TEXT, google_categories TEXT, entity_type TEXT,
  medical_system TEXT, district TEXT, taluk_nearest TEXT, pin_code TEXT, address TEXT, latitude REAL, longitude REAL,
  phone TEXT, email TEXT, website TEXT, google_maps_url TEXT, place_id TEXT, operating_status TEXT,
  review_count INTEGER, review_rating REAL, social_links TEXT, search_terms TEXT, source_id TEXT REFERENCES SOURCE_REGISTRY(source_id),
  collected_date TEXT, confidence TEXT, verification_status TEXT, possible_duplicate_of TEXT, classification_basis TEXT);

CREATE TABLE IF NOT EXISTS DOCTORS (
  doctor_id TEXT PRIMARY KEY, full_name TEXT, registration_number TEXT, registration_authority TEXT,
  registration_status TEXT, qualification TEXT, specialisation TEXT, college TEXT, passing_year TEXT,
  district TEXT, town TEXT, locality TEXT, current_institution TEXT, clinic_name TEXT, hospital_affiliation TEXT,
  pharmacy_affiliation TEXT, professional_phone TEXT, professional_email TEXT, website TEXT, google_maps_url TEXT,
  public_profile TEXT, practice_classification TEXT, practice_status_confidence TEXT, medical_system TEXT,
  source_url TEXT, source_id TEXT REFERENCES SOURCE_REGISTRY(source_id), verification_date TEXT, confidence TEXT);

CREATE TABLE IF NOT EXISTS CLINICS_AND_HOSPITALS (
  establishment_id TEXT PRIMARY KEY, name TEXT, establishment_type TEXT, medical_system TEXT, pure_or_integrated TEXT,
  ownership_type TEXT, proprietor TEXT, chief_physician TEXT, associated_doctors TEXT, doctor_count TEXT,
  services TEXT, specialities TEXT, inpatient TEXT, outpatient TEXT, panchakarma TEXT, pharmacy_onsite TEXT,
  manufacturing_affiliation TEXT, beds TEXT, address TEXT, district TEXT, taluk_nearest TEXT, municipality_or_panchayath TEXT,
  pin_code TEXT, latitude REAL, longitude REAL, phone TEXT, email TEXT, website TEXT, google_maps_url TEXT,
  social_links TEXT, operating_status TEXT, source_url TEXT, source_id TEXT REFERENCES SOURCE_REGISTRY(source_id),
  confidence TEXT, verification_status TEXT, verification_date TEXT);

CREATE TABLE IF NOT EXISTS PHARMACIES (
  pharmacy_id TEXT PRIMARY KEY, business_name TEXT, trade_name TEXT, legal_entity TEXT, proprietor TEXT,
  pharmacist_in_charge TEXT, drug_licence_number TEXT, licence_category TEXT, pharmacy_classification TEXT,
  pharmacy_type TEXT, sells_ayurveda TEXT, sells_modern_medicine TEXT, sells_both TEXT, brands_stocked TEXT,
  buys_direct_from_manufacturer TEXT, buys_via_distributor TEXT, address TEXT, district TEXT, taluk_nearest TEXT,
  town TEXT, pin_code TEXT, latitude REAL, longitude REAL, phone TEXT, email TEXT, website TEXT, google_maps_url TEXT,
  operating_status TEXT, source_url TEXT, source_id TEXT REFERENCES SOURCE_REGISTRY(source_id),
  confidence TEXT, verification_status TEXT, verification_date TEXT);

CREATE TABLE IF NOT EXISTS DISTRIBUTORS (
  distributor_id TEXT PRIMARY KEY, distributor_name TEXT, legal_name TEXT, proprietor TEXT, distribution_category TEXT,
  brands TEXT, products TEXT, districts_covered TEXT, taluks_covered TEXT, towns_covered TEXT, warehouse_address TEXT,
  office_address TEXT, district TEXT, pin_code TEXT, latitude REAL, longitude REAL, phone TEXT, email TEXT, website TEXT,
  gstin TEXT, gstin_format_valid TEXT, drug_wholesale_licence TEXT, ayurveda_only_or_multi TEXT, distributes_allopathic TEXT,
  supplies_pharmacies TEXT, supplies_hospitals TEXT, supplies_clinics TEXT, supplies_institutions TEXT,
  google_maps_url TEXT, operating_status TEXT, source_url TEXT, source_id TEXT REFERENCES SOURCE_REGISTRY(source_id),
  confidence TEXT, verification_status TEXT, verification_date TEXT);

CREATE TABLE IF NOT EXISTS MEDICINE_MANUFACTURERS (
  manufacturer_id TEXT PRIMARY KEY, company_name TEXT, manufacturing_location TEXT, district TEXT, licences TEXT,
  brands TEXT, product_categories TEXT, medical_system TEXT, phone TEXT, email TEXT, website TEXT, google_maps_url TEXT,
  source_url TEXT, source_id TEXT REFERENCES SOURCE_REGISTRY(source_id), confidence TEXT, verification_status TEXT);

CREATE TABLE IF NOT EXISTS OTHER_MEDICAL_PROFESSIONALS (
  professional_id TEXT PRIMARY KEY, name TEXT, medical_system TEXT, qualification TEXT, registration_number TEXT,
  registration_authority TEXT, practice_details TEXT, district TEXT, address TEXT, phone TEXT, google_maps_url TEXT,
  source_url TEXT, source_id TEXT REFERENCES SOURCE_REGISTRY(source_id), confidence TEXT);

CREATE TABLE IF NOT EXISTS DISTRIBUTION_NETWORK (
  link_id TEXT PRIMARY KEY, manufacturer_id TEXT REFERENCES MEDICINE_MANUFACTURERS(manufacturer_id),
  distributor_id TEXT REFERENCES DISTRIBUTORS(distributor_id), sub_distributor_id TEXT REFERENCES DISTRIBUTORS(distributor_id),
  pharmacy_id TEXT REFERENCES PHARMACIES(pharmacy_id), establishment_id TEXT REFERENCES CLINICS_AND_HOSPITALS(establishment_id),
  territory TEXT, verification_status TEXT, source_id TEXT REFERENCES SOURCE_REGISTRY(source_id), notes TEXT);

CREATE TABLE IF NOT EXISTS DOCTOR_ESTABLISHMENT_RELATIONSHIP (
  relationship_id TEXT PRIMARY KEY, doctor_id TEXT REFERENCES DOCTORS(doctor_id),
  establishment_id TEXT REFERENCES CLINICS_AND_HOSPITALS(establishment_id), relationship_type TEXT,
  source_id TEXT REFERENCES SOURCE_REGISTRY(source_id), relationship_date TEXT, confidence TEXT);

CREATE TABLE IF NOT EXISTS SEARCH_LOG (
  log_id INTEGER PRIMARY KEY AUTOINCREMENT, district TEXT, locality TEXT, search_term TEXT, source TEXT,
  date_searched TEXT, results_discovered INTEGER, records_added INTEGER, records_requiring_verification INTEGER, coverage_gaps TEXT);
