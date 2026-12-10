"""
Run every query in sql/03_analysis.sql and print the results as tables.
Results are also saved as CSV in output/ (handy for Power BI or Excel).

Run:  python src/run_analysis.py
"""

import csv
import math
import re
import sqlite3
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "byggkonkurser.db"
ANALYSIS_FILE = PROJECT_DIR / "sql" / "03_analysis.sql"
OUTPUT_DIR = PROJECT_DIR / "output"


def split_queries(sql_text: str) -> list[tuple[str, str]]:
    """Split the file on '-- name:' lines -> [(name, sql), ...]"""
    parts = re.split(r"^-- name:\s*(.+)$", sql_text, flags=re.MULTILINE)
    # parts = [header, name1, sql1, name2, sql2, ...]
    return [(parts[i].strip(), parts[i + 1].strip()) for i in range(1, len(parts), 2)]


def print_table(columns: list[str], rows: list[tuple]) -> None:
    text_rows = [["" if v is None else str(v) for v in row] for row in rows]
    widths = [max(len(c), *(len(r[i]) for r in text_rows)) if text_rows else len(c)
              for i, c in enumerate(columns)]
    print("  " + " | ".join(c.ljust(w) for c, w in zip(columns, widths)))
    print("  " + "-+-".join("-" * w for w in widths))
    is_number = [all(isinstance(row[i], (int, float)) or row[i] is None for row in rows)
                 for i in range(len(columns))]
    for r in text_rows:
        print("  " + " | ".join(v.rjust(w) if num else v.ljust(w)
                                for v, w, num in zip(r, widths, is_number)))


def safe_filename(name: str) -> str:
    """'Q1 Construction bankruptcies per year, ...' -> 'q1_construction_bankruptcies_per_year'"""
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_").lower()[:50].rstrip("_")


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    # Older SQLite builds lack sqrt() - register it from Python just in case
    conn.create_function("sqrt", 1, lambda x: math.sqrt(x) if x is not None and x >= 0 else None)

    OUTPUT_DIR.mkdir(exist_ok=True)
    for name, sql in split_queries(ANALYSIS_FILE.read_text(encoding="utf-8")):
        cursor = conn.execute(sql)
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchall()

        print(f"\n=== {name} ===")
        print_table(columns, rows)

        out_path = OUTPUT_DIR / f"{safe_filename(name)}.csv"
        with out_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            writer.writerows(rows)

    conn.close()
    print(f"\nCSV results saved in {OUTPUT_DIR.relative_to(PROJECT_DIR)}/")


if __name__ == "__main__":
    main()
