"""TUWAIQ server: static SPA + JSON API. Real XLSX generation, anonymous per-browser identity (no accounts)."""
import os, re, json, sqlite3, threading, time, uuid, datetime as dt, copy, secrets
from flask import Flask, request, jsonify, send_file, send_from_directory, make_response, abort
from engine import pipeline
from engine.planner import ai_enabled
from engine.templates import TEMPLATE_IDS, META, build_spec
from engine.builder import build_workbook, to_date

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("TUWAIQ_DATA", os.path.join(ROOT, "data"))
os.makedirs(os.path.join(DATA, "files"), exist_ok=True)
DB = os.path.join(DATA, "tuwaiq.db")
LIMIT = int(os.environ.get("TUWAIQ_MONTHLY_LIMIT", "30"))
app = Flask(__name__, static_folder=os.path.join(ROOT, "static"), static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 1_000_000
JOBS = {}; JLOCK = threading.Lock()


def db():
    c = sqlite3.connect(DB, timeout=20); c.row_factory = sqlite3.Row; return c


def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, uid TEXT, title TEXT, template TEXT, lang TEXT, detail TEXT, prompt TEXT, engine TEXT,
            saved INTEGER DEFAULT 0, created TEXT, updated TEXT, spec TEXT, layout TEXT, preview TEXT, stats TEXT, meta TEXT, version INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS gens(id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT, month TEXT, project_id TEXT, created TEXT);
        CREATE TABLE IF NOT EXISTS favs(uid TEXT, template TEXT, PRIMARY KEY(uid, template));
        """)
    # drop unsaved results older than 24h
    cut = (dt.datetime.utcnow() - dt.timedelta(hours=24)).isoformat()
    with db() as c:
        for r in c.execute("SELECT id FROM projects WHERE saved=0 AND created<?", (cut,)).fetchall():
            try: os.remove(os.path.join(DATA, "files", r["id"] + ".xlsx"))
            except OSError: pass
        c.execute("DELETE FROM projects WHERE saved=0 AND created<?", (cut,))


init()


def uid_of(resp_holder):
    u = request.cookies.get("tuwaiq_uid")
    if not u or not re.fullmatch(r"[0-9a-f]{32}", u):
        u = secrets.token_hex(16); resp_holder["set"] = u
    return u


def jsonr(obj, status=200):
    holder = {}
    return obj, status, holder


def api(fn):
    def wrapper(*a, **k):
        holder = {}
        u = uid_of(holder)
        try:
            res = fn(u, *a, **k)
        except KeyError as e:
            res = (dict(error="not_found"), 404)
        if isinstance(res, tuple): body, status = res[0], res[1]
        else: body, status = res, 200
        r = make_response(jsonify(body), status) if isinstance(body, (dict, list)) else body
        if "set" in holder: r.set_cookie("tuwaiq_uid", holder["set"], max_age=3600 * 24 * 365, httponly=True, samesite="Lax")
        r.headers["Cache-Control"] = "no-store"
        return r
    wrapper.__name__ = fn.__name__
    return wrapper


def month(): return dt.datetime.utcnow().strftime("%Y-%m")


def used(u):
    with db() as c: return c.execute("SELECT COUNT(*) n FROM gens WHERE uid=? AND month=?", (u, month())).fetchone()["n"]


# ---------------------------------------------------------------- pages
@app.get("/")
def index(): return send_from_directory(os.path.join(ROOT, "static"), "index.html")


@app.get("/api/health")
def health(): return dict(ok=True, ai=ai_enabled())


@app.get("/api/config")
@api
def config(u):
    return dict(ai_enabled=ai_enabled(), monthly_limit=LIMIT, used=used(u),
                templates=[dict(id=t, en=dict(name=META[t]["en"][0], desc=META[t]["en"][1]), ar=dict(name=META[t]["ar"][0], desc=META[t]["ar"][1]), cat=META[t]["cat"]) for t in TEMPLATE_IDS])


# ---------------------------------------------------------------- generation
def valid_req(j):
    prompt = str(j.get("prompt", "")).strip()
    if len(prompt) < 3: return None, "prompt_too_short"
    if len(prompt) > 2000: return None, "prompt_too_long"
    lang = j.get("lang") if j.get("lang") in ("ar", "en") else "en"
    detail = j.get("detail") if j.get("detail") in ("basic", "standard", "advanced") else "standard"
    tpl = j.get("template") if j.get("template") in TEMPLATE_IDS else None
    mode = "ai" if j.get("mode") == "ai" else "template"
    if mode == "ai" and not ai_enabled(): return None, "ai_not_configured"
    return dict(prompt=prompt, lang=lang, detail=detail, template=tpl, mode=mode), None


def save_result(u, job, req, res, prev_id=None):
    pid = job["file_id"]; now = dt.datetime.utcnow().isoformat()
    with db() as c:
        c.execute("INSERT OR REPLACE INTO projects(id,uid,title,template,lang,detail,prompt,engine,saved,created,updated,spec,layout,preview,stats,meta,version) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (pid, u, res["spec"]["title"], res["meta"]["template"], req["lang"], req["detail"], req["prompt"], res["meta"]["engine"], int(job.get("saved", 0)), job.get("created", now), now,
                   json.dumps(res["spec"], ensure_ascii=False), json.dumps(res["layout"], ensure_ascii=False), json.dumps(res["preview"], ensure_ascii=False),
                   json.dumps(res["stats"]), json.dumps(res["meta"], ensure_ascii=False), job.get("version", 1)))
        if not job.get("no_count"): c.execute("INSERT INTO gens(uid,month,project_id,created) VALUES(?,?,?,?)", (u, month(), pid, now))


def run_job(jid, u, req, override=None):
    job = JOBS[jid]

    def prog(stage, t): job["stages"][stage] = dict(done=True, t=t)
    try:
        job["status"] = "running"
        res = pipeline.run(job, req, DATA, spec_override=override, progress=prog)
        save_result(u, job, req, res)
        job["status"] = "done"; job["project_id"] = job["file_id"]; job["stats"] = res["stats"]
    except Exception as e:
        job["status"] = "error"; job["error"] = str(e)[:300]


@app.post("/api/generate")
@api
def generate(u):
    j = request.get_json(silent=True) or {}
    req, err = valid_req(j)
    if err: return dict(error=err), 400
    if used(u) >= LIMIT: return dict(error="limit_reached", limit=LIMIT), 429
    with JLOCK:
        if sum(1 for x in JOBS.values() if x["status"] in ("queued", "running") and x["uid"] == u) >= 2: return dict(error="too_many_jobs"), 429
        jid = uuid.uuid4().hex
        JOBS[jid] = dict(id=jid, uid=u, status="queued", stages={}, file_id=uuid.uuid4().hex, created=dt.datetime.utcnow().isoformat(), ts=time.time())
        for k in [k for k, v in JOBS.items() if time.time() - v["ts"] > 3600]: JOBS.pop(k, None)
    threading.Thread(target=run_job, args=(jid, u, req), daemon=True).start()
    return dict(job=jid, stages=pipeline.STAGES)


@app.get("/api/jobs/<jid>")
@api
def job(u, jid):
    j = JOBS.get(jid)
    if not j or j["uid"] != u: return dict(error="not_found"), 404
    return dict(status=j["status"], stages=j["stages"], error=j.get("error"), project_id=j.get("project_id"), stats=j.get("stats"))


# ---------------------------------------------------------------- projects
def row_meta(r):
    return dict(id=r["id"], title=r["title"], template=r["template"], lang=r["lang"], detail=r["detail"], engine=r["engine"], saved=bool(r["saved"]), created=r["created"], updated=r["updated"],
                stats=json.loads(r["stats"]), version=r["version"], prompt=r["prompt"])


def get_project(u, pid):
    if not re.fullmatch(r"[0-9a-f]{32}", pid): abort(404)
    with db() as c: r = c.execute("SELECT * FROM projects WHERE id=? AND uid=?", (pid, u)).fetchone()
    if not r: abort(404)
    return r


@app.get("/api/projects")
@api
def projects(u):
    with db() as c: rows = c.execute("SELECT * FROM projects WHERE uid=? AND saved=1 ORDER BY updated DESC", (u,)).fetchall()
        # noqa
    with db() as c:
        favs = [r["template"] for r in c.execute("SELECT template FROM favs WHERE uid=?", (u,))]
        per = c.execute("SELECT month, COUNT(*) n FROM gens WHERE uid=? GROUP BY month ORDER BY month DESC LIMIT 6", (u,)).fetchall()
    return dict(projects=[row_meta(r) for r in rows], favorites=favs, usage=dict(used=used(u), limit=LIMIT, history=[dict(month=x["month"], n=x["n"]) for x in per]),
                files=sum(1 for r in rows))


@app.get("/api/projects/<pid>")
@api
def project(u, pid):
    r = get_project(u, pid)
    return dict(project=row_meta(r), preview=json.loads(r["preview"]), meta=json.loads(r["meta"]))


@app.post("/api/projects/<pid>/save")
@api
def save(u, pid):
    get_project(u, pid)
    with db() as c: c.execute("UPDATE projects SET saved=1, updated=? WHERE id=?", (dt.datetime.utcnow().isoformat(), pid))
    return dict(ok=True)


@app.delete("/api/projects/<pid>")
@api
def delete(u, pid):
    get_project(u, pid)
    with db() as c: c.execute("DELETE FROM projects WHERE id=?", (pid,))
    try: os.remove(os.path.join(DATA, "files", pid + ".xlsx"))
    except OSError: pass
    return dict(ok=True)


@app.get("/api/projects/<pid>/download")
def download(pid):
    u = request.cookies.get("tuwaiq_uid", "")
    r = get_project(u, pid)
    path = os.path.join(DATA, "files", pid + ".xlsx")
    if not os.path.exists(path): abort(404)
    name = re.sub(r"[^\w؀-ۿ .-]", "", r["title"]).strip()[:60] or "TUWAIQ plan"
    resp = send_file(path, as_attachment=True, download_name=f"TUWAIQ - {name}.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.post("/api/favorites/<tid>")
@api
def fav(u, tid):
    if tid not in TEMPLATE_IDS: return dict(error="unknown_template"), 400
    with db() as c:
        if c.execute("SELECT 1 FROM favs WHERE uid=? AND template=?", (u, tid)).fetchone():
            c.execute("DELETE FROM favs WHERE uid=? AND template=?", (u, tid)); on = False
        else: c.execute("INSERT INTO favs VALUES(?,?)", (u, tid)); on = True
    return dict(favorite=on)


# ---------------------------------------------------------------- template previews (built + recalculated for real, cached)
@app.get("/api/templates/<tid>/preview")
@api
def tpl_preview(u, tid):
    lang = "ar" if request.args.get("lang") == "ar" else "en"
    if tid not in TEMPLATE_IDS: return dict(error="unknown_template"), 404
    cache = os.path.join(DATA, "tpl_cache"); os.makedirs(cache, exist_ok=True)
    f = os.path.join(cache, f"{tid}_{lang}.json")
    if os.path.exists(f): return json.load(open(f, encoding="utf-8"))
    from engine.recalc import recalc_copy, scan
    from engine.preview import build_preview
    p = dict(lang=lang, title=META[tid][lang][0], currency="SAR", detail="standard", start=dt.date.today())
    spec = build_spec(tid, p); x = os.path.join(cache, f"{tid}_{lang}.xlsx")
    lay = build_workbook(spec, x); rc = recalc_copy(x, os.path.join(cache, "rc")); sc = scan(rc, x)
    if sc["errors"]: return dict(error="template_verification_failed"), 500
    out = dict(preview=build_preview(rc, lay, spec), stats=dict(formulas=sc["formulas"], sheets=len(sc["sheets"])))
    json.dump(out, open(f, "w", encoding="utf-8"), ensure_ascii=False)
    return out


# ---------------------------------------------------------------- Edit Plan (input cells only; formulas stay)
@app.get("/api/projects/<pid>/grid")
@api
def grid(u, pid):
    r = get_project(u, pid); spec = json.loads(r["spec"]); lay = json.loads(r["layout"])
    out = []
    for sh in spec["sheets"]:
        if sh["type"] != "table": continue
        L = lay["tables"][sh["id"]]
        cols = [dict(key=c["key"], header=c["header"], type=c["type"], opts=c.get("opts"), w=c["w"]) for c in L["cols"] if c["input"]]
        out.append(dict(id=sh["id"], name=L["name"], cols=cols, rows=sh.get("rows", []), params=[dict(key=p["key"], label=p["label"], type=p.get("type", "num"), value=p.get("value")) for p in sh.get("params", [])],
                        max_rows=L["last"] - L["first"] + 1))
    return dict(title=spec["title"], sheets=out)


def clean_cell(v, t):
    if v is None or v == "": return None
    if t == "date":
        d = to_date(v); return d.isoformat() if d else None
    if t in ("num", "dec", "money", "pct", "int", "mult"):
        try: x = float(v)
        except (TypeError, ValueError): return None
        if abs(x) > 1e12: return None
        return x
    return str(v)[:200]


@app.put("/api/projects/<pid>/grid")
@api
def put_grid(u, pid):
    r = get_project(u, pid); spec = json.loads(r["spec"]); lay = json.loads(r["layout"])
    body = request.get_json(silent=True) or {}
    by = {s["id"]: s for s in body.get("sheets", []) if isinstance(s, dict)}
    for sh in spec["sheets"]:
        if sh["type"] != "table" or sh["id"] not in by: continue
        L = lay["tables"][sh["id"]]; src = by[sh["id"]]
        types = {c["key"]: c["type"] for c in L["cols"] if c["input"]}
        cap = L["last"] - L["first"] + 1
        rows = []
        for row in (src.get("rows") or [])[:cap]:
            if not isinstance(row, dict): continue
            nr = {k: clean_cell(row.get(k), t) for k, t in types.items()}
            if any(v is not None for v in nr.values()): rows.append({k: v for k, v in nr.items() if v is not None})
        sh["rows"] = rows
        sh["spare"] = max(5, cap - len(rows)) if len(rows) < cap else 5
        pv = {p["key"]: p for p in sh.get("params", [])}
        for p in src.get("params", []) or []:
            if p.get("key") in pv:
                v = clean_cell(p.get("value"), pv[p["key"]].get("type", "num"))
                if v is not None: pv[p["key"]]["value"] = v
        # keep layout size stable: recompute spare so total rows == previous capacity (min 5 spare)
        sh["spare"] = max(5, cap - len(rows))
    if "title" in body and isinstance(body["title"], str) and body["title"].strip(): spec["title"] = body["title"].strip()[:80]
    meta = json.loads(r["meta"]); req = dict(prompt=r["prompt"], lang=r["lang"], detail=r["detail"])
    jid = uuid.uuid4().hex
    JOBS[jid] = dict(id=jid, uid=u, status="queued", stages={}, file_id=pid, created=r["created"], saved=r["saved"], version=r["version"] + 1, no_count=True, ts=time.time())
    def go():
        job = JOBS[jid]
        try:
            job["status"] = "running"
            res = pipeline.run(job, req, DATA, spec_override=dict(spec=spec, meta=meta), progress=lambda s, t: job["stages"].__setitem__(s, dict(done=True, t=t)))
            save_result(u, job, req, res); job["status"] = "done"; job["project_id"] = pid; job["stats"] = res["stats"]
        except Exception as e:
            job["status"] = "error"; job["error"] = str(e)[:300]
    threading.Thread(target=go, daemon=True).start()
    return dict(job=jid, stages=pipeline.STAGES)


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8080")), threaded=True)
