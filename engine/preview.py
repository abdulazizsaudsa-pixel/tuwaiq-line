import datetime as dt
from openpyxl import load_workbook


def _val(v):
    if isinstance(v, (dt.datetime, dt.date)): return (v.date() if isinstance(v, dt.datetime) else v).isoformat()
    if isinstance(v, float): return round(v, 4)
    return v


def build_preview(recalced, layout, spec, max_rows=60):
    wb = load_workbook(recalced, data_only=True)
    out = dict(title=spec["title"], lang=spec["lang"], currency=spec.get("currency", "SAR"), sheets=[])
    d = layout.get("dashboard")
    for sh in spec["sheets"]:
        if sh["type"] == "dashboard" and d:
            ws = wb[d["name"]]
            kp = [dict(label=k["label"], value=_val(ws[k["addr"]].value), type=k["type"]) for k in d["kpis"]]
            charts = []
            for c in d["charts"]:
                b = d["blocks"][c["block"]]
                labels = [_val(ws.cell(r, 2).value) for r in range(b["first"], b["last"] + 1)]
                series = [dict(name=b["headers"][1 + s], type=b["types"][1 + s], values=[_val(ws.cell(r, 3 + s).value) for r in range(b["first"], b["last"] + 1)]) for s in c["series"]]
                charts.append(dict(type=c["type"], title=c["title"], labels=[str(x) for x in labels], series=series))
            out["sheets"].append(dict(id=sh["id"], name=d["name"], kind="dashboard", kpis=kp, charts=charts))
        elif sh["type"] == "table":
            lay = layout["tables"][sh["id"]]; ws = wb[lay["name"]]
            cols = [dict(key=c["key"], header=c["header"], type=c["type"], input=c["input"], w=c["w"]) for c in lay["cols"]]
            rows = []
            for r in range(lay["first"], lay["last"] + 1):
                vals = [_val(ws.cell(r, i + 1).value) for i in range(len(cols))]
                if all(v in (None, "") for v in vals): continue
                rows.append(vals)
                if len(rows) >= max_rows: break
            params = [dict(key=k, label=p["label"], type=p["type"], value=_val(ws[p["addr"]].value)) for k, p in lay["params"].items()]
            g = sh.get("gantt")
            out["sheets"].append(dict(id=sh["id"], name=lay["name"], kind="table", title=sh.get("title"), cols=cols, rows=rows, params=params,
                                      gantt=dict(start=g["start"], end=g["end"], done=g.get("done_col")) if g else None))
    return out
