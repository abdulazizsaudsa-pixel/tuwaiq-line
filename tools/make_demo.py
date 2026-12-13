import sys, os, json, base64, tempfile, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.templates import TEMPLATE_IDS, META, build_spec
from engine.builder import build_workbook
from engine.recalc import recalc_copy, scan
from engine.preview import build_preview
from engine.planner import KW, STRONG
tmp = tempfile.mkdtemp(); D = {}
for t in TEMPLATE_IDS:
    for lang in ("en", "ar"):
        for det in ("basic", "standard", "advanced"):
            title = META[t][lang][0]
            spec = build_spec(t, dict(lang=lang, title=title, currency="SAR", detail=det, start=dt.date.today()))
            f = f"{tmp}/{t}_{lang}_{det}.xlsx"; lay = build_workbook(spec, f); rc = recalc_copy(f, tmp + "/rc"); sc = scan(rc, f)
            assert not sc["errors"], (t, lang, det, sc["errors"][:3])
            pv = build_preview(rc, lay, spec)
            stats = dict(formulas=sc["formulas"], sheets=len(sc["sheets"]), charts=len((lay.get("dashboard") or {}).get("charts", [])), seconds=0.4, size=os.path.getsize(f), sheet_names=sc["sheets"])
            D[f"{t}|{lang}|{det}"] = dict(preview=pv, stats=stats, b64=base64.b64encode(open(f, "rb").read()).decode())
meta = {t: {"en": META[t]["en"], "ar": META[t]["ar"], "cat": META[t]["cat"]} for t in TEMPLATE_IDS}
open("/home/claude/web/demo_data.js", "w").write("window.DEMO=" + json.dumps(dict(data=D, meta=meta, ids=TEMPLATE_IDS, kw=KW, strong=STRONG), ensure_ascii=False) + ";")
print(os.path.getsize("/home/claude/web/demo_data.js"))
