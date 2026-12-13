"""Run: python3 -W ignore tests/test_all.py   (needs soffice). Exits non-zero on failure."""
import os, sys, json, time, tempfile, zipfile, datetime as dt, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["TUWAIQ_DATA"] = tempfile.mkdtemp(prefix="tq_test_"); os.environ["TUWAIQ_MONTHLY_LIMIT"] = "6"
os.environ.pop("ANTHROPIC_API_KEY", None)
from engine.templates import TEMPLATE_IDS, build_spec
from engine.builder import build_workbook
from engine.recalc import recalc_copy, scan
from engine.planner import validate_ai, plan, detect_template
import app as A
from openpyxl import load_workbook
fails = []
def ok(c, m):
    print(("PASS " if c else "FAIL ") + m, flush=True)
    if not c: fails.append(m)
tmp = tempfile.mkdtemp()
# 1. every template x lang x detail: builds, recalcs with 0 errors, tables consistent
n = 0
for t in TEMPLATE_IDS:
    for lang in ("en", "ar"):
        for det in ("basic", "standard", "advanced"):
            f = f"{tmp}/{t}_{lang}_{det}.xlsx"
            spec = build_spec(t, dict(lang=lang, title="T", currency="SAR", detail=det, start=dt.date.today(), budget=250000 if t in ("wedding","construction","finance") else None))
            build_workbook(spec, f); sc = scan(recalc_copy(f, tmp + "/rc"), f); n += 1
            if sc["errors"] or sc["formulas"] < 50: ok(False, f"{t}/{lang}/{det}: {sc['formulas']} formulas, errors {sc['errors'][:3]}")
            wb = load_workbook(f)
            for ws in wb.worksheets:
                for tb in ws.tables.values():
                    hdr = [ws.cell(tb.ref and ws[tb.ref.split(':')[0]].row, c.column).value for c in ws[tb.ref][0]]
                    if hdr != [c.name for c in tb.tableColumns]: ok(False, f"table header mismatch {t} {ws.title}")
ok(not fails, f"{n} workbooks: 0 formula errors, table headers consistent")
# 2. planner
ok(plan("ميزانية زفاف 150 ضيف بميزانية 200 ألف ريال", "ar")["template"] == "wedding", "planner: Arabic wedding")
p = plan("Construction plan for a villa, budget 3.5 million SAR", "en")
ok(p["template"] == "construction" and p["params"]["budget"] == 3.5e6, "planner: construction + budget parse")
ok(plan("zzz", "en")["matched"] is False, "planner: unmatched flagged")
bad = validate_ai(dict(template="project", title="x\x00y" * 50, budget=-5, months=999, tasks=[dict(name="=cmd|' /C calc'!A0", days=9999)] * 40, currency="DROP"))
ok(len(bad["title"]) <= 70 and "budget" not in bad and "months" not in bad and len(bad["tasks"]) == 14 and bad["tasks"][0]["days"] == 60 and "currency" not in bad, "validate_ai: caps + drops bad values")
try: validate_ai(dict(template="../../etc")); ok(False, "validate_ai rejects unknown template")
except RuntimeError: ok(True, "validate_ai rejects unknown template")
# AI task list -> real sheet, text stays text
sp = build_spec("project", dict(lang="en", title="t", currency="SAR", detail="standard", start=dt.date.today(), tasks=bad["tasks"]))
f = tmp + "/ai.xlsx"; build_workbook(sp, f); c = load_workbook(f)["Tasks"]["B7"]
ok(c.data_type == "s" and c.value.startswith("="), "formula-injection text stored as string")
# 3. API
cl = A.app.test_client()
def wait(j):
    for _ in range(200):
        r = cl.get("/api/jobs/" + j).get_json()
        if r["status"] in ("done", "error"): return r
        time.sleep(.2)
ok(cl.post("/api/generate", json={"prompt": "a"}).status_code == 400, "api: short prompt rejected")
ok(cl.post("/api/generate", json={"prompt": "x" * 2001}).status_code == 400, "api: long prompt rejected")
ok(cl.post("/api/generate", json={"prompt": "project tracker", "mode": "ai"}).get_json()["error"] == "ai_not_configured", "api: AI mode refused without key (no silent fallback)")
r = cl.post("/api/generate", json={"prompt": "Inventory for my warehouse", "lang": "en"}); ok(r.status_code == 200, "api: generate accepted")
j = wait(r.get_json()["job"]); ok(j["status"] == "done" and j["stats"]["formulas"] > 50, f"api: job done ({j.get('stats')})")
pid = j["project_id"]
d = cl.get(f"/api/projects/{pid}/download"); ok(d.status_code == 200 and d.data[:2] == b"PK" and "spreadsheetml" in d.mimetype, "api: download is a real xlsx (zip magic + mimetype)")
open(tmp + "/dl.xlsx", "wb").write(d.data); ok(len(load_workbook(tmp + "/dl.xlsx").sheetnames) >= 3, "download opens with openpyxl")
with zipfile.ZipFile(tmp + "/dl.xlsx") as z: ok(z.testzip() is None and any(n.startswith("xl/charts/") for n in z.namelist()), "xlsx zip intact and contains native charts")
other = A.app.test_client(); ok(other.get(f"/api/projects/{pid}").status_code == 404 and other.get(f"/api/projects/{pid}/download").status_code == 404, "api: other browser cannot read/download")
ok(cl.get("/api/projects").get_json()["projects"] == [], "api: unsaved result not listed")
cl.post(f"/api/projects/{pid}/save"); ok(len(cl.get("/api/projects").get_json()["projects"]) == 1, "api: save lists project")
# edit plan
g = cl.get(f"/api/projects/{pid}/grid").get_json(); sh = g["sheets"][0]; sh["rows"][0]["name"] = "Edited =1+1"; sh["rows"].append(dict(sku="SKU-NEW", name="New item", cat=sh["rows"][0]["cat"], cost=2, reo=1, open=5))
j = wait(cl.put(f"/api/projects/{pid}/grid", json=dict(sheets=[dict(id=sh["id"], rows=sh["rows"], params=[])])).get_json()["job"]); ok(j["status"] == "done", "api: edit-plan rebuild done")
open(tmp + "/e.xlsx", "wb").write(cl.get(f"/api/projects/{pid}/download").data); ws = load_workbook(tmp + "/e.xlsx")["Items"]
ok(any(ws.cell(r, 1).value == "SKU-NEW" for r in range(7, 40)), "edit-plan: new row in downloaded file")
ok(cl.get("/api/config").get_json()["used"] == 1, "usage: edit rebuild doesn't consume quota")
# limit
codes = []
for i in range(7):
    rr = cl.post("/api/generate", json={"prompt": "wedding budget 100 guests"}); codes.append(rr.status_code)
    if rr.status_code == 200: wait(rr.get_json()["job"])
ok(codes[-1] == 429 and codes.count(200) == 5, f"limit: 6/month enforced ({codes})")
ok(cl.delete(f"/api/projects/{pid}").status_code == 200 and cl.get(f"/api/projects/{pid}").status_code == 404, "api: delete")
ok(cl.post("/api/favorites/nope").status_code == 400 and cl.post("/api/favorites/hr").get_json()["favorite"] is True, "api: favorites")
tp = cl.get("/api/templates/hr/preview?lang=ar").get_json(); ok(tp["stats"]["formulas"] > 50 and tp["preview"]["sheets"][0]["kind"] == "dashboard", "api: template preview built from real file")
print("\nFAILED:" , fails) if fails else print("\nALL PASSED")
sys.exit(1 if fails else 0)
