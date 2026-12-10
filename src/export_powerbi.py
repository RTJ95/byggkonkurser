"""
Export the database as a star schema of CSV files for Power BI.

Output: powerbi/data/*.csv  (import these in Power BI Desktop)

Run:  python src/export_powerbi.py
"""

import csv
import math
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from run_analysis import split_queries

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "byggkonkurser.db"
ANALYSIS_FILE = PROJECT_DIR / "sql" / "03_analysis.sql"
OUT_DIR = PROJECT_DIR / "powerbi" / "data"

MONTH_NAMES_SV = ["jan", "feb", "mar", "apr", "maj", "jun",
                  "jul", "aug", "sep", "okt", "nov", "dec"]

# Table name in Power BI  ->  SQL that produces it
TABLES = {
    "dim_region": """
        SELECT
            r.region_code,
            r.region_name,
            r.region_level,
            r.county_code,
            c.region_name AS county_name
        FROM dim_region AS r
        LEFT JOIN dim_region AS c ON c.region_code = r.county_code
        WHERE r.region_level = 'municipality'
        ORDER BY r.region_code
    """,
    "dim_legal_form": """
        SELECT legal_form_code, legal_form_name
        FROM dim_legal_form
        ORDER BY legal_form_code
    """,
    "dim_size_class": """
        SELECT
            size_class_code,
            size_class_name,
            sort_order,
            CASE
                WHEN size_class_code = '00'                 THEN 'Inga anställda'
                WHEN size_class_code IN ('01', '02-04')     THEN '1-4 anställda'
                WHEN size_class_code IN ('05-09', '10-19')  THEN '5-19 anställda'
                ELSE                                             '20+ anställda'
            END AS size_group,
            CASE
                WHEN size_class_code = '00'                 THEN 1
                WHEN size_class_code IN ('01', '02-04')     THEN 2
                WHEN size_class_code IN ('05-09', '10-19')  THEN 3
                ELSE                                             4
            END AS size_group_sort
        FROM dim_size_class
        ORDER BY sort_order
    """,
    "dim_house_type": """
        SELECT house_type_code, house_type_name
        FROM dim_house_type
        ORDER BY house_type_code
    """,
    # Main fact table: construction bankruptcies per month and municipality
    "fact_bankruptcies": """
        SELECT month_date, region_code, legal_form_code, size_class_code, bankruptcies
        FROM fact_bankruptcies_construction_detail
        ORDER BY month_date, region_code
    """,
    # Housing starts on municipality level only - they add up to county and Sweden
    # through dim_region, so nothing is counted twice.
    "fact_housing_starts": """
        SELECT h.quarter_date, h.region_code, h.house_type_code,
               h.housing_starts, h.housing_completions
        FROM fact_housing_starts_quarterly AS h
        JOIN dim_region AS r ON r.region_code = h.region_code
        WHERE r.region_level = 'municipality'
        ORDER BY h.quarter_date, h.region_code
    """,
    # National monthly series (all drivers side by side)
    "fact_construction_monthly": """
        SELECT
            month_date,
            bankruptcies          AS bankruptcies_construction,
            affected_employees,
            bankruptcies_all,
            rolling_12m_bankruptcies,
            rolling_12m_bankruptcies_all_industries,
            avg_policy_rate,
            end_policy_rate,
            cost_index_total,
            cost_index_yoy_pct,
            confidence_construction
        FROM (
            SELECT v.*,
                   CASE WHEN COUNT(*) OVER w = 12
                        THEN SUM(bankruptcies_all) OVER w END AS rolling_12m_bankruptcies_all_industries
            FROM vw_construction_monthly AS v
            WINDOW w AS (ORDER BY month_date ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)
        )
        ORDER BY month_date
    """,
    # National quarterly series incl. housing starts
    "fact_construction_quarterly": """
        SELECT quarter_date, quarter_label, months_in_data, bankruptcies,
               rolling_4q_bankruptcies, housing_starts, rolling_4q_housing_starts,
               avg_policy_rate, cost_index_yoy_pct, confidence_construction
        FROM vw_construction_quarterly
        ORDER BY quarter_date
    """,
}

# Analysis results from 03_analysis.sql that get their own table in Power BI
ANALYSIS_TABLES = {
    "Q7": "analysis_lead_lag",
    "Q8": "analysis_counties",
}


EXCEL_PATH = PROJECT_DIR / "powerbi" / "byggkonkurser_powerbi.xlsx"

# Every table is collected here and also written to one Excel file,
# so all tables can be imported in Power BI in a single step.
_excel_sheets: dict[str, tuple[list[str], list]] = {}


def write_csv(name: str, columns: list[str], rows: list) -> None:
    path = OUT_DIR / f"{name}.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)
    _excel_sheets[name] = (columns, rows)
    print(f"  {name:<32} {len(rows):>7} rows")


def write_excel() -> None:
    """One sheet per table. Dates become real Excel dates and codes stay text,
    so Power BI gets the right data types without any manual fixes."""
    from openpyxl import Workbook

    from openpyxl.cell import WriteOnlyCell

    workbook = Workbook(write_only=True)
    for name, (columns, rows) in _excel_sheets.items():
        sheet = workbook.create_sheet(title=name[:31])
        sheet.append(columns)
        date_columns = {i for i, c in enumerate(columns) if c == "date" or c.endswith("_date")}
        for row in rows:
            out = []
            for i, value in enumerate(row):
                if i in date_columns and value:
                    # Date-only format, so Power BI reads the column as Date (not Date/Time)
                    cell = WriteOnlyCell(sheet, value=date.fromisoformat(value))
                    cell.number_format = "yyyy-mm-dd"
                    out.append(cell)
                else:
                    out.append(value)
            sheet.append(out)
    workbook.save(EXCEL_PATH)
    print(f"Excel file for Power BI: {EXCEL_PATH.relative_to(PROJECT_DIR)}")


def build_dim_date(first: date, last: date) -> tuple[list[str], list[tuple]]:
    """One row per day - Power BI needs a full calendar to mark it as a date table."""
    columns = ["date", "year", "quarter", "year_quarter", "month_number",
               "month_name", "year_month", "year_month_sort"]
    rows = []
    day = first
    while day <= last:
        q = (day.month - 1) // 3 + 1
        rows.append((
            day.isoformat(),
            day.year,
            f"Q{q}",
            f"{day.year} Q{q}",
            day.month,
            MONTH_NAMES_SV[day.month - 1],
            f"{day.year}-{day.month:02d}",
            day.year * 100 + day.month,
        ))
        day += timedelta(days=1)
    return columns, rows


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.create_function("sqrt", 1, lambda x: math.sqrt(x) if x is not None and x >= 0 else None)

    print(f"Exporting to {OUT_DIR.relative_to(PROJECT_DIR)}/ ...")

    # Calendar from the first to the last year in the data
    first_year, last_year = conn.execute(
        """SELECT MIN(substr(d, 1, 4)), MAX(substr(d, 1, 4)) FROM (
               SELECT month_date   AS d FROM fact_bankruptcies_construction_detail
               UNION ALL
               SELECT quarter_date AS d FROM fact_housing_starts_quarterly
           )"""
    ).fetchone()
    columns, rows = build_dim_date(date(int(first_year), 1, 1), date(int(last_year), 12, 31))
    write_csv("dim_date", columns, rows)

    for name, sql in TABLES.items():
        cursor = conn.execute(sql)
        write_csv(name, [d[0] for d in cursor.description], cursor.fetchall())

    queries = dict((name.split(" ", 1)[0], sql)
                   for name, sql in split_queries(ANALYSIS_FILE.read_text(encoding="utf-8")))
    for query_id, table_name in ANALYSIS_TABLES.items():
        cursor = conn.execute(queries[query_id])
        write_csv(table_name, [d[0] for d in cursor.description], cursor.fetchall())

    conn.close()
    write_excel()
    print("Done. Open Power BI Desktop and follow powerbi/GUIDE.md")


if __name__ == "__main__":
    main()
