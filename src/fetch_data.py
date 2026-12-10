"""
Fetch raw data for the Byggkonkurser project and save it as CSV in data/raw/.

Sources (all open data, no API key needed):
  1. Tillväxtanalys    - bankruptcies per month and industry (PxWeb API v1)
  2. Tillväxtanalys    - bankruptcies per year and SNI division (PxWeb API v1)
  3. Tillväxtanalys    - construction bankruptcies per month, municipality,
                         legal form and size class (PxWeb API v1)
  4. SCB               - construction cost index, BKI (PxWebApi v2)
  5. SCB               - housing starts and completions per quarter and region (PxWebApi v2)
  6. Riksbanken        - policy rate per banking day (SWEA API)
  7. Konjunkturinstitutet - business confidence for construction (PxWeb API v1)

Run:  python src/fetch_data.py
"""

import csv
import itertools
import re
import time
from datetime import date
from pathlib import Path

import requests

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"

START_YEAR = 2008  # one year before the bankruptcy series, so YoY works from 2009

TVA_BASE = (
    "https://statistik.tillvaxtanalys.se/PxWeb/api/v1/sv/"
    "Tillväxtanalys statistikdatabas/Konkurser och offentliga ackord/"
)
SCB_V2_BASE = "https://statistikdatabasen.scb.se/api/v2/tables/{table}/data"
RIKSBANK_URL = "https://api.riksbank.se/swea/v1/Observations/SECBREPOEFF/{start}/{end}"
KI_CONFIDENCE_URL = "https://statistik.konj.se/PxWeb/api/v1/sv/KonjBar/indikatorer/Indikatorm.px"

CONSTRUCTION_INDUSTRY = "41-43"
# Konjunkturinstitutet indicators: construction total + SNI 41, 42, 43
KI_INDICATORS = {
    "BBYG": "Byggverksamhet (SNI 41-43)",
    "B41000": "Byggande av hus (SNI 41)",
    "B42000": "Anläggningsarbeten (SNI 42)",
    "B43000": "Specialiserad bygg- och anläggningsverksamhet (SNI 43)",
}

HEADERS = {"User-Agent": "byggkonkurser-portfolio-project"}


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------

def request_with_retry(method: str, url: str, **kwargs) -> requests.Response:
    """GET/POST with a few retries if the API is busy (429) or has a hiccup (5xx)."""
    for attempt in range(5):
        response = requests.request(method, url, headers=HEADERS, timeout=120, **kwargs)
        if response.status_code == 429 or response.status_code >= 500:
            wait = 5 * (attempt + 1)
            print(f"    API busy (HTTP {response.status_code}), waiting {wait} s ...")
            time.sleep(wait)
            continue
        response.raise_for_status()
        return response
    response.raise_for_status()
    return response


def parse_json_stat2(data: dict) -> list[dict]:
    """Turn a JSON-stat 2.0 dataset into a list of flat rows.

    Each row has, per dimension, '<dim>' (code) and '<dim>_label', plus 'value'.
    """
    dim_ids = data["id"]
    categories = []
    for dim_id in dim_ids:
        cat = data["dimension"][dim_id]["category"]
        index = cat["index"]
        # index can be a dict {code: position} or a list of codes
        if isinstance(index, dict):
            codes = sorted(index, key=index.get)
        else:
            codes = list(index)
        labels = cat.get("label", {})
        categories.append([(code, labels.get(code, code)) for code in codes])

    values = data["value"]
    if isinstance(values, dict):  # sparse format {position: value}
        total = 1
        for n in data["size"]:
            total *= n
        values = [values.get(str(i)) for i in range(total)]

    rows = []
    for position, combo in enumerate(itertools.product(*categories)):
        row = {}
        for dim_id, (code, label) in zip(dim_ids, combo):
            row[dim_id] = code
            row[f"{dim_id}_label"] = label
        row["value"] = values[position]
        rows.append(row)
    return rows


def px_month_to_date(period: str) -> str:
    """'2024M03' -> '2024-03-01'"""
    match = re.fullmatch(r"(\d{4})M(\d{2})", period)
    if not match:
        raise ValueError(f"Unexpected month format: {period}")
    return f"{match.group(1)}-{match.group(2)}-01"


def px_quarter_to_date(period: str) -> str:
    """'2024K3' -> '2024-07-01' (first day of the quarter)"""
    match = re.fullmatch(r"(\d{4})K([1-4])", period)
    if not match:
        raise ValueError(f"Unexpected quarter format: {period}")
    first_month = (int(match.group(2)) - 1) * 3 + 1
    return f"{match.group(1)}-{first_month:02d}-01"


def strip_code_prefix(label: str, code: str) -> str:
    """'41-43 Byggindustri' -> 'Byggindustri'"""
    if label.startswith(code + " "):
        return label[len(code) + 1:].strip()
    return label.strip()


def to_int(value):
    return None if value is None else int(round(value))


def write_csv(filename: str, rows: list[dict], columns: list[str]) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / filename
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    print(f"  -> {len(rows):>7} rows saved to {path.relative_to(PROJECT_DIR)}")


def post_pxweb_v1(url: str, query: list[dict]) -> dict:
    body = {"query": query, "response": {"format": "json-stat2"}}
    return request_with_retry("POST", url, json=body).json()


def get_pxweb_v1_values(url: str, variable_code: str) -> list[str]:
    """Read the table metadata and return all value codes for one variable."""
    meta = request_with_retry("GET", url).json()
    for variable in meta["variables"]:
        if variable["code"] == variable_code:
            return variable["values"]
    raise KeyError(f"Variable {variable_code} not found in {url}")


def get_scb_v2(table: str, value_codes: dict[str, str]) -> list[dict]:
    params = {"lang": "sv", "outputFormat": "json-stat2"}
    params.update({f"valueCodes[{k}]": v for k, v in value_codes.items()})
    response = request_with_retry("GET", SCB_V2_BASE.format(table=table), params=params)
    return parse_json_stat2(response.json())


ALL = {"filter": "all", "values": ["*"]}


def items(values: list[str]) -> dict:
    return {"filter": "item", "values": values}


# ---------------------------------------------------------------------
# 1. Bankruptcies per month and industry
# ---------------------------------------------------------------------

def fetch_bankruptcies_monthly() -> None:
    print("Tillväxtanalys: bankruptcies per month and industry ...")
    data = post_pxweb_v1(
        TVA_BASE + "12_konkurser_manad_tot_bransch.px",
        [
            {"code": "Tid", "selection": ALL},
            {"code": "Bransch", "selection": ALL},
            {"code": "variabel", "selection": ALL},
        ],
    )
    rows = parse_json_stat2(data)

    # Pivot: one row per (month, industry) with both measures side by side.
    # variabel 0 = number of bankruptcies, 1 = affected employees
    pivot = {}
    for r in rows:
        key = (r["Tid"], r["Bransch"])
        out = pivot.setdefault(key, {
            "month_date": px_month_to_date(r["Tid"]),
            "industry_code": r["Bransch"],
            "industry_name": strip_code_prefix(r["Bransch_label"], r["Bransch"]),
            "bankruptcies": None,
            "affected_employees": None,
        })
        if r["variabel"] == "0":
            out["bankruptcies"] = to_int(r["value"])
        elif r["variabel"] == "1":
            out["affected_employees"] = to_int(r["value"])

    write_csv(
        "bankruptcies_monthly.csv",
        sorted(pivot.values(), key=lambda x: (x["month_date"], x["industry_code"])),
        ["month_date", "industry_code", "industry_name", "bankruptcies", "affected_employees"],
    )


# ---------------------------------------------------------------------
# 2. Bankruptcies per year and SNI division
# ---------------------------------------------------------------------

def fetch_bankruptcies_yearly_sni() -> None:
    print("Tillväxtanalys: bankruptcies per year and SNI division ...")
    data = post_pxweb_v1(
        TVA_BASE + "09_konkurser_ar_tot_sni2.px",
        [
            {"code": "Tid", "selection": ALL},
            {"code": "Bransch", "selection": ALL},
            {"code": "variabel", "selection": ALL},
        ],
    )
    rows = parse_json_stat2(data)

    pivot = {}
    for r in rows:
        if r["Bransch"] == "samtliga":  # total row - we can sum ourselves
            continue
        key = (r["Tid"], r["Bransch"])
        out = pivot.setdefault(key, {
            "year": int(r["Tid"]),
            "sni_code": r["Bransch"],
            "sni_name": strip_code_prefix(r["Bransch_label"], r["Bransch"]),
            "bankruptcies": None,
            "affected_employees": None,
        })
        if r["variabel"] == "0":
            out["bankruptcies"] = to_int(r["value"])
        elif r["variabel"] == "1":
            out["affected_employees"] = to_int(r["value"])

    write_csv(
        "bankruptcies_yearly_sni.csv",
        sorted(pivot.values(), key=lambda x: (x["year"], x["sni_code"])),
        ["year", "sni_code", "sni_name", "bankruptcies", "affected_employees"],
    )


# ---------------------------------------------------------------------
# 3. Construction bankruptcies per month, municipality, legal form, size class
# ---------------------------------------------------------------------

def fetch_bankruptcies_construction_detail(months_per_request: int = 6) -> None:
    print("Tillväxtanalys: construction bankruptcies per municipality, legal form, size class ...")
    url = TVA_BASE + "14_konkurser_manad_kom_bransch_juridisk_form_storleksklass_popAH.px"

    # The full table is large (months x 290 municipalities x 3 x 7), so we ask
    # for a few months at a time to stay under the API's cell limit.
    months = get_pxweb_v1_values(url, "Tid")

    out = []
    suppressed = 0
    position = 0
    while position < len(months):
        chunk = months[position:position + months_per_request]
        print(f"    {chunk[0]} - {chunk[-1]}")
        try:
            data = post_pxweb_v1(
                url,
                [
                    {"code": "Tid", "selection": items(chunk)},
                    {"code": "Region", "selection": ALL},
                    {"code": "Bransch", "selection": items([CONSTRUCTION_INDUSTRY])},
                    {"code": "Juridisk_form", "selection": ALL},
                    {"code": "Storleksklass", "selection": ALL},
                    {"code": "variabel", "selection": ALL},
                ],
            )
        except requests.HTTPError as error:
            # Too many cells in one request -> try again with fewer months
            if error.response is not None and error.response.status_code in (400, 403, 413) \
                    and months_per_request > 1:
                months_per_request = max(1, months_per_request // 2)
                print(f"    request too large, retrying with {months_per_request} month(s) per request")
                continue
            raise
        position += len(chunk)
        for r in parse_json_stat2(data):
            if r["value"] is None:
                suppressed += 1
                continue
            if r["value"] == 0:  # most combinations are zero - skip them to keep the file small
                continue
            out.append({
                "month_date": px_month_to_date(r["Tid"]),
                "region_code": r["Region"],
                "region_name": strip_code_prefix(r["Region_label"], r["Region"]),
                "legal_form_code": r["Juridisk_form"],
                "legal_form_name": r["Juridisk_form_label"],
                "size_class_code": r["Storleksklass"],
                "size_class_name": r["Storleksklass_label"],
                "bankruptcies": to_int(r["value"]),
            })
        time.sleep(0.5)  # be polite to the API

    if suppressed:
        print(f"    note: {suppressed} cells not published (confidentiality) were skipped")
    write_csv(
        "bankruptcies_construction_detail.csv",
        out,
        ["month_date", "region_code", "region_name", "legal_form_code", "legal_form_name",
         "size_class_code", "size_class_name", "bankruptcies"],
    )


# ---------------------------------------------------------------------
# 4. Construction cost index (SCB, BKI)
# ---------------------------------------------------------------------

def fetch_construction_cost_index() -> None:
    print("SCB: construction cost index (BKI, multi-dwelling buildings) ...")
    rows = get_scb_v2("TAB1368", {
        "Hustyp": "FLERBO",
        "Kostnadsslag": "*",
        "ContentsCode": "PR0502A3",
        "Tid": f"from({START_YEAR}M01)",
    })
    out = [
        {
            "month_date": px_month_to_date(r["Tid"]),
            "cost_type_code": r["Kostnadsslag"],
            "cost_type_name": r["Kostnadsslag_label"],
            "index_value": r["value"],
        }
        for r in rows
    ]
    write_csv(
        "construction_cost_index.csv",
        sorted(out, key=lambda x: (x["month_date"], x["cost_type_code"])),
        ["month_date", "cost_type_code", "cost_type_name", "index_value"],
    )


# ---------------------------------------------------------------------
# 5. Housing starts and completions (SCB)
# ---------------------------------------------------------------------

def fetch_housing_starts() -> None:
    print("SCB: housing starts and completions per quarter, region and house type ...")
    measures = {
        "BO0101A4": "housing_starts",       # påbörjade lägenheter
        "BO0101A3": "housing_completions",  # färdigställda lägenheter
    }
    pivot = {}
    # One request per measure keeps each request well under SCB's cell limit
    for contents_code, column in measures.items():
        rows = get_scb_v2("TAB4572", {
            "Region": "*",
            "Hustyp": "*",
            "ContentsCode": contents_code,
            "Tid": f"from({START_YEAR}K1)",
        })
        for r in rows:
            key = (r["Tid"], r["Region"], r["Hustyp"])
            out = pivot.setdefault(key, {
                "quarter_date": px_quarter_to_date(r["Tid"]),
                "quarter": r["Tid"],
                "region_code": r["Region"],
                "region_name": strip_code_prefix(r["Region_label"], r["Region"]),
                "house_type_code": r["Hustyp"],
                "house_type_name": r["Hustyp_label"],
                "housing_starts": None,
                "housing_completions": None,
            })
            out[column] = to_int(r["value"])
        time.sleep(0.5)

    write_csv(
        "housing_starts_quarterly.csv",
        sorted(pivot.values(), key=lambda x: (x["quarter_date"], x["region_code"], x["house_type_code"])),
        ["quarter_date", "quarter", "region_code", "region_name", "house_type_code",
         "house_type_name", "housing_starts", "housing_completions"],
    )


# ---------------------------------------------------------------------
# 6. Policy rate (Riksbanken)
# ---------------------------------------------------------------------

def fetch_policy_rate() -> None:
    print("Riksbanken: policy rate per banking day ...")
    url = RIKSBANK_URL.format(start=f"{START_YEAR}-01-01", end=date.today().isoformat())
    observations = request_with_retry("GET", url).json()
    out = [{"rate_date": o["date"], "policy_rate": o["value"]} for o in observations]
    write_csv("policy_rate_daily.csv", out, ["rate_date", "policy_rate"])


# ---------------------------------------------------------------------
# 7. Business confidence for construction (Konjunkturinstitutet)
# ---------------------------------------------------------------------

def fetch_business_confidence() -> None:
    print("Konjunkturinstitutet: confidence indicator for construction ...")
    data = post_pxweb_v1(
        KI_CONFIDENCE_URL,
        [
            {"code": "Indikator", "selection": items(list(KI_INDICATORS))},
            {"code": "Period", "selection": ALL},
        ],
    )
    out = []
    for r in parse_json_stat2(data):
        month_date = px_month_to_date(r["Period"])
        if month_date < f"{START_YEAR}-01-01":
            continue
        out.append({
            "month_date": month_date,
            "indicator_code": r["Indikator"],
            # the API sometimes uses the code as label - fall back to our own names
            "indicator_name": (r["Indikator_label"] if r["Indikator_label"] != r["Indikator"]
                               else KI_INDICATORS[r["Indikator"]]),
            "confidence_index": r["value"],
        })
    write_csv(
        "business_confidence_monthly.csv",
        sorted(out, key=lambda x: (x["month_date"], x["indicator_code"])),
        ["month_date", "indicator_code", "indicator_name", "confidence_index"],
    )


# ---------------------------------------------------------------------

if __name__ == "__main__":
    fetch_bankruptcies_monthly()
    fetch_bankruptcies_yearly_sni()
    fetch_bankruptcies_construction_detail()
    fetch_construction_cost_index()
    fetch_housing_starts()
    fetch_policy_rate()
    fetch_business_confidence()
    print("Done. Next step: python src/load_db.py")
