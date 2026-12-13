"""Generation pipeline: plan -> spec -> workbook -> verify (LibreOffice recalc, error scan) -> preview. Reports real stage completion."""
import os, json, time, copy, datetime as dt
from .planner import plan
from .templates import build_spec
from .builder import build_workbook
from .recalc import recalc_copy, scan
from .preview import build_preview

STAGES = ["analyze", "structure", "formulas", "dashboard", "verify", "package"]


def run(job, req, data_dir, spec_override=None, progress=lambda s, ms=None: None):
    t0 = time.time()
    fid = job["file_id"]; d = os.path.join(data_dir, "files"); os.makedirs(d, exist_ok=True)
    final = os.path.join(d, fid + ".xlsx"); xlsx = os.path.join(d, fid + "_new.xlsx")
    stage_t = {}

    def mark(s):
        stage_t[s] = round(time.time() - t0, 2); progress(s, stage_t[s])

    if spec_override is None:
        pl = plan(req["prompt"], req["lang"], req.get("template"), req.get("mode", "template"))
        p = pl["params"]; p["detail"] = req.get("detail", "standard"); p["start"] = dt.date.today()
        mark("analyze")
        spec = build_spec(pl["template"], p)
        mark("structure")
        meta = dict(template=pl["template"], engine=pl["engine"], matched=pl["matched"], params={k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in p.items() if k != "tasks"})
    else:
        spec = spec_override["spec"]; meta = spec_override["meta"]
        mark("analyze"); mark("structure")
    try:
        return _finish(spec, meta, xlsx, final, data_dir, mark, t0)
    finally:
        if os.path.exists(xlsx): os.remove(xlsx)


def _finish(spec, meta, xlsx, final, data_dir, mark, t0):
    layout = build_workbook(spec, xlsx)
    mark("formulas")
    n_ch = len((layout.get("dashboard") or {}).get("charts", []))
    mark("dashboard")
    rc = recalc_copy(xlsx, os.path.join(data_dir, "rc"))
    sc = scan(rc, xlsx)
    if sc["errors"]:
        raise RuntimeError("Verification failed: %d formula errors (e.g. %s)" % (len(sc["errors"]), sc["errors"][0]))
    mark("verify")
    pv = build_preview(rc, layout, spec)
    os.replace(xlsx, final)
    mark("package")
    stats = dict(formulas=sc["formulas"], sheets=len(sc["sheets"]), charts=n_ch, seconds=round(time.time() - t0, 2), size=os.path.getsize(final), sheet_names=sc["sheets"])
    return dict(spec=spec, layout=layout, preview=pv, stats=stats, meta=meta, xlsx=final)
