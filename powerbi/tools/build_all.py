"""Reference example: how pages 2-4 of the report were generated (already run - do not re-run as is).

Shows the pattern for writing PBIR pages/visuals with pbir_lib.py. Close Power BI before writing."""
import copy
import json
import shutil
import uuid
from pathlib import Path

from pbir_lib import (M, ORANGE, GREY, INK, MUTED, BLUE, DEFAULT, lit, color, measure, column, agg,
                      proj, pos, obj, scope_equals, container, wrap, textbox, header_visuals,
                      reference_label, page_navigator, no_fill, new_name)

SRC = Path(__file__).resolve().parents[1]  # the powerbi/ folder
OUT = SRC  # writes straight into the project
DESIGN = SRC / "design"
REP = "byggkonkurser.Report"
DEF = f"{REP}/definition"
P1 = "f08c591024a5e8a775e9"


def read(rel):
    return json.loads((SRC / rel).read_text(encoding="utf-8"))


def write(rel, data):
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, (dict, list)):
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    elif isinstance(data, bytes):
        path.write_bytes(data)
    else:
        path.write_text(data, encoding="utf-8")


# (the original build wrote to a temporary folder that was cleared first)

# ---------------------------------------------------------------- page 1 fixes
vis1 = f"{DEF}/pages/{P1}/visuals"

# Subtitle card: transparent fill
sub = read(f"{vis1}/1e248351cff420aec0f2/visual.json")
sub["visual"]["objects"]["fillCustom"] = no_fill()
write(f"{vis1}/1e248351cff420aec0f2/visual.json", sub)

# Bar chart: remove auto subtitle
bar = read(f"{vis1}/9c03c0b668d265b52d5a/visual.json")
bar["visual"].setdefault("visualContainerObjects", {})["subTitle"] = obj({"show": lit(False)})
write(f"{vis1}/9c03c0b668d265b52d5a/visual.json", bar)

# Card 3 (housing starts): reference label like card 1
c3 = read(f"{vis1}/336eb7ad324787677d65/visual.json")
c3["visual"]["objects"].update(reference_label("Påbörjade bostäder 12 mån", "Påbörjade bostäder förändring %",
                                               "mot föregående år", "#C2410C"))
write(f"{vis1}/336eb7ad324787677d65/visual.json", c3)

# Page navigator on page 1
nav1 = page_navigator(1900)
write(f"{vis1}/{nav1['name']}/visual.json", nav1)

# ---------------------------------------------------------------- new pages
page1 = read(f"{DEF}/pages/{P1}/page.json")
report = read(f"{DEF}/report.json")
pages_meta = read(f"{DEF}/pages/pages.json")
registered = next(p for p in report["resourcePackages"] if p["name"] == "RegisteredResources")

PAGES = {}


def new_page(num, display, title, visuals):
    name = new_name()
    img = f"bakgrund_sida{num}.png"
    # register background image
    write(f"{REP}/StaticResources/RegisteredResources/{img}", (DESIGN / img).read_bytes())
    if not any(i["name"] == img for i in registered["items"]):
        registered["items"].append({"name": img, "path": img, "type": "Image"})
    page = copy.deepcopy(page1)
    page["name"] = name
    page["displayName"] = display
    bg = page["objects"]["background"][0]["properties"]["image"]["image"]
    bg["name"] = lit(img)
    bg["url"]["expr"]["ResourcePackageItem"]["ItemName"] = img
    write(f"{DEF}/pages/{name}/page.json", page)
    for v in header_visuals(title, 1000) + visuals:
        write(f"{DEF}/pages/{name}/visuals/{v['name']}/visual.json", v)
    pages_meta["pageOrder"].append(name)
    PAGES[display] = (name, len(visuals) + 4)


def line_style(objects_extra=None):
    o = {
        "lineStyles": obj({"strokeWidth": lit(3)}),
        "categoryAxis": obj({"showAxisTitle": lit(False), "gridlineShow": lit(False), "labelColor": color(MUTED)}),
        "valueAxis": obj({"showAxisTitle": lit(False), "start": lit(0), "labelColor": color(MUTED)}),
        "legend": obj({"show": lit(True), "position": lit("TopRight"), "labelColor": color(INK)}),
    }
    if objects_extra:
        o.update(objects_extra)
    return o


date_col = column("dim_date", "date")
year_col = column("dim_date", "year")

# ---- Page 2: Drivkrafter
rate_y = agg("fact_construction_monthly", "rolling_12m_bankruptcies", 0)
rate_y2 = agg("fact_construction_monthly", "avg_policy_rate", 1)
house_y = agg("fact_construction_quarterly", "rolling_4q_bankruptcies", 0)
house_y2 = agg("fact_construction_quarterly", "rolling_4q_housing_starts", 0)
ll_rate = agg("analysis_lead_lag", "corr_policy_rate_change", 0)
ll_house = agg("analysis_lead_lag", "corr_housing_starts_change", 0)
lag_col = column("analysis_lead_lag", "lag_months")

def dual_line(x, y, w, h, z, y1, y1_name, y2, y2_name, title, subtitle):
    from pbir_lib import query_ref
    return wrap(pos(x, y, w, h, z), {
        "visualType": "lineChart",
        "query": {
            "queryState": {
                "Category": {"projections": [proj(date_col, active=True)]},
                "Y": {"projections": [proj(y1, display=y1_name)]},
                "Y2": {"projections": [proj(y2, display=y2_name)]},
            },
            "sortDefinition": {"sort": [{"field": date_col, "direction": "Ascending"}], "isDefaultSort": True},
        },
        "objects": line_style({
            "dataPoint": [
                {"properties": {"fill": color(ORANGE)}, "selector": {"metadata": query_ref(y1)}},
                {"properties": {"fill": color(BLUE)}, "selector": {"metadata": query_ref(y2)}},
            ],
            "y2Axis": obj({"show": lit(True), "showAxisTitle": lit(False), "labelColor": color(BLUE)}),
        }),
        "visualContainerObjects": container(title, subtitle),
        "drillFilterOtherVisuals": True,
    })

from pbir_lib import query_ref
page2 = [
    dual_line(32, 88, 594, 280, 2000, rate_y, "Byggkonkurser, 12 mån", rate_y2, "Styrränta, %",
              "Byggkonkurser och styrränta", "Konkurser rullande 12 mån (orange) · styrränta % (blå, höger axel)"),
    dual_line(654, 88, 594, 280, 2100, house_y, "Byggkonkurser, 4 kv", house_y2, "Påbörjade bostäder, 4 kv",
              "Byggkonkurser och påbörjade bostäder", "Rullande 4 kvartal · konkurser (orange) · påbörjade bostäder (blå, höger axel)"),
    wrap(pos(32, 396, 784, 280, 2200), {
        "visualType": "clusteredColumnChart",
        "query": {
            "queryState": {
                "Category": {"projections": [proj(lag_col, active=True, display="Månader senare")]},
                "Y": {"projections": [proj(ll_rate, display="Styrränta upp"),
                                      proj(ll_house, display="Påbörjade bostäder upp")]},
            },
            "sortDefinition": {"sort": [{"field": lag_col, "direction": "Ascending"}], "isDefaultSort": True},
        },
        "objects": {
            "dataPoint": [
                {"properties": {"fill": color(ORANGE)}, "selector": {"metadata": query_ref(ll_rate)}},
                {"properties": {"fill": color(BLUE)}, "selector": {"metadata": query_ref(ll_house)}},
            ],
            "categoryAxis": obj({"axisType": lit("Categorical"), "showAxisTitle": lit(True),
                                 "labelColor": color(MUTED)}),
            "valueAxis": obj({"showAxisTitle": lit(False), "labelColor": color(MUTED)}),
            "labels": obj({"show": lit(True), "color": color(INK), "fontSize": lit(9), "labelPrecision": lit(2)}),
            "legend": obj({"show": lit(True), "position": lit("TopRight"), "labelColor": color(INK)}),
        },
        "visualContainerObjects": container("Hur lång tid tar det innan det syns i konkurserna?",
                                            "Korrelation mellan förändringen i drivkraften och förändringen i konkurser N månader senare"),
        "drillFilterOtherVisuals": True,
    }),
    textbox(858, 400, 384, 272, 2300, [
        [("Slutsatser", 14, INK, True)],
        [("", 6, INK, False)],
        [("Räntan", 11, ORANGE, True)],
        [("Höjd styrränta följs av fler byggkonkurser efter ca 6–12 månader (r = 0,64).", 11, INK, False)],
        [("", 6, INK, False)],
        [("Bostäderna", 11, ORANGE, True)],
        [("När bostadsbyggandet faller ökar konkurserna ca ett halvår senare (r = −0,56).", 11, INK, False)],
        [("", 6, INK, False)],
        [("Barometern", 11, ORANGE, True)],
        [("Företagens framtidstro fungerade inte som tidig varningssignal.", 11, INK, False)],
        [("", 6, INK, False)],
        [("Korrelation är inte orsak – men mönstret är tydligt.", 9, MUTED, False)],
    ]),
]
new_page(2, "Drivkrafter", "Räntan och bostadsbyggandet slår igenom efter ett halvår", page2)

# ---- Page 3: Geografi
county_col = column("dim_region", "county_name")
ac_county = column("analysis_counties", "county")
ac_change = agg("analysis_counties", "change_pct", 0)
page3 = [
    wrap(pos(32, 88, 464, 588, 2000), {
        "visualType": "azureMap",
        "query": {"queryState": {
            "Category": {"projections": [proj(county_col, active=True)]},
            "Size": {"projections": [proj(measure("Byggkonkurser 12 mån"), active=True)]},
        }},
        "objects": {
            "bubbleLayer": obj({"show": lit(True)}),
            "dataPoint": obj({"fill": color(ORANGE)}),
        },
        "visualContainerObjects": container("Byggkonkurser per län, senaste 12 mån",
                                            "Bubblans storlek = antal konkurser"),
        "drillFilterOtherVisuals": True,
    }),
    wrap(pos(524, 88, 324, 588, 2100), {
        "visualType": "clusteredBarChart",
        "query": {
            "queryState": {
                "Category": {"projections": [proj(ac_county, active=True)]},
                "Y": {"projections": [proj(ac_change, display="Förändring, %")]},
            },
            "sortDefinition": {"sort": [{"field": ac_change, "direction": "Descending"}], "isDefaultSort": True},
        },
        "objects": {
            "dataPoint": [
                {"properties": {"fill": color(GREY)}},
                {"properties": {"fill": color(ORANGE)}, "selector": scope_equals(ac_county, "Södermanlands län")},
            ],
            "labels": obj({"show": lit(True), "color": color(INK), "fontSize": lit(9), "labelPrecision": lit(0)}),
            "categoryAxis": obj({"showAxisTitle": lit(False), "labelColor": color(INK)}),
            "valueAxis": obj({"show": lit(False), "gridlineShow": lit(False)}),
            "legend": obj({"show": lit(False)}),
        },
        "visualContainerObjects": container("Ökning under krisen, %", "Snitt per år 2023–2025 jämfört med 2019–2021"),
        "drillFilterOtherVisuals": True,
    }),
    wrap(pos(884, 92, 356, 64, 2200), {
        "visualType": "slicer",
        "query": {"queryState": {"Values": {"projections": [proj(county_col, active=True)]}}},
        "objects": {
            "data": obj({"mode": lit("Dropdown")}),
            "header": obj({"show": lit(True), "text": lit("Välj län"), "fontColor": color(INK), "textSize": lit(11)}),
        },
        "visualContainerObjects": container(),
        "drillFilterOtherVisuals": True,
    }),
    wrap(pos(884, 164, 356, 512, 2300), {
        "visualType": "pivotTable",
        "query": {
            "queryState": {
                "Rows": {"projections": [proj(column("dim_region", "region_name"), active=True, display="Kommun")]},
                "Values": {"projections": [
                    proj(measure("Byggkonkurser 12 mån"), display="12 mån"),
                    proj(measure("Förändring 12 mån %"), display="Förändring"),
                    proj(measure("Konkurser per 1 000 påbörjade bostäder"), display="Per 1 000 bost."),
                ]},
            },
            "sortDefinition": {"sort": [{"field": measure("Byggkonkurser 12 mån"), "direction": "Descending"}],
                               "isDefaultSort": True},
        },
        "objects": {
            "columnHeaders": obj({"fontColor": color(INK), "bold": lit(True), "fontSize": lit(10)}),
            "rowHeaders": obj({"fontColor": color(INK), "fontSize": lit(10)}),
            "values": obj({"fontColorPrimary": color(INK), "fontSize": lit(10)}),
            "subTotals": obj({"rowSubtotals": lit(False)}),
        },
        "visualContainerObjects": container("Kommuner, senaste 12 mån"),
        "drillFilterOtherVisuals": True,
    }),
]
new_page(3, "Geografi", "Stockholm störst – Södermanland ökade mest", page3)

# ---- Page 4: Vem går i konkurs?
size_col = column("dim_size_class", "size_group")
size_colors = {"Inga anställda": "#D9DEE4", "1-4 anställda": GREY, "5-19 anställda": "#616E7C", "20+ anställda": ORANGE}
page4 = [
    wrap(pos(32, 88, 744, 372, 2000), {
        "visualType": "hundredPercentStackedColumnChart",
        "query": {
            "queryState": {
                "Category": {"projections": [proj(year_col, active=True, display="År")]},
                "Series": {"projections": [proj(size_col, display="Storlek")]},
                "Y": {"projections": [proj(measure("Byggkonkurser"))]},
            },
            "sortDefinition": {"sort": [{"field": year_col, "direction": "Ascending"}], "isDefaultSort": True},
        },
        "objects": {
            "dataPoint": [{"properties": {"fill": color(c)}, "selector": scope_equals(size_col, g)}
                          for g, c in size_colors.items()],
            "categoryAxis": obj({"axisType": lit("Categorical"), "showAxisTitle": lit(False), "labelColor": color(MUTED)}),
            "valueAxis": obj({"showAxisTitle": lit(False), "labelColor": color(MUTED)}),
            "legend": obj({"show": lit(True), "position": lit("TopRight"), "labelColor": color(INK)}),
        },
        "visualContainerObjects": container("Byggkonkurser efter antal anställda",
                                            "Andel av årets byggkonkurser"),
        "drillFilterOtherVisuals": True,
    }),
    wrap(pos(804, 88, 444, 372, 2100), {
        "visualType": "lineChart",
        "query": {
            "queryState": {
                "Category": {"projections": [proj(year_col, active=True, display="År")]},
                "Y": {"projections": [proj(measure("Andel aktiebolag %"))]},
            },
            "sortDefinition": {"sort": [{"field": year_col, "direction": "Ascending"}], "isDefaultSort": True},
        },
        "objects": {
            "dataPoint": obj({"fill": color(ORANGE)}, {"metadata": f"{M}.Andel aktiebolag %"}),
            "lineStyles": obj({"strokeWidth": lit(3)}),
            "markers": obj({"show": lit(True)}),
            "categoryAxis": obj({"showAxisTitle": lit(False), "gridlineShow": lit(False), "labelColor": color(MUTED)}),
            "valueAxis": obj({"showAxisTitle": lit(False), "start": lit(0), "end": lit(1), "labelColor": color(MUTED)}),
            "legend": obj({"show": lit(False)}),
        },
        "visualContainerObjects": container("Andel aktiebolag", "Av årets byggkonkurser"),
        "drillFilterOtherVisuals": True,
    }),
    wrap(pos(32, 488, 744, 188, 2200), {
        "visualType": "clusteredColumnChart",
        "query": {
            "queryState": {
                "Category": {"projections": [proj(year_col, active=True, display="År")]},
                "Y": {"projections": [proj(measure("Byggkonkurser 20+ anställda"))]},
            },
            "sortDefinition": {"sort": [{"field": year_col, "direction": "Ascending"}], "isDefaultSort": True},
        },
        "objects": {
            "dataPoint": obj({"fill": color(ORANGE)}),
            "labels": obj({"show": lit(True), "color": color(INK), "fontSize": lit(9)}),
            "categoryAxis": obj({"axisType": lit("Categorical"), "showAxisTitle": lit(False), "labelColor": color(MUTED)}),
            "valueAxis": obj({"show": lit(False), "gridlineShow": lit(False)}),
            "legend": obj({"show": lit(False)}),
        },
        "visualContainerObjects": container("Byggföretag med 20+ anställda som gått i konkurs"),
        "drillFilterOtherVisuals": True,
    }),
    textbox(828, 494, 412, 176, 2300, [
        [("Varför hoppar staplarna 2021?", 12, INK, True)],
        [("", 5, INK, False)],
        [("Andelen konkurser i företag utan anställda ökar från ca 40 % till 65 % – samma år i alla "
          "branscher. Det tyder på att Tillväxtanalys ändrade hur anställda räknas, inte på en verklig "
          "förändring.", 10, INK, False)],
    ]),
]
new_page(4, "Vem går i konkurs?", "Nio av tio byggföretag som går i konkurs är aktiebolag", page4)

write(f"{DEF}/report.json", report)
write(f"{DEF}/pages/pages.json", pages_meta)

# ---------------------------------------------------------------- model: new measure
tmdl_path = "byggkonkurser.SemanticModel/definition/tables/_Mått.tmdl"
s = (SRC / tmdl_path).read_bytes().decode("utf-8")
if "Byggkonkurser 20+ anställda" not in s:
    marker = "\tcolumn 'Kolumn 1'\r\n"
    assert marker in s
    new = ("\tmeasure 'Byggkonkurser 20+ anställda' =\r\n"
           "\t\t\t\r\n"
           "\t\t\tCALCULATE ( [Byggkonkurser], dim_size_class[size_group] = \"20+ anställda\" )\r\n"
           "\t\tformatString: #,0\r\n"
           f"\t\tlineageTag: {uuid.uuid4()}\r\n"
           "\r\n")
    s = s.replace(marker, new + marker, 1)
write(tmdl_path, s.encode("utf-8"))

for k, v in PAGES.items():
    print(k, v)
print("pageOrder", pages_meta["pageOrder"])
