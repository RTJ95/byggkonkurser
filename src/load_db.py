"""
Build the SQLite database byggkonkurser.db from the CSV files in data/raw/.

Run:  python src/load_db.py
"""

import csv
import sqlite3
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
SQL_DIR = PROJECT_DIR / "sql"
DB_PATH = PROJECT_DIR / "byggkonkurser.db"

CONSTRUCTION_INDUSTRY = "41-43"
CONSTRUCTION_SNI = {"41", "42", "43"}

# Swedish counties (län) - used if a county is missing from SCB's region list
COUNTIES = {
    "01": "Stockholms län", "03": "Uppsala län", "04": "Södermanlands län",
    "05": "Östergötlands län", "06": "Jönköpings län", "07": "Kronobergs län",
    "08": "Kalmar län", "09": "Gotlands län", "10": "Blekinge län",
    "12": "Skåne län", "13": "Hallands län", "14": "Västra Götalands län",
    "17": "Värmlands län", "18": "Örebro län", "19": "Västmanlands län",
    "20": "Dalarnas län", "21": "Gävleborgs län", "22": "Västernorrlands län",
    "23": "Jämtlands län", "24": "Västerbottens län", "25": "Norrbottens län",
}


def read_csv(filename: str) -> list[dict]:
    with (RAW_DIR / filename).open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    # Empty strings in the CSV mean "no value" -> NULL in the database
    return [{k: (v if v != "" else None) for k, v in row.items()} for row in rows]


def run_sql_file(conn: sqlite3.Connection, filename: str) -> None:
    conn.executescript((SQL_DIR / filename).read_text(encoding="utf-8"))


def region_level(code: str) -> str:
    if code == "00":
        return "country"
    return "county" if len(code) == 2 else "municipality"


def build_regions(*sources: list[dict]) -> list[tuple]:
    """Collect every region code from the sources into one region dimension.

    SCB's names are used first (the housing data is passed first), then
    Tillväxtanalys' names, then the county list above as a fallback.
    """
    regions = {}
    for rows in sources:
        for r in rows:
            regions.setdefault(r["region_code"], r["region_name"])
    for code, name in COUNTIES.items():
        regions.setdefault(code, name)

    out = []
    for code, name in sorted(regions.items()):
        level = region_level(code)
        county = None if level == "country" else code[:2]
        out.append((code, name, level, county))
    return out


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")

    print(f"Creating schema in {DB_PATH.name} ...")
    run_sql_file(conn, "01_schema.sql")

    # --- Read all CSV files --------------------------------------------
    monthly = read_csv("bankruptcies_monthly.csv")
    yearly = read_csv("bankruptcies_yearly_sni.csv")
    detail = read_csv("bankruptcies_construction_detail.csv")
    cost = read_csv("construction_cost_index.csv")
    housing = read_csv("housing_starts_quarterly.csv")
    rates = read_csv("policy_rate_daily.csv")
    confidence = read_csv("business_confidence_monthly.csv")

    # --- Dimensions -----------------------------------------------------
    industries = {r["industry_code"]: r["industry_name"] for r in monthly}
    conn.executemany(
        "INSERT INTO dim_industry (industry_code, industry_name, is_construction) VALUES (?, ?, ?)",
        [(code, name, int(code == CONSTRUCTION_INDUSTRY)) for code, name in industries.items()],
    )

    divisions = {r["sni_code"]: r["sni_name"] for r in yearly}
    conn.executemany(
        "INSERT INTO dim_sni_division (sni_code, sni_name, is_construction) VALUES (?, ?, ?)",
        [(code, name, int(code in CONSTRUCTION_SNI)) for code, name in divisions.items()],
    )

    cost_types = {r["cost_type_code"]: r["cost_type_name"] for r in cost}
    conn.executemany(
        "INSERT INTO dim_cost_type (cost_type_code, cost_type_name) VALUES (?, ?)",
        list(cost_types.items()),
    )

    conn.executemany(
        "INSERT INTO dim_region (region_code, region_name, region_level, county_code) VALUES (?, ?, ?, ?)",
        build_regions(housing, detail),
    )

    legal_forms = {r["legal_form_code"]: r["legal_form_name"] for r in detail}
    conn.executemany(
        "INSERT INTO dim_legal_form (legal_form_code, legal_form_name) VALUES (?, ?)",
        sorted(legal_forms.items()),
    )

    size_classes = {r["size_class_code"]: r["size_class_name"] for r in detail}
    conn.executemany(
        "INSERT INTO dim_size_class (size_class_code, size_class_name, sort_order) VALUES (?, ?, ?)",
        [(code, size_classes[code], i) for i, code in enumerate(sorted(size_classes), start=1)],
    )

    house_types = {r["house_type_code"]: r["house_type_name"] for r in housing}
    conn.executemany(
        "INSERT INTO dim_house_type (house_type_code, house_type_name) VALUES (?, ?)",
        sorted(house_types.items()),
    )

    indicators = {r["indicator_code"]: r["indicator_name"] for r in confidence}
    conn.executemany(
        "INSERT INTO dim_confidence_indicator (indicator_code, indicator_name) VALUES (?, ?)",
        sorted(indicators.items()),
    )

    # --- Facts ----------------------------------------------------------
    conn.executemany(
        """INSERT INTO fact_bankruptcies_monthly
               (month_date, industry_code, bankruptcies, affected_employees)
           VALUES (:month_date, :industry_code, :bankruptcies, :affected_employees)""",
        monthly,
    )
    conn.executemany(
        """INSERT INTO fact_bankruptcies_yearly_sni
               (year, sni_code, bankruptcies, affected_employees)
           VALUES (:year, :sni_code, :bankruptcies, :affected_employees)""",
        yearly,
    )
    conn.executemany(
        """INSERT INTO fact_bankruptcies_construction_detail
               (month_date, region_code, legal_form_code, size_class_code, bankruptcies)
           VALUES (:month_date, :region_code, :legal_form_code, :size_class_code, :bankruptcies)""",
        detail,
    )
    conn.executemany(
        """INSERT INTO fact_construction_cost_index (month_date, cost_type_code, index_value)
           VALUES (:month_date, :cost_type_code, :index_value)""",
        cost,
    )
    conn.executemany(
        """INSERT INTO fact_housing_starts_quarterly
               (quarter_date, region_code, house_type_code, housing_starts, housing_completions)
           VALUES (:quarter_date, :region_code, :house_type_code, :housing_starts, :housing_completions)""",
        housing,
    )
    conn.executemany(
        "INSERT INTO fact_policy_rate_daily (rate_date, policy_rate) VALUES (:rate_date, :policy_rate)",
        rates,
    )
    conn.executemany(
        """INSERT INTO fact_business_confidence_monthly (month_date, indicator_code, confidence_index)
           VALUES (:month_date, :indicator_code, :confidence_index)""",
        confidence,
    )

    conn.commit()
    run_sql_file(conn, "02_views.sql")

    # --- Quick checks ---------------------------------------------------
    print("Row counts:")
    for table in [
        "dim_industry", "dim_sni_division", "dim_cost_type", "dim_region",
        "dim_legal_form", "dim_size_class", "dim_house_type", "dim_confidence_indicator",
        "fact_bankruptcies_monthly", "fact_bankruptcies_yearly_sni",
        "fact_bankruptcies_construction_detail", "fact_construction_cost_index",
        "fact_housing_starts_quarterly", "fact_policy_rate_daily",
        "fact_business_confidence_monthly", "vw_construction_monthly",
    ]:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table:<40} {count:>8}")

    # Reconciliation: the detailed table (municipality level) should add up
    # to the same monthly totals as the industry table.
    check = conn.execute(
        """
        WITH detail AS (
            SELECT month_date, SUM(bankruptcies) AS detail_total
            FROM fact_bankruptcies_construction_detail
            GROUP BY month_date
        )
        SELECT
            COUNT(*)                                                    AS months_compared,
            SUM(CASE WHEN m.bankruptcies = COALESCE(d.detail_total, 0)
                     THEN 1 ELSE 0 END)                                 AS months_matching,
            MAX(ABS(m.bankruptcies - COALESCE(d.detail_total, 0)))      AS max_difference
        FROM fact_bankruptcies_monthly AS m
        LEFT JOIN detail AS d ON d.month_date = m.month_date
        WHERE m.industry_code = ?
        """,
        (CONSTRUCTION_INDUSTRY,),
    ).fetchone()
    print(f"Reconciliation (municipality detail vs industry total): "
          f"{check[1]} of {check[0]} months match exactly, max difference {check[2]}")

    latest = conn.execute(
        """SELECT month_date, bankruptcies, rolling_12m_bankruptcies, avg_policy_rate
           FROM vw_construction_monthly ORDER BY month_date DESC LIMIT 1"""
    ).fetchone()
    print(f"Latest month: {latest[0]} | construction bankruptcies: {latest[1]} "
          f"| rolling 12m: {latest[2]} | policy rate: {latest[3]}")

    conn.close()
    print("Done. Next step: python src/run_analysis.py")


if __name__ == "__main__":
    main()
