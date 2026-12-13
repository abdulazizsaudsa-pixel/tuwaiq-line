"""TUWAIQ workbook builder: JSON spec -> real .xlsx (formulas, tables, validation, conditional formatting, charts, dashboard).

Spec (all JSON-serialisable, dates are ISO strings):
{
 "title": str, "lang": "en"|"ar", "currency": "SAR",
 "sheets": [ {"id","name","type":"table","title","subtitle","params":[...],"columns":[...],"rows":[{key:value}],"spare":25,"gantt":{...}} ,
             {"id","name","type":"dashboard","kpis":[...],"blocks":[...],"charts":[...]} ],
 "notes": [str]
}
Formula tokens:  {key} same-row cell | {key^} previous-row cell | {sheetid.key} whole data column range | {@sheetid.param} absolute param cell | {label} (dashboard blocks)
"""
import re, datetime as dt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import Rule, DataBarRule, ColorScaleRule
from openpyxl.styles.differential import DifferentialStyle
from openpyxl.chart import BarChart, LineChart, PieChart, DoughnutChart, Reference, Series
from openpyxl.chart.series import DataPoint
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.chart.title import Title
from openpyxl.chart.text import Text
from openpyxl.chart.data_source import NumFmt
from openpyxl.chart.layout import Layout, ManualLayout
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import Paragraph, ParagraphProperties, CharacterProperties, Font as DFont, RegularTextRun

FONT = "Arial"
INK, MUTED, LINE = "1F2937", "6B7280", "D9E2DD"
DARK, EMER, EMER_D, MINT, SLATE = "07130F", "10B981", "0F5132", "ECFDF5", "334155"
PALETTE = ["10B981", "0EA5E9", "F59E0B", "8B5CF6", "EF4444", "64748B", "14B8A6", "EC4899"]
HR = 6          # header row of every table sheet
FIRST = HR + 1  # first data row
MAX_ROWS = 400
FMT = {"text": None, "date": "dd/mm/yyyy", "num": "#,##0", "dec": "#,##0.00", "money": "#,##0", "pct": "0%", "int": "0", "mult": "0.00"}
THIN = Side(style="thin", color=LINE)
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def fill(c): return PatternFill("solid", start_color=c, end_color=c)
def font(sz=10, b=False, color=INK, i=False): return Font(name=FONT, size=sz, bold=b, color=color, italic=i)
def today(): return dt.date.today()


def to_date(v):
    if isinstance(v, dt.datetime): return v.date()
    if isinstance(v, dt.date): return v
    if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v.strip()):
        try: return dt.date.fromisoformat(v.strip())
        except ValueError: return None
    return None


def safe_sheet_name(n, used):
    n = re.sub(r"[\[\]:*?/\\]", " ", str(n)).strip()[:31] or "Sheet"
    base, k = n, 2
    while n.lower() in used:
        suffix = f" {k}"; n = base[:31 - len(suffix)] + suffix; k += 1
    used.add(n.lower()); return n


def clean_header(h): return re.sub(r"[\[\]#'\"]", "", str(h)).strip()[:60] or "Col"


class Layout_:
    """Computed positions for one table sheet (pass 1)."""
    def __init__(self, sh, name):
        self.id, self.name, self.sh = sh["id"], name, sh
        self.cols = []
        self.hr, self.first = HR, FIRST
        nrows = len(sh.get("rows", [])) + int(sh.get("spare", 25))
        self.nrows = max(1, min(nrows, MAX_ROWS))
        self.last = self.first + self.nrows - 1
        seen = set()
        for j, c in enumerate(sh["columns"]):
            h = clean_header(c.get("h", c["key"])); k = 2
            while h.lower() in seen: h = f"{h} {k}"; k += 1
            seen.add(h.lower())
            self.cols.append(dict(c, idx=j + 1, letter=L(j + 1), header=h, input=("f" not in c)))
        self.by = {c["key"]: c for c in self.cols}
        self.params = {}
        for i, p in enumerate(sh.get("params", [])):
            self.params[p["key"]] = dict(p, col=L(1 + i), lab_row=3, val_row=4, addr=f"${L(1+i)}$4")

    def rng(self, key, sheet_prefix=True):
        c = self.by[key]
        r = f"${c['letter']}${self.first}:${c['letter']}${self.last}"
        return (f"'{self.name}'!" + r) if sheet_prefix else r


def build_workbook(spec, path):
    lang = spec.get("lang", "en"); rtl = lang == "ar"
    cur = spec.get("currency", "SAR")
    wb = Workbook(); wb.remove(wb.active)
    used = set()
    layouts = {}
    for sh in spec["sheets"]:
        sh["_name"] = safe_sheet_name(sh["name"], used)
    guide_name = safe_sheet_name("دليل الاستخدام" if rtl else "Guide", used)
    for sh in spec["sheets"]:
        if sh["type"] == "table": layouts[sh["id"]] = Layout_(sh, sh["_name"])
    all_names = [sh["_name"] for sh in spec["sheets"]] + [guide_name]

    def resolve(expr, lay=None, r=None, label_addr=None, from_sheet=None):
        def sub(m):
            tok = m.group(1)
            if tok == "label": return label_addr
            if tok.startswith("@"):
                sid, key = tok[1:].split(".")
                p = layouts[sid].params[key]
                return f"'{layouts[sid].name}'!{p['addr']}" if layouts[sid].name != from_sheet else p["addr"]
            if "." in tok and ":" in tok:          # 2-D block  sid.k1:k2  or header row  sid.k1:k2#h
                head = tok.endswith("#h"); t2 = tok[:-2] if head else tok
                sid, ks = t2.split("."); k1, k2 = ks.split(":")
                lo = layouts[sid]; pre = "" if lo.name == from_sheet else f"'{lo.name}'!"
                a, b = lo.by[k1]["letter"], lo.by[k2]["letter"]
                return f"{pre}${a}${lo.hr}:${b}${lo.hr}" if head else f"{pre}${a}${lo.first}:${b}${lo.last}"
            if "." in tok:
                sid, key = tok.split(".")
                return layouts[sid].rng(key, sheet_prefix=(layouts[sid].name != from_sheet))
            if tok.endswith("^"): return f"{lay.by[tok[:-1]]['letter']}{r-1}"
            if tok.startswith("$"): return f"${lay.by[tok[1:]]['letter']}{r}"
            if lay and tok in lay.by: return f"{lay.by[tok]['letter']}{r}"
            if lay and tok in lay.params: return lay.params[tok]["addr"]
            raise KeyError(f"unknown token {{{tok}}} in {expr}")
        return re.sub(r"\{([^{}]+)\}", sub, expr)

    layout_out = {}
    for sh in spec["sheets"]:
        if sh["type"] != "table": continue
        lay = layouts[sh["id"]]
        ws = wb.create_sheet(sh["_name"])
        _table_sheet(ws, wb, spec, sh, lay, resolve, rtl, cur, all_names)
        layout_out[sh["id"]] = dict(name=lay.name, hr=lay.hr, first=lay.first, last=lay.last,
                                    cols=[dict(key=c["key"], header=c["header"], type=c.get("type", "text"), letter=c["letter"], input=c["input"], opts=c.get("opts"), w=c.get("w", 14)) for c in lay.cols],
                                    params={k: dict(label=p.get("label"), addr=p["addr"].replace("$", ""), type=p.get("type", "num")) for k, p in lay.params.items()})
    dash_out = None
    for sh in spec["sheets"]:
        if sh["type"] == "dashboard":
            ws = wb.create_sheet(sh["_name"], 0)
            dash_out = _dashboard(ws, wb, spec, sh, layouts, resolve, rtl, cur, all_names)
    _guide(wb, spec, guide_name, rtl, all_names)
    wb.active = 0
    wb.properties.title = spec.get("title", "TUWAIQ plan"); wb.properties.creator = "TUWAIQ"
    wb.calculation.fullCalcOnLoad = True
    wb.save(path)
    return dict(tables=layout_out, dashboard=dash_out, guide=guide_name)


# ------------------------------------------------------------------ header band + nav
def _band(ws, title, subtitle, ncols, rtl, all_names, here):
    ncols = max(ncols, len(all_names) + 1, 10)
    for c in range(1, ncols + 1):
        ws.cell(1, c).fill = fill(DARK); ws.cell(2, c).fill = fill("0B2A21")
    ws.row_dimensions[1].height = 34; ws.row_dimensions[2].height = 19
    ws["A1"] = f"TUWAIQ   |   {title}"
    ws["A1"].font = font(15, True, "FFFFFF"); ws["A1"].alignment = Alignment(vertical="center", indent=1)
    for i, n in enumerate(all_names):
        c = ws.cell(2, i + 1)
        c.value = f'=HYPERLINK("#\'{n}\'!A1","{n}")'
        c.font = font(9, True, EMER if n == here else "D1FAE5"); c.alignment = Alignment(horizontal="center", vertical="center", shrink_to_fit=True)
    if subtitle:
        ws.cell(1, ncols).value = subtitle
        ws.cell(1, ncols).font = font(9, False, "9CA3AF", True); ws.cell(1, ncols).alignment = Alignment(horizontal="right" if not rtl else "left", vertical="center")


def _cf_map(ws, rng, first, mapping):
    for val, color in mapping.items():
        light = _tint(color)
        ws.conditional_formatting.add(rng, Rule(type="expression", dxf=DifferentialStyle(font=Font(name=FONT, bold=True, color=color), fill=fill(light)),
                                                formula=[f'{first}="{val}"'], stopIfTrue=False))


def _tint(hexc, t=0.85):
    r, g, b = int(hexc[0:2], 16), int(hexc[2:4], 16), int(hexc[4:6], 16)
    return "%02X%02X%02X" % tuple(int(x + (255 - x) * t) for x in (r, g, b))


def _table_sheet(ws, wb, spec, sh, lay, resolve, rtl, cur, all_names):
    ws.sheet_view.showGridLines = False
    ws.sheet_view.rightToLeft = rtl
    ws.sheet_properties.tabColor = sh.get("tab", EMER)
    ncols = len(lay.cols)
    _band(ws, sh.get("title", sh["name"]), sh.get("subtitle"), ncols, rtl, all_names, lay.name)
    # params block (row 3 labels, row 4 values)
    for key, p in lay.params.items():
        lc = ws[f"{p['col']}3"]; lc.value = p["label"]; lc.font = font(8, True, MUTED); lc.alignment = Alignment(wrap_text=True, vertical="bottom")
        vc = ws[f"{p['col']}4"]
        t = p.get("type", "num"); v = p.get("value")
        if t == "date": v = to_date(v) or today()
        if isinstance(v, str) and t != "date" and not v.startswith("="): vc.data_type = "s"
        vc.value = v; vc.font = font(12, True, "0B4F36"); vc.fill = fill("FFF7D6"); vc.border = BORDER
        vc.alignment = Alignment(horizontal="center", vertical="center")
        vc.number_format = {"date": FMT["date"], "pct": "0%", "money": "#,##0", "num": "#,##0.##", "text": "@"}.get(t, "General")
        if t == "pct": _dv(ws, f"{p['col']}4", dict(kind="pct"))
        if t == "date": _dv(ws, f"{p['col']}4", dict(kind="date"))
    ws.row_dimensions[3].height = 24; ws.row_dimensions[4].height = 24
    if sh.get("note"):
        ws[f"A{HR-1}"] = sh["note"]; ws[f"A{HR-1}"].font = font(9, False, MUTED, True)
    # headers
    for c in lay.cols:
        h = ws.cell(HR, c["idx"], c["header"] + (f" ({cur})" if c.get("type") == "money" and c.get("cur", True) and "(" not in c["header"] else ""))
        c["header_cell"] = h.value
        h.font = font(10, True, "FFFFFF"); h.fill = fill(SLATE if not c["input"] else EMER_D)
        h.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); h.border = BORDER
        ws.column_dimensions[c["letter"]].width = c.get("w", 14)
    ws.row_dimensions[HR].height = 34
    # data
    rows = sh.get("rows", [])
    for i in range(lay.nrows):
        r = lay.first + i
        row = rows[i] if i < len(rows) else {}
        for c in lay.cols:
            cell = ws.cell(r, c["idx"]); t = c.get("type", "text")
            if c["input"]:
                v = row.get(c["key"])
                if t == "date": v = to_date(v) if v not in (None, "") else None
                elif t in ("num", "dec", "money", "pct", "int", "mult") and v not in (None, ""):
                    try: v = float(v) if t in ("dec", "pct", "mult") else (int(v) if float(v) == int(float(v)) else float(v))
                    except (TypeError, ValueError): v = None
                if isinstance(v, str):
                    cell.value = v; cell.data_type = "s"            # never let user text become a formula
                else: cell.value = v
                cell.fill = fill("FFFFFF")
            else:
                expr = c["f"]
                if i == 0 and c.get("first_f"): expr = c["first_f"]
                guard = c.get("guard", "auto")
                body = resolve(expr, lay, r, from_sheet=lay.name)
                if guard == "auto":
                    g = next((x for x in lay.cols if x["input"]), None)
                    guard = g["key"] if g else None
                if guard:
                    gc = f"{lay.by[guard]['letter']}{r}"
                    body = f'IF({gc}="","",{body})'
                cell.value = "=" + body; cell.fill = fill("F3F7F5")
            cell.font = font(10, bool(c.get("bold"))); cell.border = BORDER
            if FMT.get(t): cell.number_format = FMT[t]
            if c.get("fmt"): cell.number_format = c["fmt"]
            al = c.get("align") or ("center" if t in ("date", "pct", "int", "mult") or c.get("opts") or c.get("list_ref") else None)
            cell.alignment = Alignment(horizontal=al, vertical="center", wrap_text=bool(c.get("wrap")))
    # table object
    ref = f"A{HR}:{L(ncols)}{lay.last}"
    t = Table(displayName=re.sub(r"\W", "_", "tbl_" + lay.id)[:40], ref=ref)
    t.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
    ws.add_table(t)
    t._initialise_columns()
    for j, c in enumerate(lay.cols): t.tableColumns[j].name = c["header_cell"]
    # validation + conditional formatting
    for c in lay.cols:
        rng = f"{c['letter']}{lay.first}:{c['letter']}{lay.last}"
        first = f"{c['letter']}{lay.first}"
        if c["input"]:
            if c.get("opts"): _dv(ws, rng, dict(kind="list", opts=c["opts"]))
            elif c.get("list_ref"): _dv(ws, rng, dict(kind="listref", ref=resolve(c["list_ref"], lay, lay.first, from_sheet=lay.name)))
            elif c.get("type") == "date": _dv(ws, rng, dict(kind="date"))
            elif c.get("type") == "pct": _dv(ws, rng, dict(kind="pct"))
            elif c.get("type") in ("num", "money", "dec", "int"): _dv(ws, rng, dict(kind="num", whole=(c.get("type") == "int")))
        for cf in c.get("cf", []):
            k = cf["k"]
            if k == "map": _cf_map(ws, rng, first, cf["map"])
            elif k == "bar": ws.conditional_formatting.add(rng, DataBarRule(start_type="num", start_value=0, end_type="num", end_value=cf.get("max", 1), color=cf.get("color", EMER)))
            elif k == "neg": ws.conditional_formatting.add(rng, Rule(type="expression", dxf=DifferentialStyle(font=Font(name=FONT, bold=True, color="DC2626")), formula=[f"AND(ISNUMBER({first}),{first}<0)"]))
            elif k == "scale": ws.conditional_formatting.add(rng, ColorScaleRule(start_type="num", start_value=cf.get("lo", 0), start_color="FEE2E2", mid_type="num", mid_value=cf.get("mid", 0.5), mid_color="FEF3C7", end_type="num", end_value=cf.get("hi", 1), end_color="BBF7D0"))
            elif k == "late":
                st = lay.by[cf["status"]]["letter"]
                ws.conditional_formatting.add(rng, Rule(type="expression", dxf=DifferentialStyle(font=Font(name=FONT, bold=True, color="DC2626"), fill=fill("FEE2E2")),
                                                        formula=[f'AND(ISNUMBER({first}),{first}<TODAY(),${st}{lay.first}<>"{cf["done"]}",${st}{lay.first}<>"")']))
            elif k == "expr":
                ws.conditional_formatting.add(rng, Rule(type="expression", dxf=DifferentialStyle(font=Font(name=FONT, bold=True, color=cf.get("color", "DC2626")), fill=fill(cf.get("fill", "FEE2E2"))),
                                                        formula=[resolve(cf["f"], lay, lay.first, from_sheet=lay.name)]))
    # gantt strip
    g = sh.get("gantt")
    if g:
        s_l, e_l = lay.by[g["start"]]["letter"], lay.by[g["end"]]["letter"]
        c0 = ncols + 2; weeks = int(g.get("weeks", 26))
        ws.cell(HR - 1, c0).value = g.get("label", "Gantt"); ws.cell(HR - 1, c0).font = font(9, True, EMER_D)
        start_ref = resolve(g["origin"], lay, lay.first, from_sheet=lay.name)
        for k in range(weeks):
            cc = ws.cell(HR, c0 + k); cc.value = f"={start_ref}+{7*k}"; cc.number_format = "dd mmm"
            cc.font = font(7, True, "FFFFFF"); cc.fill = fill(DARK); cc.alignment = Alignment(horizontal="center", vertical="center", text_rotation=90)
            ws.column_dimensions[L(c0 + k)].width = 3.1
            for r in range(lay.first, lay.last + 1): ws.cell(r, c0 + k).border = Border(left=Side(style="hair", color="E5E7EB"), bottom=Side(style="hair", color="E5E7EB"))
        rng = f"{L(c0)}{lay.first}:{L(c0+weeks-1)}{lay.last}"; h0 = f"{L(c0)}${HR}"
        sc = f"${s_l}{lay.first}"; ec = f"${e_l}{lay.first}"
        done = g.get("done_col");
        if done:
            dl = lay.by[done]["letter"]
            ws.conditional_formatting.add(rng, Rule(type="expression", dxf=DifferentialStyle(fill=fill("059669")), formula=[f'AND(ISNUMBER({sc}),{sc}<={h0}+6,{ec}>={h0},${dl}{lay.first}>=1)'], stopIfTrue=True))
        ws.conditional_formatting.add(rng, Rule(type="expression", dxf=DifferentialStyle(fill=fill("34D399")), formula=[f'AND(ISNUMBER({sc}),{sc}<={h0}+6,{ec}>={h0})'], stopIfTrue=True))
        ws.conditional_formatting.add(rng, Rule(type="expression", dxf=DifferentialStyle(fill=fill("FDE68A")), formula=[f'AND({h0}<=TODAY(),{h0}+6>=TODAY())']))
    ws.freeze_panes = ws.cell(FIRST, min(3, ncols) if sh.get("freeze_cols", 2) else 1)
    ws.page_setup.orientation = "landscape"; ws.page_setup.paperSize = 9
    ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0; ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.oddFooter.left.text = "TUWAIQ  |  From Ideas to Excel. Instantly."; ws.oddFooter.right.text = "&P / &N"


def _dv(ws, rng, d):
    k = d["kind"]
    if k == "list":
        f = '"' + ",".join(str(o).replace('"', "") for o in d["opts"]) + '"'
        if len(f) > 250: return
        v = DataValidation(type="list", formula1=f, allow_blank=True)
    elif k == "listref": v = DataValidation(type="list", formula1="=" + d["ref"], allow_blank=True)
    elif k == "date": v = DataValidation(type="date", operator="greaterThan", formula1="36526", allow_blank=True)
    elif k == "pct": v = DataValidation(type="decimal", operator="between", formula1="0", formula2="1", allow_blank=True)
    elif k == "num": v = DataValidation(type="whole" if d.get("whole") else "decimal", operator="greaterThanOrEqual", formula1="0", allow_blank=True)
    else: return
    v.showErrorMessage = True; v.errorTitle = "Invalid entry"; v.error = "Please enter a valid value." if k != "list" else "Pick a value from the list."
    ws.add_data_validation(v); v.add(rng)


# ------------------------------------------------------------------ dashboard
def _cp(sz, b=False, color=INK): return CharacterProperties(sz=sz, b=b, solidFill=color, latin=DFont(typeface="Arial"))


def _ctitle(text):
    cp = _cp(1100, True, "0B4F36")
    t = Title(tx=Text(rich=RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=cp), r=[RegularTextRun(rPr=cp, t=text)])])))
    t.overlay = False; return t


def _ax(ax):
    ax.txPr = RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=_cp(800, False, MUTED)), endParaRPr=_cp(800))])


def _dashboard(ws, wb, spec, sh, layouts, resolve, rtl, cur, all_names):
    ws.sheet_view.showGridLines = False; ws.sheet_view.rightToLeft = rtl; ws.sheet_properties.tabColor = EMER
    ws.sheet_view.zoomScale = 90
    for c in range(1, 16): ws.column_dimensions[L(c)].width = 14
    ws.column_dimensions["A"].width = 2
    _band(ws, sh.get("title", "Dashboard"), spec.get("title"), 15, rtl, all_names, sh["_name"])
    # KPI cards (each 2 columns wide, up to 6 per row)
    kp = sh.get("kpis", [])
    out = dict(name=sh["_name"], kpis=[], blocks={}, charts=[])
    r0 = 4
    for i, k in enumerate(kp):
        row = r0 + (i // 6) * 4; c1 = 2 + (i % 6) * 2
        for cc in (c1, c1 + 1):
            for rr in (row, row + 1): ws.cell(rr, cc).fill = fill("F3F7F5")
            ws.cell(row, cc).border = Border(top=Side(style="thick", color=k.get("color", EMER)))
        ws.merge_cells(start_row=row, start_column=c1, end_row=row, end_column=c1 + 1)
        ws.merge_cells(start_row=row + 1, start_column=c1, end_row=row + 1, end_column=c1 + 1)
        a, b = ws.cell(row, c1), ws.cell(row + 1, c1)
        a.value = k["label"]; a.font = font(8, True, MUTED); a.alignment = Alignment(horizontal="left", vertical="center", indent=1, wrap_text=True)
        b.value = "=" + resolve(k["f"], None, None, from_sheet=sh["_name"]); b.font = font(18, True, "0B4F36")
        b.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        b.number_format = FMT.get(k.get("type", "num"), k.get("fmt", "General")) or "General"
        if k.get("fmt"): b.number_format = k["fmt"]
        ws.row_dimensions[row].height = 20; ws.row_dimensions[row + 1].height = 32
        out["kpis"].append(dict(label=k["label"], addr=b.coordinate, type=k.get("type", "num"), fmt=k.get("fmt")))
    kpi_rows = ((len(kp) - 1) // 6 + 1) * 4 if kp else 0
    chart_top = r0 + kpi_rows + 1
    charts = sh.get("charts", [])
    nrows_charts = ((len(charts) + 1) // 2) * 17
    block_top = chart_top + nrows_charts + 2
    # blocks (data behind charts)
    ws.cell(block_top - 1, 2).value = sh.get("blocks_title", "Data behind the charts"); ws.cell(block_top - 1, 2).font = font(11, True, "0B4F36")
    r = block_top
    for blk in sh.get("blocks", []):
        n = len(blk["labels"])
        hdrs = [blk.get("label_h", "")] + [c["h"] for c in blk["cols"]]
        for j, h in enumerate(hdrs):
            cell = ws.cell(r, 2 + j, h); cell.font = font(9, True, "FFFFFF"); cell.fill = fill(SLATE if j else EMER_D)
            cell.alignment = Alignment(horizontal="center", wrap_text=True, vertical="center"); cell.border = BORDER
        ws.row_dimensions[r].height = 28
        for i, lab in enumerate(blk["labels"]):
            rr = r + 1 + i
            lc = ws.cell(rr, 2, lab); lc.font = font(10); lc.border = BORDER
            for j, c in enumerate(blk["cols"]):
                cell = ws.cell(rr, 3 + j)
                cell.value = "=" + resolve(c["f"], None, None, label_addr=f"$B{rr}", from_sheet=sh["_name"])
                cell.font = font(10); cell.border = BORDER; cell.number_format = FMT.get(c.get("type", "num"), "General") or "General"
                if c.get("fmt"): cell.number_format = c["fmt"]
        out["blocks"][blk["key"]] = dict(header_row=r, first=r + 1, last=r + n, ncols=len(blk["cols"]), headers=hdrs, types=["text"] + [c.get("type", "num") for c in blk["cols"]], title=blk.get("title"))
        r += n + 3
    # charts
    for i, ch in enumerate(charts):
        b = out["blocks"][ch["block"]]
        cats = Reference(ws, min_col=2, min_row=b["first"], max_row=b["last"])
        t = ch.get("type", "bar")
        if t == "doughnut" or t == "pie":
            obj = DoughnutChart() if t == "doughnut" else PieChart()
            if t == "doughnut": obj.holeSize = 58
            s = Series(Reference(ws, min_col=3 + ch.get("series", [0])[0], min_row=b["first"], max_row=b["last"]), title=ch.get("title", ""))
            for q in range(len(range(b["first"], b["last"] + 1))):
                pt = DataPoint(idx=q); pt.graphicalProperties.solidFill = PALETTE[q % len(PALETTE)]; pt.graphicalProperties.line.solidFill = "FFFFFF"; s.dPt.append(pt)
            s.dLbls = DataLabelList(); s.dLbls.showVal = True; s.dLbls.showPercent = False; s.dLbls.showCatName = False; s.dLbls.showSerName = False; s.dLbls.showLegendKey = False
            s.dLbls.txPr = RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=_cp(900, True, "FFFFFF")), endParaRPr=_cp(900))])
            obj.series.append(s); obj.set_categories(cats); legend = "r"
        else:
            obj = LineChart() if t == "line" else BarChart()
            if t != "line":
                obj.type = "bar" if t == "hbar" else "col"; obj.gapWidth = 60
                if ch.get("stacked"): obj.grouping = "stacked"; obj.overlap = 100
            for q, sidx in enumerate(ch.get("series", [0])):
                s = Series(Reference(ws, min_col=3 + sidx, min_row=b["header_row"], max_row=b["last"]), title_from_data=True)
                col = (ch.get("colors") or PALETTE)[q % len(PALETTE)]
                s.graphicalProperties.solidFill = col; s.graphicalProperties.line.solidFill = col
                if t == "line": s.smooth = False; s.graphicalProperties.line.width = 28000
                obj.series.append(s)
            obj.set_categories(cats)
            obj.x_axis.delete = False; obj.y_axis.delete = False
            obj.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E5ECE8"))
            if ch.get("fmt"): obj.y_axis.numFmt = NumFmt(formatCode=ch["fmt"], sourceLinked=False)
            _ax(obj.x_axis); _ax(obj.y_axis)
            if t == "hbar": obj.x_axis.scaling.orientation = "maxMin"
            legend = "b" if len(ch.get("series", [0])) > 1 else None
        obj.title = _ctitle(ch["title"]); obj.roundedCorners = False; obj.style = 10
        if legend and obj.legend is not None:
            obj.legend.position = legend; obj.legend.overlay = False
        elif legend is None: obj.legend = None
        obj.width, obj.height = 15.6, 8.2
        obj.graphical_properties = GraphicalProperties(solidFill="FFFFFF", ln=LineProperties(solidFill=LINE))
        col = 2 if i % 2 == 0 else 9
        ws.add_chart(obj, f"{L(col)}{chart_top + (i // 2) * 17}")
        out["charts"].append(dict(type=t, title=ch["title"], block=ch["block"], series=ch.get("series", [0])))
    ws.page_setup.orientation = "landscape"; ws.page_setup.paperSize = 9
    ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0; ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.freeze_panes = "A4"
    return out


# ------------------------------------------------------------------ guide sheet
def _guide(wb, spec, name, rtl, all_names):
    ws = wb.create_sheet(name); ws.sheet_view.showGridLines = False; ws.sheet_view.rightToLeft = rtl
    ws.sheet_properties.tabColor = "64748B"
    _band(ws, name, spec.get("title"), 6, rtl, all_names, name)
    ws.column_dimensions["A"].width = 3; ws.column_dimensions["B"].width = 26; ws.column_dimensions["C"].width = 96
    ar = rtl
    rows = [("ABOUT" if not ar else "عن الملف", None)]
    rows.append(("TUWAIQ" , ("Generated by TUWAIQ — From Ideas to Excel. Instantly." if not ar else "أُنشئ بواسطة طويق — من الفكرة إلى Excel. فوراً.")))
    rows.append(("Generated" if not ar else "تاريخ الإنشاء", today().strftime("%Y-%m-%d")))
    rows.append(("Source" if not ar else "المصدر", spec.get("source_note") or ""))
    rows.append(("HOW TO USE" if not ar else "طريقة الاستخدام", None))
    how = [("Yellow cells" if not ar else "الخلايا الصفراء", "Plan settings (dates, rates, targets). Change them and everything recalculates." if not ar else "إعدادات الخطة (تواريخ، نسب، أهداف). غيّرها وستُحدَّث كل الحسابات."),
           ("Green headers" if not ar else "الرؤوس الخضراء", "Input columns - type or pick from dropdowns." if not ar else "أعمدة الإدخال — اكتب أو اختر من القوائم."),
           ("Grey headers" if not ar else "الرؤوس الرمادية", "Calculated columns - formulas, do not overwrite." if not ar else "أعمدة محسوبة — معادلات، لا تكتب فوقها."),
           ("Spare rows" if not ar else "الصفوف الاحتياطية", "Blank rows at the bottom of each table already contain formulas - just fill them in." if not ar else "الصفوف الفارغة أسفل كل جدول تحتوي المعادلات مسبقاً — املأها مباشرة."),
           ("Dashboard" if not ar else "لوحة المعلومات", "Charts and KPIs update automatically from your data." if not ar else "الرسوم والمؤشرات تتحدث تلقائياً من بياناتك.")]
    rows += how
    if spec.get("notes"):
        rows.append(("NOTES & ASSUMPTIONS" if not ar else "ملاحظات وافتراضات", None))
        for i, n in enumerate(spec["notes"]): rows.append((str(i + 1), n))
    r = 4
    for a, b in rows:
        if b is None:
            for c in (2, 3): ws.cell(r, c).fill = fill(EMER_D)
            ws.cell(r, 2, a).font = font(10, True, "FFFFFF"); ws.row_dimensions[r].height = 20
        else:
            ws.cell(r, 2, a).font = font(10, True, "0B4F36"); x = ws.cell(r, 3, b); x.font = font(10)
            x.alignment = Alignment(wrap_text=True, vertical="top"); ws.cell(r, 2).alignment = Alignment(vertical="top", wrap_text=True)
            x.data_type = "s"
            ws.row_dimensions[r].height = max(18, 15 * (1 + len(str(b)) // 95))
        r += 1
