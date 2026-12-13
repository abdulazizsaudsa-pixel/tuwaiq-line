import sys, os, json, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.templates import TEMPLATE_IDS, build_spec
from engine.builder import build_workbook
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
for lang in ("en", "ar"):
    for t in TEMPLATE_IDS:
        for det in ("basic","standard","advanced"):
            spec = build_spec(t, dict(lang=lang, title=f"{t} test", currency="SAR", detail=det, start=dt.date.today()))
            build_workbook(spec, f"{out}/{t}_{lang}_{det}.xlsx")
print("ok")
