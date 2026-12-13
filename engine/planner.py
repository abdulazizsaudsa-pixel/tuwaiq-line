"""Turns a free-text request into (template, params). Two engines:
  - 'template': deterministic keyword + number extraction (always available, no network)
  - 'ai': Claude picks the template and parameters; output is strictly validated. Only when ANTHROPIC_API_KEY is set.
"""
import os, re, json, urllib.request, urllib.error, datetime as dt
from .templates import TEMPLATE_IDS, META

KW = {
    "project": "project task tracker gantt milestone sprint roadmap launch deliverable مشروع مهام مهمة تتبع جدول زمني خطة عمل إطلاق مراحل تنفيذ",
    "finance": "department budget quarterly forecast variance expense plan annual finance ميزانية قسم ربع سنوية مصروفات مالية سنوية انحراف",
    "construction": "construction building boq contractor concrete villa tower site civil إنشاء بناء مقاول فيلا خرسانة موقع مباني كميات",
    "business": "business model revenue growth startup financial model profit margin break-even payback forecast نموذج مالي إيرادات نمو ربح شركة ناشئة أرباح استرداد",
    "personal": "personal monthly budget salary savings household expenses family income شخصية شهرية راتب ادخار مصروفات منزل دخل",
    "hr": "employee schedule shift roster staff rota workforce overtime موظفين ورديات جدول دوام عمال مناوبات نوبات",
    "wedding": "wedding marriage bride groom guests reception engagement زفاف عرس عروس عريس حفل خطوبة ضيوف قاعة",
    "inventory": "inventory stock warehouse sku reorder supplies items مخزون مستودع أصناف بضاعة جرد طلب",
}
CUR = [("SAR", r"sar|ريال|﷼|sr\b"), ("USD", r"usd|\$|dollar|دولار"), ("AED", r"aed|درهم"), ("EGP", r"egp|جنيه"), ("EUR", r"eur|€|euro|يورو"), ("KWD", r"kwd|دينار")]
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٬٫", "0123456789,.")


def norm(t): return t.translate(AR_DIGITS)


STRONG = {"project": "project tracker مشروع مهام gantt", "finance": "department department's quarterly قسم الأقسام ربع", "construction": "construction boq villa فيلا إنشاء إنشائية بناء مقاول مباني",
          "business": "business financial startup نموذج مالي شركة ناشئة revenue إيرادات", "personal": "personal شخصية شخصي salary راتب household", "hr": "employee shift roster موظفين موظف ورديات مناوبات staff schedule",
          "wedding": "wedding زفاف عرس عروس عريس خطوبة", "inventory": "inventory stock مخزون مستودع sku"}


def detect_template(text):
    t = norm(text).lower(); best, score = "project", 0
    for k, words in KW.items():
        sc = sum(2 if w in t else 0 for w in words.split()) + sum(6 if w in t else 0 for w in STRONG[k].split())
        if sc > score: best, score = k, sc
    return best, score


def _num(s):
    s = s.replace(",", "")
    try: return float(s)
    except ValueError: return None


def extract(text):
    t = norm(text).lower(); out = {}
    mult = r"(k|m|million|thousand|مليون|ألف|الف)?"
    m = re.search(r"(\d[\d,]*\.?\d*)\s*" + mult + r"\s*(?:sar|usd|aed|egp|eur|ريال|دولار|درهم|جنيه|يورو|\$|€)", t) or \
        re.search(r"(?:budget|ميزانية|بميزانية|تكلفة|cost|income|راتب|salary|revenue|إيراد)\D{0,14}?(\d[\d,]*\.?\d*)(?!\s*(?:guests?|ضيف|ضيوف|months?|شهر|employees?|staff|موظف))\s*" + mult, t)
    if m:
        v = _num(m.group(1)); u = (m.group(2) or "")
        if v is not None:
            if u in ("k", "thousand", "ألف", "الف"): v *= 1_000
            elif u in ("m", "million", "مليون"): v *= 1_000_000
            if 0 < v < 1e11: out["budget"] = v
    m = re.search(r"(\d{1,3})\s*(?:months?|شهر|أشهر|اشهر|شهراً)", t)
    if m: out["months"] = int(m.group(1))
    m = re.search(r"(\d{1,4})\s*(?:guests?|ضيف|ضيوف|مدعو)", t)
    if m: out["guests"] = int(m.group(1))
    m = re.search(r"(\d{1,3})\s*(?:employees?|staff|people|workers|موظف|موظفين|عامل|عمال)", t)
    if m: out["people"] = int(m.group(1))
    for c, rx in CUR:
        if re.search(rx, t): out["currency"] = c; break
    return out


def make_title(text, tid, lang):
    first = re.split(r"[\n،!؟?]|\.\s", text.strip())[0].strip()
    first = re.sub(r"\s+", " ", first)
    if 4 <= len(first) <= 70: return first
    return META[tid][lang][0]


def ai_enabled(): return bool(os.environ.get("ANTHROPIC_API_KEY"))


SYSTEM = """You configure a spreadsheet-template engine. Reply with ONE JSON object only, no prose. Keys:
template (one of %s), title (<=70 chars, in the user's language), budget (number|null), months (int|null), people (int|null), guests (int|null),
currency (3-letter code|null), tasks (only for template 'project': list of up to 14 objects {name:string<=60 chars, days:int 1-60}, ordered; else []).
Never include formulas. Use the user's language for title and task names.""" % TEMPLATE_IDS


def ai_plan(text, lang):
    key = os.environ["ANTHROPIC_API_KEY"]
    body = json.dumps(dict(model=os.environ.get("TUWAIQ_MODEL", "claude-sonnet-5-5"), max_tokens=1500, system=SYSTEM,
                           messages=[dict(role="user", content=text[:2000])])).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, method="POST",
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: data = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"AI provider returned HTTP {e.code}")
    except Exception as e:
        raise RuntimeError("AI provider unreachable: " + type(e).__name__)
    txt = "".join(b.get("text", "") for b in data.get("content", []))
    m = re.search(r"\{.*\}", txt, re.S)
    if not m: raise RuntimeError("AI returned no JSON")
    return validate_ai(json.loads(m.group(0)))


def _clip_text(s, n): return re.sub(r"[\x00-\x1f]", " ", str(s))[:n].strip()


def validate_ai(o):
    if not isinstance(o, dict) or o.get("template") not in TEMPLATE_IDS: raise RuntimeError("AI chose an unknown template")
    res = dict(template=o["template"], title=_clip_text(o.get("title") or "", 70))

    def num(k, lo, hi, integer=False):
        v = o.get(k)
        if isinstance(v, bool) or v is None: return None
        try: v = float(v)
        except (TypeError, ValueError): return None
        if not (lo <= v <= hi): return None
        return int(v) if integer else v
    for k, lo, hi, i in (("budget", 1, 1e11, False), ("months", 1, 60, True), ("people", 1, 40, True), ("guests", 1, 400, True)):
        v = num(k, lo, hi, i)
        if v is not None: res[k] = v
    c = o.get("currency")
    if isinstance(c, str) and re.fullmatch(r"[A-Za-z]{3}", c): res["currency"] = c.upper()
    tasks = []
    if res["template"] == "project" and isinstance(o.get("tasks"), list):
        for t in o["tasks"][:14]:
            if isinstance(t, dict) and t.get("name"):
                try: d = int(t.get("days", 3))
                except (TypeError, ValueError): d = 3
                tasks.append(dict(name=_clip_text(t["name"], 60), days=max(1, min(d, 60))))
    if tasks: res["tasks"] = tasks
    return res


def plan(text, lang, template=None, mode="template"):
    """Returns dict(template, params, engine, notes)."""
    text = (text or "").strip()
    ai = None
    if mode == "ai":
        ai = ai_plan(text, lang)               # raises -> caller shows an honest error
    tid, score = detect_template(text)
    if ai: tid = ai["template"]
    if template in TEMPLATE_IDS: tid = template
    p = extract(text)
    if ai: p.update({k: v for k, v in ai.items() if k not in ("template", "title")})
    p["title"] = (ai or {}).get("title") or make_title(text, tid, lang)
    p["lang"] = lang
    p.setdefault("currency", "SAR")
    return dict(template=tid, params=p, engine="ai" if ai else "template", matched=score > 0 or bool(template) or bool(ai))
