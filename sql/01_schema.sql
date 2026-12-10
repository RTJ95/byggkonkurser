-- =====================================================================
-- Byggkonkurser - database schema (SQLite)
-- All names in English. Dates are stored as TEXT 'YYYY-MM-DD'
-- (monthly data uses the first day of the month, e.g. '2024-03-01';
--  quarterly data uses the first day of the quarter, e.g. '2024-07-01').
-- =====================================================================

DROP VIEW  IF EXISTS vw_construction_monthly;
DROP VIEW  IF EXISTS vw_cost_index_monthly;
DROP VIEW  IF EXISTS vw_policy_rate_monthly;

DROP TABLE IF EXISTS fact_bankruptcies_monthly;
DROP TABLE IF EXISTS fact_bankruptcies_yearly_sni;
DROP TABLE IF EXISTS fact_bankruptcies_construction_detail;
DROP TABLE IF EXISTS fact_construction_cost_index;
DROP TABLE IF EXISTS fact_housing_starts_quarterly;
DROP TABLE IF EXISTS fact_policy_rate_daily;
DROP TABLE IF EXISTS fact_business_confidence_monthly;
DROP TABLE IF EXISTS dim_industry;
DROP TABLE IF EXISTS dim_sni_division;
DROP TABLE IF EXISTS dim_cost_type;
DROP TABLE IF EXISTS dim_region;
DROP TABLE IF EXISTS dim_legal_form;
DROP TABLE IF EXISTS dim_size_class;
DROP TABLE IF EXISTS dim_house_type;
DROP TABLE IF EXISTS dim_confidence_indicator;

-- ---------------------------------------------------------------------
-- Dimensions
-- ---------------------------------------------------------------------

-- Industry groups used in Tillväxtanalys monthly table (e.g. '41-43')
CREATE TABLE dim_industry (
    industry_code    TEXT    PRIMARY KEY,
    industry_name    TEXT    NOT NULL,
    is_construction  INTEGER NOT NULL DEFAULT 0   -- 1 = SNI 41-43
);

-- SNI two-digit divisions used in the yearly table (e.g. '41', '42', '43')
CREATE TABLE dim_sni_division (
    sni_code         TEXT    PRIMARY KEY,
    sni_name         TEXT    NOT NULL,
    is_construction  INTEGER NOT NULL DEFAULT 0
);

-- Cost types in SCB's construction cost index (BKI)
CREATE TABLE dim_cost_type (
    cost_type_code   TEXT    PRIMARY KEY,
    cost_type_name   TEXT    NOT NULL
);

-- Sweden ('00'), counties ('01') and municipalities ('0182')
CREATE TABLE dim_region (
    region_code   TEXT PRIMARY KEY,
    region_name   TEXT NOT NULL,
    region_level  TEXT NOT NULL CHECK (region_level IN ('country', 'county', 'municipality')),
    county_code   TEXT            -- county the region belongs to (NULL for Sweden)
);

-- Legal form: a = aktiebolag, e = enskild näringsidkare, h = handels-/kommanditbolag
CREATE TABLE dim_legal_form (
    legal_form_code  TEXT PRIMARY KEY,
    legal_form_name  TEXT NOT NULL
);

-- Number of employees in the bankrupt firm
CREATE TABLE dim_size_class (
    size_class_code  TEXT    PRIMARY KEY,
    size_class_name  TEXT    NOT NULL,
    sort_order       INTEGER NOT NULL
);

CREATE TABLE dim_house_type (
    house_type_code  TEXT PRIMARY KEY,
    house_type_name  TEXT NOT NULL
);

CREATE TABLE dim_confidence_indicator (
    indicator_code  TEXT PRIMARY KEY,
    indicator_name  TEXT NOT NULL
);

-- ---------------------------------------------------------------------
-- Facts
-- ---------------------------------------------------------------------

-- Source: Tillväxtanalys, table 12_konkurser_manad_tot_bransch
CREATE TABLE fact_bankruptcies_monthly (
    month_date          TEXT    NOT NULL,
    industry_code       TEXT    NOT NULL REFERENCES dim_industry (industry_code),
    bankruptcies        INTEGER,          -- NULL = not published (confidentiality)
    affected_employees  INTEGER,
    PRIMARY KEY (month_date, industry_code)
);

-- Source: Tillväxtanalys, table 09_konkurser_ar_tot_sni2
CREATE TABLE fact_bankruptcies_yearly_sni (
    year                INTEGER NOT NULL,
    sni_code            TEXT    NOT NULL REFERENCES dim_sni_division (sni_code),
    bankruptcies        INTEGER,
    affected_employees  INTEGER,
    PRIMARY KEY (year, sni_code)
);

-- Source: Tillväxtanalys, table 14 (construction, SNI 41-43, only)
-- Only combinations with at least one bankruptcy are stored.
CREATE TABLE fact_bankruptcies_construction_detail (
    month_date       TEXT    NOT NULL,
    region_code      TEXT    NOT NULL REFERENCES dim_region (region_code),
    legal_form_code  TEXT    NOT NULL REFERENCES dim_legal_form (legal_form_code),
    size_class_code  TEXT    NOT NULL REFERENCES dim_size_class (size_class_code),
    bankruptcies     INTEGER NOT NULL,
    PRIMARY KEY (month_date, region_code, legal_form_code, size_class_code)
);

-- Source: SCB, table TAB1368 (multi-dwelling buildings, 1968 = 100)
CREATE TABLE fact_construction_cost_index (
    month_date      TEXT NOT NULL,
    cost_type_code  TEXT NOT NULL REFERENCES dim_cost_type (cost_type_code),
    index_value     REAL,
    PRIMARY KEY (month_date, cost_type_code)
);

-- Source: SCB, table TAB4572 (dwellings in newly built houses)
CREATE TABLE fact_housing_starts_quarterly (
    quarter_date         TEXT    NOT NULL,
    region_code          TEXT    NOT NULL REFERENCES dim_region (region_code),
    house_type_code      TEXT    NOT NULL REFERENCES dim_house_type (house_type_code),
    housing_starts       INTEGER,   -- påbörjade lägenheter
    housing_completions  INTEGER,   -- färdigställda lägenheter
    PRIMARY KEY (quarter_date, region_code, house_type_code)
);

-- Source: Riksbanken SWEA API, series SECBREPOEFF (policy rate, banking days)
CREATE TABLE fact_policy_rate_daily (
    rate_date    TEXT PRIMARY KEY,
    policy_rate  REAL NOT NULL
);

-- Source: Konjunkturinstitutet, Indikatorm (confidence indicator, mean = 100, seasonally adjusted)
CREATE TABLE fact_business_confidence_monthly (
    month_date        TEXT NOT NULL,
    indicator_code    TEXT NOT NULL REFERENCES dim_confidence_indicator (indicator_code),
    confidence_index  REAL,
    PRIMARY KEY (month_date, indicator_code)
);
