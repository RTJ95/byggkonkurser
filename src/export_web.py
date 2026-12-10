"""
Export the database to docs/data.js for the web dashboard (docs/index.html).

The file defines window.BK_DATA. Loading it with a <script> tag (instead of
fetch) means the dashboard also works when index.html is opened straight
from disk, not only on GitHub Pages.

Run:  python src/export_web.py
"""

import json
import math
import sqlite3
from datetime import date
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "byggkonkurser.db"
OUT_PATH = PROJECT_DIR / "docs" / "data.js"

SIZE_GROUPS = {
    "00": "Inga anställda",
    "01": "1–4 anställda", "02-04": "1–4 anställda",
    "05-09": "5–19 anställda", "10-19": "5–19 anställda",
    "20-49": "20+ anställda", "50+": "20+ anställda",
}
SIZE_ORDER = ["Inga anställda", "1–4 anställda", "5–19 anställda", "20+ anställda"]


def rows(conn, sql, params=()):
    cur = conn.execute(sql, params)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def clean(v, digits=None):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return round(v, digits) if digits is not None else v


def main() -> None:
    conn = sqlite3.connect(DB_PATH)

    # ---- National monthly series --------------------------------------
    monthly = rows(conn, """
        SELECT month_date, bankruptcies, bankruptcies_all, avg_policy_rate,
               cost_index_yoy_pct, confidence_construction
        FROM vw_construction_monthly ORDER BY month_date""")
    months = [r["month_date"][:7] for r in monthly]
    month_index = {m: i for i, m in enumerate(months)}
    national = {
        "bk": [r["bankruptcies"] for r in monthly],
        "all": [r["bankruptcies_all"] for r in monthly],
        "rate": [clean(r["avg_policy_rate"], 2) for r in monthly],
        "costYoy": [clean(r["cost_index_yoy_pct"], 1) for r in monthly],
        "conf": [clean(r["confidence_construction"], 1) for r in monthly],
    }

    # ---- Counties and municipalities ------------------------------------
    counties = rows(conn, """
        SELECT region_code AS code, region_name AS name
        FROM dim_region WHERE region_level = 'county' ORDER BY region_code""")
    for c in counties:
        c["short"] = c["name"].replace(" län", "").removesuffix("s") if c["name"].endswith("s län") else c["name"].replace(" län", "")

    county_monthly = {c["code"]: [0] * len(months) for c in counties}
    for r in rows(conn, """
            SELECT r.county_code, substr(f.month_date, 1, 7) AS month, SUM(f.bankruptcies) AS n
            FROM fact_bankruptcies_construction_detail AS f
            JOIN dim_region AS r ON r.region_code = f.region_code
            GROUP BY 1, 2"""):
        if r["month"] in month_index:
            county_monthly[r["county_code"]][month_index[r["month"]]] = r["n"]

    # ---- Housing starts per quarter (Sweden + counties) -----------------
    housing = rows(conn, """
        SELECT h.quarter_date, h.region_code, SUM(h.housing_starts) AS starts
        FROM fact_housing_starts_quarterly AS h
        JOIN dim_region AS r ON r.region_code = h.region_code
        WHERE r.region_level IN ('country', 'county')
        GROUP BY 1, 2 ORDER BY 1""")
    quarters = sorted({r["quarter_date"] for r in housing})
    q_index = {q: i for i, q in enumerate(quarters)}
    housing_by_region = {code: [None] * len(quarters) for code in ["00"] + [c["code"] for c in counties]}
    for r in housing:
        housing_by_region[r["region_code"]][q_index[r["quarter_date"]]] = r["starts"]
    quarter_labels = [f"{q[:4]} K{(int(q[5:7]) - 1) // 3 + 1}" for q in quarters]

    # ---- Municipalities: last 12 months vs the 12 before -----------------
    last_month = rows(conn, "SELECT MAX(month_date) AS m FROM fact_bankruptcies_construction_detail")[0]["m"]
    last_quarter = quarters[-1]
    municipalities = rows(conn, """
        WITH b AS (
            SELECT region_code,
                   SUM(CASE WHEN month_date > date(:last, '-12 months') THEN bankruptcies ELSE 0 END) AS last12,
                   SUM(CASE WHEN month_date <= date(:last, '-12 months')
                             AND month_date > date(:last, '-24 months') THEN bankruptcies ELSE 0 END) AS prev12
            FROM fact_bankruptcies_construction_detail
            GROUP BY region_code
        ),
        h AS (
            SELECT region_code, SUM(housing_starts) AS housing12
            FROM fact_housing_starts_quarterly
            WHERE quarter_date > date(:lastq, '-12 months')
            GROUP BY region_code
        )
        SELECT r.region_code AS code, r.region_name AS name, r.county_code AS county,
               COALESCE(b.last12, 0) AS last12, COALESCE(b.prev12, 0) AS prev12,
               h.housing12
        FROM dim_region AS r
        LEFT JOIN b ON b.region_code = r.region_code
        LEFT JOIN h ON h.region_code = r.region_code
        WHERE r.region_level = 'municipality'
        ORDER BY last12 DESC, name""", {"last": last_month, "lastq": last_quarter})

    # ---- Size group and legal form per year and county -------------------
    detail = rows(conn, """
        SELECT CAST(substr(f.month_date, 1, 4) AS INTEGER) AS year, r.county_code AS county,
               f.size_class_code AS size, f.legal_form_code AS legal, SUM(f.bankruptcies) AS n
        FROM fact_bankruptcies_construction_detail AS f
        JOIN dim_region AS r ON r.region_code = f.region_code
        GROUP BY 1, 2, 3, 4""")
    years = sorted({r["year"] for r in detail})
    y_index = {y: i for i, y in enumerate(years)}
    scopes = ["00"] + [c["code"] for c in counties]
    size_yearly = {s: {g: [0] * len(years) for g in SIZE_ORDER} for s in scopes}
    ab_yearly = {s: {"ab": [0] * len(years), "total": [0] * len(years)} for s in scopes}
    for r in detail:
        i, g = y_index[r["year"]], SIZE_GROUPS[r["size"]]
        for s in ("00", r["county"]):
            size_yearly[s][g][i] += r["n"]
            ab_yearly[s]["total"][i] += r["n"]
            if r["legal"] == "a":
                ab_yearly[s]["ab"][i] += r["n"]

    # ---- Analysis results -------------------------------------------------
    lead_lag = [
        {"lag": r["lag_months"], "rate": r["corr_policy_rate_change"],
         "housing": r["corr_housing_starts_change"], "conf": r["corr_confidence"]}
        for r in rows(conn, """
            WITH quarterly AS (
                SELECT quarter_date, rolling_4q_bankruptcies, rolling_4q_housing_starts,
                       avg_policy_rate, confidence_construction
                FROM vw_construction_quarterly
            ),
            changes AS (
                SELECT quarter_date,
                       100.0 * (rolling_4q_bankruptcies * 1.0 / LAG(rolling_4q_bankruptcies, 4) OVER (ORDER BY quarter_date) - 1) AS y,
                       100.0 * (rolling_4q_housing_starts * 1.0 / LAG(rolling_4q_housing_starts, 4) OVER (ORDER BY quarter_date) - 1) AS x_housing,
                       avg_policy_rate - LAG(avg_policy_rate, 4) OVER (ORDER BY quarter_date) AS x_rate,
                       confidence_construction AS x_conf
                FROM quarterly
            ),
            lags (lag_quarters) AS (VALUES (0), (2), (4), (6), (8)),
            pairs AS (
                SELECT l.lag_quarters, c.y, e.x_housing, e.x_rate, e.x_conf
                FROM lags AS l
                JOIN changes AS c
                JOIN changes AS e ON e.quarter_date = date(c.quarter_date, '-' || (3 * l.lag_quarters) || ' months')
                WHERE c.y IS NOT NULL AND e.x_housing IS NOT NULL AND e.x_rate IS NOT NULL AND e.x_conf IS NOT NULL
            )
            SELECT lag_quarters * 3 AS lag_months,
                   ROUND((AVG(x_rate * y) - AVG(x_rate) * AVG(y)) / (sqrt(AVG(x_rate * x_rate) - AVG(x_rate) * AVG(x_rate)) * sqrt(AVG(y * y) - AVG(y) * AVG(y))), 2) AS corr_policy_rate_change,
                   ROUND((AVG(x_housing * y) - AVG(x_housing) * AVG(y)) / (sqrt(AVG(x_housing * x_housing) - AVG(x_housing) * AVG(x_housing)) * sqrt(AVG(y * y) - AVG(y) * AVG(y))), 2) AS corr_housing_starts_change,
                   ROUND((AVG(x_conf * y) - AVG(x_conf) * AVG(y)) / (sqrt(AVG(x_conf * x_conf) - AVG(x_conf) * AVG(x_conf)) * sqrt(AVG(y * y) - AVG(y) * AVG(y))), 2) AS corr_confidence
            FROM pairs GROUP BY lag_quarters ORDER BY lag_quarters""")
    ]

    county_crisis = rows(conn, """
        SELECT region_code AS code,
               ROUND(AVG(CASE WHEN year BETWEEN 2019 AND 2021 THEN bankruptcies END), 1) AS before,
               ROUND(AVG(CASE WHEN year BETWEEN 2023 AND 2025 THEN bankruptcies END), 1) AS crisis
        FROM vw_bankruptcies_region_yearly
        WHERE region_level = 'county'
        GROUP BY region_code""")

    data = {
        "meta": {"lastMonth": last_month[:7], "lastQuarter": quarter_labels[-1],
                 "generated": date.today().isoformat()},
        "months": months,
        "national": national,
        "counties": counties,
        "countyMonthly": county_monthly,
        "quarters": quarter_labels,
        "housing": housing_by_region,
        "municipalities": municipalities,
        "years": years,
        "sizeGroups": SIZE_ORDER,
        "sizeYearly": size_yearly,
        "abYearly": ab_yearly,
        "leadLag": lead_lag,
        "countyCrisis": county_crisis,
    }
    conn.close()

    OUT_PATH.parent.mkdir(exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    OUT_PATH.write_text(f"window.BK_DATA = {payload};\n", encoding="utf-8")
    print(f"Wrote {OUT_PATH.relative_to(PROJECT_DIR)} ({len(payload) / 1024:.0f} KB), data t.o.m. {data['meta']['lastMonth']}")


if __name__ == "__main__":
    main()
