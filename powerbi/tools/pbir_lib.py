"""Small helper library for writing Power BI PBIR visual.json files by hand."""
import secrets

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.9.0/schema.json"
S = 1.5  # design grid is 1280x720, the report canvas is 1920x1080

M = "_Mått"
NAVY, ORANGE, GREY, INK, MUTED, BLUE = "#14213D", "#F26B1D", "#A7B1BC", "#1F2933", "#616E7C", "#3A6EA5"
SEGOE = "'Segoe UI', wf_segoe-ui_normal, helvetica, arial, sans-serif"
SEGOE_SB = "'Segoe UI Semibold', wf_segoe-ui_semibold, helvetica, arial, sans-serif"
DEFAULT = {"id": "default"}


def new_name():
    return secrets.token_hex(10)


def lit(v):
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": f"'{v}'"}}}


def color(hex_):
    return {"solid": {"color": lit(hex_)}}


def measure(name, table=M):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def column(table, name):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


AGG_NAMES = {0: "Sum", 1: "Avg"}


def agg(table, name, fn=0):
    return {"Aggregation": {"Expression": column(table, name), "Function": fn}}


def query_ref(field):
    if "Aggregation" in field:
        c = field["Aggregation"]["Expression"]["Column"]
        return f"{AGG_NAMES[field['Aggregation']['Function']]}({c['Expression']['SourceRef']['Entity']}.{c['Property']})"
    kind = "Measure" if "Measure" in field else "Column"
    f = field[kind]
    return f"{f['Expression']['SourceRef']['Entity']}.{f['Property']}"


def proj(field, active=False, display=None):
    if "Aggregation" in field:
        native = field["Aggregation"]["Expression"]["Column"]["Property"]
    else:
        native = field["Measure" if "Measure" in field else "Column"]["Property"]
    p = {"field": field, "queryRef": query_ref(field), "nativeQueryRef": native}
    if active:
        p["active"] = True
    if display:
        p["displayName"] = display
    return p


def pos(x, y, w, h, z):
    return {"x": round(x * S, 1), "y": round(y * S, 1), "z": z,
            "height": round(h * S, 1), "width": round(w * S, 1), "tabOrder": z}


def obj(props, selector=None):
    entry = {"properties": props}
    if selector:
        entry["selector"] = selector
    return [entry]


def scope_equals(col_field, value):
    """Selector for one category value, e.g. a single bar."""
    return {"data": [{"scopeId": {"Comparison": {
        "ComparisonKind": 0, "Left": col_field, "Right": {"Literal": {"Value": f"'{value}'"}}}}}]}


def container(title=None, subtitle=None):
    vco = {
        "background": obj({"show": lit(False)}),
        "border": obj({"show": lit(False)}),
        "dropShadow": obj({"show": lit(False)}),
    }
    if title:
        vco["title"] = obj({"show": lit(True), "text": lit(title), "fontSize": lit(14),
                            "fontColor": color(INK), "bold": lit(True), "alignment": lit("left")})
        if subtitle:
            vco["subTitle"] = obj({"show": lit(True), "text": lit(subtitle), "fontSize": lit(10),
                                   "fontColor": color(MUTED), "alignment": lit("left")})
        else:
            vco["subTitle"] = obj({"show": lit(False)})
    else:
        vco["title"] = obj({"show": lit(False)})
    return vco


def wrap(position, visual):
    return {"$schema": SCHEMA, "name": new_name(), "position": position, "visual": visual}


def textbox(x, y, w, h, z, paragraphs):
    """paragraphs: list of lists of (text, size_pt, color, semibold)."""
    paras = [{"textRuns": [{"value": t, "textStyle": {"fontFamily": SEGOE_SB if sb else SEGOE,
                                                      "fontSize": f"{size}pt", "color": c}}
                           for t, size, c, sb in para]} for para in paragraphs]
    return wrap(pos(x, y, w, h, z), {
        "visualType": "textbox",
        "objects": {"general": obj({"paragraphs": paras})},
        "visualContainerObjects": container(),
        "drillFilterOtherVisuals": True,
    })


def no_fill():
    # Both entries are needed for the new card to drop its white fill
    return [{"properties": {"show": lit(False)}, "selector": DEFAULT},
            {"properties": {"show": lit(False)}}]


def card(x, y, w, h, z, measure_name, label, value_size=30, label_size=11,
         value_color=INK, label_color=MUTED, show_label=True):
    return wrap(pos(x, y, w, h, z), {
        "visualType": "cardVisual",
        "query": {"queryState": {"Data": {"projections": [proj(measure(measure_name))]}}},
        "objects": {
            "value": obj({"fontSize": lit(value_size), "fontColor": color(value_color),
                          "bold": lit(True), "labelDisplayUnits": lit(1)}, DEFAULT),
            "label": obj({"show": lit(show_label), "text": lit(label), "fontSize": lit(label_size),
                          "fontColor": color(label_color)}, DEFAULT),
            "outline": obj({"show": lit(False)}, DEFAULT),
            "fillCustom": no_fill(),
            "accentBar": obj({"show": lit(False)}, DEFAULT),
            "padding": obj({"paddingUniform": lit(4)}, DEFAULT),
        },
        "visualContainerObjects": container(),
        "drillFilterOtherVisuals": True,
    })


def reference_label(card_measure, ref_measure, title, value_color):
    """Objects for a card's reference label (pattern copied from a card saved by Power BI)."""
    rid = f"field-{secrets.token_hex(4)}-{secrets.token_hex(2)}-{secrets.token_hex(2)}-{secrets.token_hex(2)}-{secrets.token_hex(6)}"
    meta = f"{M}.{card_measure}"
    return {
        "referenceLabel": [{"properties": {"value": {"expr": measure(ref_measure)}},
                            "selector": {"data": [{"dataViewWildcard": {"matchingOption": 0}}],
                                         "metadata": meta, "id": rid, "order": 0}}],
        "referenceLabelTitle": [{"properties": {"titleContentType": lit("custom"), "titleText": lit(title)},
                                 "selector": {"metadata": meta, "id": rid}}],
        "referenceLabelValue": [{"properties": {"valueFontColor": color(value_color)},
                                 "selector": {"metadata": meta, "id": rid}}],
        "divider": obj({"show": lit(False)}, DEFAULT),
    }


def page_navigator(z):
    return wrap(pos(816, 16, 440, 32, z), {
        "visualType": "pageNavigator",
        "objects": {
            "fill": [
                {"properties": {"show": lit(True)}},
                {"properties": {"fillColor": color(NAVY), "transparency": lit(100)}, "selector": {"id": "default"}},
                {"properties": {"fillColor": color("#22335A"), "transparency": lit(0)}, "selector": {"id": "hover"}},
                {"properties": {"fillColor": color(ORANGE), "transparency": lit(0)}, "selector": {"id": "selected"}},
            ],
            "outline": [
                {"properties": {"show": lit(True)}},
                {"properties": {"lineColor": color("#3B4A6B")}, "selector": {"id": "default"}},
                {"properties": {"lineColor": color(ORANGE)}, "selector": {"id": "selected"}},
            ],
            "text": [
                {"properties": {"show": lit(True)}},
                {"properties": {"fontColor": color("#FFFFFF"), "fontSize": lit(10),
                                "fontFamily": lit("Segoe UI")}, "selector": {"id": "default"}},
                {"properties": {"fontColor": color("#FFFFFF"), "fontSize": lit(10),
                                "fontFamily": lit("Segoe UI Semibold")}, "selector": {"id": "selected"}},
            ],
            "shape": obj({"tileShape": lit("rectangle"), "roundEdge": lit(14)}, {"id": "default"}),
        },
        "visualContainerObjects": container(),
    })


def header_visuals(title, z):
    """Title, date subtitle, source line and page navigator for a page."""
    return [
        textbox(68, 6, 720, 34, z, [[(title, 20, "#FFFFFF", True)]]),
        card(68, 36, 420, 24, z + 100, "Datum text", "", value_size=10, value_color="#C3CCDA", show_label=False),
        textbox(24, 690, 900, 24, z + 200, [[(
            "Källa: Tillväxtanalys, SCB, Riksbanken, Konjunkturinstitutet  ·  Byggkonkurser = SNI 41–43",
            8, MUTED, False)]]),
        page_navigator(z + 300),
    ]
