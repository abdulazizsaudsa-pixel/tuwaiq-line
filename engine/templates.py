"""Eight bilingual plan templates. Each returns a builder spec (see builder.py).
Parameters p: lang, title, budget, months, people, guests, currency, start (date), detail (basic|standard|advanced)."""
import datetime as dt

TEMPLATE_IDS = ["project", "finance", "construction", "business", "personal", "hr", "wedding", "inventory"]

META = {
    "project": dict(en=("Project Management", "Tasks, owners, dependencies, live Gantt and risks"), ar=("إدارة المشاريع", "مهام ومسؤولون واعتماديات وGantt حي ومخاطر"), cat="Project"),
    "finance": dict(en=("Finance & Budget", "Department budget by quarter, actuals and variance"), ar=("المالية والميزانية", "ميزانية الأقسام ربع سنوية مع الفعلي والانحراف"), cat="Finance"),
    "construction": dict(en=("Construction Plan", "BOQ, phase schedule, contingency and cost by phase"), ar=("خطة إنشائية", "جدول كميات وجدول مراحل واحتياطي وتكلفة لكل مرحلة"), cat="Construction"),
    "business": dict(en=("Business Financial Model", "Monthly revenue, margin, costs, cash and payback"), ar=("نموذج مالي للأعمال", "إيرادات وهامش وتكاليف وتدفق نقدي واسترداد شهري"), cat="Business"),
    "personal": dict(en=("Personal Monthly Budget", "Income, expenses, category limits and savings rate"), ar=("ميزانية شخصية شهرية", "دخل ومصروفات وحدود للفئات ونسبة ادخار"), cat="Personal"),
    "hr": dict(en=("Employee Schedule", "Weekly shift grid, hours, overtime and labour cost"), ar=("جدول الموظفين", "جدول ورديات أسبوعي وساعات وعمل إضافي وتكلفة"), cat="HR"),
    "wedding": dict(en=("Wedding Planner", "Budget by vendor, payments, guest list and RSVP"), ar=("تخطيط حفل زفاف", "ميزانية الموردين والدفعات وقائمة الضيوف والتأكيدات"), cat="Wedding"),
    "inventory": dict(en=("Inventory Management", "Items, stock in/out, reorder alerts and stock value"), ar=("إدارة المخزون", "أصناف وحركة دخول وخروج وتنبيه إعادة طلب وقيمة المخزون"), cat="Inventory"),
}


def iso(d): return d.isoformat()


def build_spec(tid, p):
    return globals()["_" + tid](p)


def _ctx(p):
    ar = p.get("lang", "en") == "ar"
    T = (lambda e, a: a if ar else e)
    start = p.get("start") or dt.date.today()
    if isinstance(start, str): start = dt.date.fromisoformat(start)
    return ar, T, start, p.get("currency", "SAR"), p.get("detail", "standard")


def _scale(p, base):
    b = p.get("budget")
    return (float(b) / base) if b else 1.0


def _r(x, step=100):
    return int(round(x / step) * step) if x >= step * 2 else int(round(x))


# ---------------------------------------------------------------- 1. project
def _project(p):
    ar, T, s, cur, det = _ctx(p)
    ST = [T("Not started", "لم يبدأ"), T("In progress", "قيد التنفيذ"), T("Done", "مكتمل"), T("Blocked", "متوقف")]
    PR = [T("High", "عالية"), T("Medium", "متوسطة"), T("Low", "منخفضة")]
    OK, CONF, LATE = T("OK", "سليم"), T("Conflict", "تعارض"), T("Late", "متأخر")
    team = [T("Sara", "سارة"), T("Omar", "عمر"), T("Layla", "ليلى"), T("Khalid", "خالد")]
    tasks = [  # id, name, owner, prio, startOffset, days, dep, status, pct
        ("T1", T("Kick-off & scope", "الانطلاق وتحديد النطاق"), 0, 0, 3, "", 2, 1.0),
        ("T2", T("Requirements workshop", "ورشة المتطلبات"), 1, 0, 5, "T1", 2, 1.0),
        ("T3", T("Solution design", "تصميم الحل"), 2, 0, 8, "T2", 1, 0.6),
        ("T4", T("Build core features", "بناء الميزات الأساسية"), 1, 1, 15, "T3", 1, 0.3),
        ("T5", T("Integrations", "التكاملات"), 3, 1, 10, "T3", 0, 0.0),
        ("T6", T("Quality testing", "اختبار الجودة"), 2, 1, 7, "T4", 0, 0.0),
        ("T7", T("User training", "تدريب المستخدمين"), 0, 2, 4, "T6", 0, 0.0),
        ("T8", T("Go-live & handover", "الإطلاق والتسليم"), 0, 0, 2, "T7", 0, 0.0),
    ]
    # (simple explicit build below)
    rows = []
    ends = {}
    if p.get("tasks"):   # AI-provided task list (validated in planner): sequential chain with light parallelism
        tasks = []
        for i, t in enumerate(p["tasks"][:30]):
            tasks.append(("T%d" % (i + 1), t["name"], i % len(team), 0 if i < 3 else 1, int(t["days"]), ("T%d" % i if i else ""), 0, 0.0))
    for tid, n, o, pr, days, dep, st, pc in tasks:
        st_d = s if not dep else ends[dep] + dt.timedelta(1)
        ends[tid] = st_d + dt.timedelta(days - 1)
        rows.append(dict(id=tid, task=n, owner=team[o], prio=PR[pr], start=iso(st_d), days=days, dep=dep, status=ST[st], pct=pc))
    cols = [dict(key="id", h=T("ID", "الرمز"), w=7), dict(key="task", h=T("Task", "المهمة"), w=34),
            dict(key="owner", h=T("Owner", "المسؤول"), w=13), dict(key="prio", h=T("Priority", "الأولوية"), w=11, opts=PR),
            dict(key="start", h=T("Start", "البداية"), type="date", w=12), dict(key="days", h=T("Days", "الأيام"), type="int", w=8)]
    if det != "basic": cols.append(dict(key="dep", h=T("Depends on", "يعتمد على"), w=11))
    cols += [dict(key="status", h=T("Status", "الحالة"), w=14, opts=ST, cf=[dict(k="map", map={ST[2]: "059669", ST[1]: "0284C7", ST[3]: "DC2626", ST[0]: "6B7280"})]),
             dict(key="pct", h=T("Progress", "الإنجاز"), type="pct", w=10, cf=[dict(k="bar", color="10B981")]),
             dict(key="end", h=T("End", "النهاية"), type="date", w=12, f="{start}+{days}-1", guard="start")]
    if det != "basic":
        cols.append(dict(key="check", h=T("Dependency check", "فحص الاعتماد"), w=14, guard="start",
                         f='IF({dep}="","' + OK + '",IFERROR(IF(INDEX({tasks.end},MATCH({dep},{tasks.id},0))>={start},"' + CONF + '","' + OK + '"),"?"))',
                         cf=[dict(k="map", map={CONF: "DC2626", OK: "059669"})]))
    cols.append(dict(key="late", h=T("Late?", "تأخر؟"), w=10, guard="start", f='IF(AND({status}<>"' + ST[2] + '",{end}<TODAY()),"' + LATE + '","")',
                     cf=[dict(k="map", map={LATE: "DC2626"})]))
    sheets = [dict(id="tasks", name=T("Tasks", "المهام"), type="table", title=T("Task plan", "خطة المهام"), subtitle=p["title"],
                   params=[dict(key="proj_start", label=T("Project start", "بداية المشروع"), type="date", value=iso(s))],
                   columns=cols, rows=rows, spare=22, freeze_cols=2,
                   gantt=dict(start="start", end="end", origin="{@tasks.proj_start}", weeks=26, done_col="pct", label=T("Weekly Gantt (today = amber)", "جدول Gantt أسبوعي (اليوم = كهرماني)")))]
    notes = [T("Dependencies: a task conflicts if it starts on or before its predecessor's end.", "الاعتماديات: تتعارض المهمة إذا بدأت في أو قبل نهاية سابقتها."),
             T("Owner chart lists the owners in the Team table; add a name there to include them.", "مخطط المسؤولين يستخدم أسماء جدول الفريق؛ أضف الاسم هناك ليظهر.")]
    kp = [dict(label=T("Tasks", "المهام"), f='COUNTIF({tasks.id},"?*")'),
          dict(label=T("Completed", "مكتملة"), f='COUNTIF({tasks.status},"' + ST[2] + '")', color="059669"),
          dict(label=T("Avg progress", "متوسط الإنجاز"), f="IFERROR(AVERAGE({tasks.pct}),0)", type="pct"),
          dict(label=T("Late tasks", "مهام متأخرة"), f='COUNTIF({tasks.late},"' + LATE + '")', color="DC2626"),
          dict(label=T("Finish date", "تاريخ الانتهاء"), f='IF(COUNT({tasks.end})=0,"",MAX({tasks.end}))', type="date", fmt="dd/mm/yyyy")]
    blocks = [dict(key="st", title=T("Tasks by status", "المهام حسب الحالة"), label_h=T("Status", "الحالة"), labels=ST,
                   cols=[dict(h=T("Tasks", "المهام"), f="COUNTIF({tasks.status},{label})")])]
    charts = [dict(type="doughnut", block="st", title=T("Tasks by status", "المهام حسب الحالة"))]
    if det == "advanced":
        RL = [T("High", "مرتفع"), T("Medium", "متوسط"), T("Low", "منخفض")]
        risks = [(T("Scope creep", "توسع النطاق"), 0, 4, 4, T("Change control board", "لجنة ضبط التغيير")),
                 (T("Key person unavailable", "غياب عنصر رئيسي"), 1, 3, 4, T("Cross-train a backup", "تدريب بديل")),
                 (T("Vendor delay", "تأخر المورد"), 3, 3, 3, T("Weekly vendor check-in", "متابعة أسبوعية للمورد")),
                 (T("Budget overrun", "تجاوز الميزانية"), 0, 2, 5, T("Monthly cost review", "مراجعة تكلفة شهرية"))]
        sheets.append(dict(id="team", name=T("Team", "الفريق"), type="table", title=T("Team & workload", "الفريق وحجم العمل"), subtitle=p["title"], spare=8, freeze_cols=1,
                           columns=[dict(key="name", h=T("Name", "الاسم"), w=18), dict(key="role", h=T("Role", "الدور"), w=18), dict(key="cap", h=T("Capacity (days/wk)", "السعة أيام/أسبوع"), type="dec", w=16),
                                    dict(key="assigned", h=T("Tasks assigned", "مهام مسندة"), type="int", w=14, f="COUNTIF({tasks.owner},{name})"),
                                    dict(key="open", h=T("Open tasks", "مهام مفتوحة"), type="int", w=13, f='COUNTIFS({tasks.owner},{name},{tasks.status},"<>' + ST[2] + '")')],
                           rows=[dict(name=team[i], role=[T("PM", "مدير مشروع"), T("Lead dev", "قائد تقني"), T("Analyst", "محلل"), T("Engineer", "مهندس")][i], cap=5) for i in range(4)]))
        sheets.append(dict(id="risks", name=T("Risks", "المخاطر"), type="table", title=T("Risk register", "سجل المخاطر"), subtitle=p["title"], spare=10, freeze_cols=1,
                           columns=[dict(key="risk", h=T("Risk", "الخطر"), w=30), dict(key="owner", h=T("Owner", "المسؤول"), w=13),
                                    dict(key="prob", h=T("Probability 1-5", "الاحتمال 1-5"), type="int", w=14, opts=[1, 2, 3, 4, 5]),
                                    dict(key="imp", h=T("Impact 1-5", "الأثر 1-5"), type="int", w=12, opts=[1, 2, 3, 4, 5]),
                                    dict(key="score", h=T("Score", "الدرجة"), type="int", w=9, f="{prob}*{imp}", guard="prob"),
                                    dict(key="level", h=T("Level", "المستوى"), w=11, guard="prob", f='IF({score}>=15,"' + RL[0] + '",IF({score}>=8,"' + RL[1] + '","' + RL[2] + '"))',
                                         cf=[dict(k="map", map={RL[0]: "DC2626", RL[1]: "D97706", RL[2]: "059669"})]),
                                    dict(key="mit", h=T("Mitigation", "المعالجة"), w=30)],
                           rows=[dict(risk=r[0], owner=team[r[1]], prob=r[2], imp=r[3], mit=r[4]) for r in risks]))
        kp.append(dict(label=T("High risks", "مخاطر مرتفعة"), f='COUNTIF({risks.level},"' + RL[0] + '")', color="DC2626"))
        blocks.append(dict(key="own", title=T("Progress by owner", "الإنجاز حسب المسؤول"), label_h=T("Owner", "المسؤول"), labels=team,
                           cols=[dict(h=T("Tasks", "المهام"), f="COUNTIF({tasks.owner},{label})"), dict(h=T("Avg progress", "متوسط الإنجاز"), type="pct", f="IFERROR(AVERAGEIFS({tasks.pct},{tasks.owner},{label}),0)")]))
        charts.append(dict(type="bar", block="own", series=[1], title=T("Avg progress by owner", "متوسط الإنجاز حسب المسؤول"), fmt="0%"))
    else:
        blocks.append(dict(key="own", title=T("Progress by owner", "الإنجاز حسب المسؤول"), label_h=T("Owner", "المسؤول"), labels=team,
                           cols=[dict(h=T("Tasks", "المهام"), f="COUNTIF({tasks.owner},{label})"), dict(h=T("Avg progress", "متوسط الإنجاز"), type="pct", f="IFERROR(AVERAGEIFS({tasks.pct},{tasks.owner},{label}),0)")]))
        charts.append(dict(type="bar", block="own", series=[1], title=T("Avg progress by owner", "متوسط الإنجاز حسب المسؤول"), fmt="0%"))
    sheets.insert(0, dict(id="dash", name=T("Dashboard", "لوحة المعلومات"), type="dashboard", title=p["title"], kpis=kp, blocks=blocks, charts=charts))
    return dict(title=p["title"], lang=p["lang"], currency=cur, sheets=sheets, notes=notes)


# ---------------------------------------------------------------- 2. finance
def _finance(p):
    ar, T, s, cur, det = _ctx(p)
    k = _scale(p, 2_000_000) if p.get("budget") else 1.0
    cats = [(T("Salaries", "الرواتب"), T("HR", "الموارد البشرية"), 520, 540), (T("Marketing", "التسويق"), T("Marketing", "التسويق"), 180, 190),
            (T("Technology", "التقنية"), "IT", 150, 110), (T("Operations", "التشغيل"), T("Ops", "العمليات"), 240, 255),
            (T("Rent & utilities", "الإيجار والمرافق"), T("Admin", "الإدارة"), 120, 118), (T("Travel", "السفر"), T("Sales", "المبيعات"), 60, 82),
            (T("Training", "التدريب"), T("HR", "الموارد البشرية"), 40, 20)]
    OKS, WATCH, OVER = T("On track", "ضمن الخطة"), T("Watch", "مراقبة"), T("Over", "تجاوز")
    rows = []
    for n, o, a, act in cats:
        base = a * 1000 * k
        q = [_r(base * f / 4, 1000) for f in (0.95, 1.0, 1.0, 1.05)]
        rows.append(dict(cat=n, owner=o, q1=q[0], q2=q[1], q3=q[2], q4=q[3], actual=_r(act * 1000 * k * 0.5, 1000)))
    sh = dict(id="bud", name=T("Budget", "الميزانية"), type="table", title=T("Annual budget by quarter", "الميزانية السنوية حسب الربع"), subtitle=p["title"],
              params=[dict(key="watch", label=T("Watch threshold", "حد المراقبة"), type="pct", value=0.9)], spare=12, freeze_cols=1,
              columns=[dict(key="cat", h=T("Category", "الفئة"), w=24), dict(key="owner", h=T("Owner", "المسؤول"), w=14)] +
                      [dict(key=q, h=q.upper(), type="money", cur=False, w=13) for q in ("q1", "q2", "q3", "q4")] +
                      [dict(key="annual", h=T("Annual plan", "الخطة السنوية"), type="money", w=15, f="SUM({q1}:{q4})", bold=True),
                       dict(key="actual", h=T("Actual to date", "الفعلي حتى الآن"), type="money", w=15),
                       dict(key="var", h=T("Remaining", "المتبقي"), type="money", w=14, f="{annual}-{actual}", cf=[dict(k="neg")]),
                       dict(key="use", h=T("Used", "المستهلك"), type="pct", w=10, f="IF({annual}=0,0,{actual}/{annual})", cf=[dict(k="bar", color="F59E0B")]),
                       dict(key="status", h=T("Status", "الحالة"), w=13, f='IF({use}>1,"' + OVER + '",IF({use}>={@bud.watch},"' + WATCH + '","' + OKS + '"))',
                            cf=[dict(k="map", map={OVER: "DC2626", WATCH: "D97706", OKS: "059669"})])],
              rows=rows)
    qs = ["Q1", "Q2", "Q3", "Q4"]
    dash = dict(id="dash", name=T("Dashboard", "لوحة المعلومات"), type="dashboard", title=p["title"],
                kpis=[dict(label=T("Annual budget", "الميزانية السنوية"), f="SUM({bud.annual})", type="money"),
                      dict(label=T("Spent to date", "المصروف حتى الآن"), f="SUM({bud.actual})", type="money", color="F59E0B"),
                      dict(label=T("Remaining", "المتبقي"), f="SUM({bud.annual})-SUM({bud.actual})", type="money"),
                      dict(label=T("Budget used", "نسبة الاستهلاك"), f="IFERROR(SUM({bud.actual})/SUM({bud.annual}),0)", type="pct"),
                      dict(label=T("Categories over", "فئات متجاوزة"), f='COUNTIF({bud.status},"' + OVER + '")', color="DC2626")],
                blocks=[dict(key="cat", label_h=T("Category", "الفئة"), labels=[c[0] for c in cats],
                             cols=[dict(h=T("Plan", "الخطة"), type="money", f="SUMIFS({bud.annual},{bud.cat},{label})"), dict(h=T("Actual", "الفعلي"), type="money", f="SUMIFS({bud.actual},{bud.cat},{label})")]),
                        dict(key="qt", label_h=T("Quarter", "الربع"), labels=qs,
                             cols=[dict(h=T("Planned", "المخطط"), type="money", f="SUM(INDEX({bud.q1:q4},0,MATCH({label},{bud.q1:q4#h},0)))")])],
                charts=[dict(type="bar", block="cat", series=[0, 1], title=T("Plan vs actual by category", "الخطة مقابل الفعلي حسب الفئة"), fmt="#,##0", colors=["10B981", "F59E0B"]),
                        dict(type="line", block="qt", series=[0], title=T("Planned spend by quarter", "الإنفاق المخطط حسب الربع"), fmt="#,##0")])
    return dict(title=p["title"], lang=p["lang"], currency=cur, sheets=[dash, sh], notes=[T("Edit quarterly plan and actuals in the Budget sheet; the dashboard follows.", "عدّل الخطة والفعلي في ورقة الميزانية وستتحدث اللوحة.")])


# ---------------------------------------------------------------- 3. construction
def _construction(p):
    ar, T, s, cur, det = _ctx(p)
    PH = [T("Site prep", "تجهيز الموقع"), T("Foundations", "الأساسات"), T("Structure", "الهيكل"), T("MEP", "الكهروميكانيك"), T("Finishes", "التشطيبات"), T("Handover", "التسليم")]
    ST = [T("Planned", "مخطط"), T("In progress", "قيد التنفيذ"), T("Done", "مكتمل")]
    UNITS = ["m2", "m3", "m", "ton", "LS", "no"]
    base = [("A-01", T("Site clearing", "تسوية الموقع"), "m2", 1200, 18, 0), ("A-02", T("Temporary works", "أعمال مؤقتة"), "LS", 1, 45000, 0),
            ("B-01", T("Excavation", "حفر"), "m3", 900, 55, 1), ("B-02", T("Concrete C35 foundations", "خرسانة أساسات C35"), "m3", 420, 520, 1),
            ("C-01", T("Reinforcement steel", "حديد تسليح"), "ton", 85, 3300, 2), ("C-02", T("Concrete frame", "هيكل خرساني"), "m3", 760, 610, 2),
            ("D-01", T("Electrical works", "أعمال كهرباء"), "LS", 1, 260000, 3), ("D-02", T("HVAC", "تكييف"), "LS", 1, 340000, 3),
            ("E-01", T("Flooring & tiling", "أرضيات وبلاط"), "m2", 1800, 210, 4), ("E-02", T("Painting", "دهانات"), "m2", 4200, 38, 4),
            ("F-01", T("Testing & commissioning", "الفحص والتشغيل"), "LS", 1, 40000, 5)]
    raw = sum(q * r for _, _, _, q, r, _ in base)
    k = (float(p["budget"]) / (raw * 1.1)) if p.get("budget") else 1.0
    boq = [dict(code=c, desc=d, unit=u, qty=q, rate=round(r * k, 2) if k != 1 else r, phase=PH[ph]) for c, d, u, q, r, ph in base]
    days = [10, 21, 45, 40, 35, 7]; pct = [1.0, 0.8, 0.35, 0, 0, 0]; sts = [2, 1, 1, 0, 0, 0]
    rows, cur_d = [], s
    for i, ph in enumerate(PH):
        rows.append(dict(phase=ph, start=iso(cur_d), days=days[i], pct=pct[i], status=ST[sts[i]], who=[T("Al-Noor Contracting", "شركة النور للمقاولات"), T("Al-Noor Contracting", "شركة النور للمقاولات"), T("Al-Noor Contracting", "شركة النور للمقاولات"), T("Gulf MEP", "الخليج للكهروميكانيك"), T("Finishing Co.", "شركة التشطيب"), T("PM office", "مكتب المشروع")][i]))
        cur_d += dt.timedelta(days[i])
    boq_sh = dict(id="boq", name=T("BOQ", "جدول الكميات"), type="table", title=T("Bill of quantities", "جدول الكميات"), subtitle=p["title"], spare=15, freeze_cols=2,
                  params=[dict(key="cont", label=T("Contingency %", "نسبة الاحتياطي"), type="pct", value=0.1), dict(key="cap", label=T("Approved budget", "الميزانية المعتمدة"), type="money", value=(round(float(p["budget"])) if p.get("budget") else round(sum(b["qty"] * b["rate"] for b in boq) * 1.1)))],
                  columns=[dict(key="code", h=T("Code", "الكود"), w=8), dict(key="desc", h=T("Description", "الوصف"), w=32), dict(key="unit", h=T("Unit", "الوحدة"), w=8, opts=UNITS),
                           dict(key="qty", h=T("Qty", "الكمية"), type="dec", w=10), dict(key="rate", h=T("Unit rate", "سعر الوحدة"), type="money", w=13, fmt="#,##0.00"),
                           dict(key="amount", h=T("Amount", "المبلغ"), type="money", w=15, f="{qty}*{rate}", guard="qty", bold=True),
                           dict(key="phase", h=T("Phase", "المرحلة"), w=15, list_ref="{sched.phase}")], rows=boq)
    sch = dict(id="sched", name=T("Schedule", "الجدول"), type="table", title=T("Phase schedule", "جدول المراحل"), subtitle=p["title"], spare=6, freeze_cols=1,
               columns=[dict(key="phase", h=T("Phase", "المرحلة"), w=18), dict(key="start", h=T("Start", "البداية"), type="date", w=12), dict(key="days", h=T("Days", "الأيام"), type="int", w=8),
                        dict(key="end", h=T("End", "النهاية"), type="date", w=12, f="{start}+{days}-1", guard="start"),
                        dict(key="pct", h=T("Progress", "الإنجاز"), type="pct", w=10, cf=[dict(k="bar", color="10B981")]),
                        dict(key="status", h=T("Status", "الحالة"), w=13, opts=ST, cf=[dict(k="map", map={ST[2]: "059669", ST[1]: "0284C7", ST[0]: "6B7280"})]),
                        dict(key="who", h=T("Contractor", "المقاول"), w=22),
                        dict(key="cost", h=T("Phase cost", "تكلفة المرحلة"), type="money", w=15, f="SUMIFS({boq.amount},{boq.phase},{phase})", guard="phase")],
               rows=rows, gantt=dict(start="start", end="end", origin="{@sched.origin}", weeks=30, done_col="pct", label=T("Weekly Gantt", "جدول Gantt أسبوعي")),
               params=[dict(key="origin", label=T("Project start", "بداية المشروع"), type="date", value=iso(s))])
    dash = dict(id="dash", name=T("Dashboard", "لوحة المعلومات"), type="dashboard", title=p["title"],
                kpis=[dict(label=T("BOQ total", "إجمالي الكميات"), f="SUM({boq.amount})", type="money"),
                      dict(label=T("Contingency", "الاحتياطي"), f="SUM({boq.amount})*{@boq.cont}", type="money", color="F59E0B"),
                      dict(label=T("Forecast cost", "التكلفة المتوقعة"), f="SUM({boq.amount})*(1+{@boq.cont})", type="money"),
                      dict(label=T("Vs approved budget", "مقابل المعتمد"), f="{@boq.cap}-SUM({boq.amount})*(1+{@boq.cont})", type="money", color="059669"),
                      dict(label=T("Overall progress", "الإنجاز الكلي"), f="IFERROR(SUMPRODUCT(--ISNUMBER({sched.cost}),{sched.cost},N(+{sched.pct}))/SUM({sched.cost}),0)", type="pct"),
                      dict(label=T("Planned finish", "الانتهاء المخطط"), f='IF(COUNT({sched.end})=0,"",MAX({sched.end}))', type="date", fmt="dd/mm/yyyy")],
                blocks=[dict(key="ph", label_h=T("Phase", "المرحلة"), labels=PH,
                             cols=[dict(h=T("Cost", "التكلفة"), type="money", f="SUMIFS({boq.amount},{boq.phase},{label})"),
                                   dict(h=T("Progress", "الإنجاز"), type="pct", f="IFERROR(AVERAGEIFS({sched.pct},{sched.phase},{label}),0)")])],
                charts=[dict(type="bar", block="ph", series=[0], title=T("Cost by phase", "التكلفة حسب المرحلة"), fmt="#,##0"),
                        dict(type="hbar", block="ph", series=[1], title=T("Progress by phase", "الإنجاز حسب المرحلة"), fmt="0%", colors=["0EA5E9"])])
    return dict(title=p["title"], lang=p["lang"], currency=cur, sheets=[dash, boq_sh, sch],
                notes=[T("Overall progress is cost-weighted. Change the contingency % or approved budget in the BOQ sheet (yellow cells).", "الإنجاز الكلي موزون بالتكلفة. غيّر نسبة الاحتياطي أو الميزانية المعتمدة في ورقة الكميات (الخلايا الصفراء).")])


# ---------------------------------------------------------------- 4. business
def _business(p):
    ar, T, s, cur, det = _ctx(p)
    n = max(6, min(int(p.get("months") or 12), 60))
    rev0 = float(p.get("budget") or 120000) / 10 if p.get("budget") else 40000
    params = [dict(key="start", label=T("First month", "الشهر الأول"), type="date", value=iso(s.replace(day=1))),
              dict(key="rev0", label=T("Month-1 revenue", "إيراد الشهر الأول"), type="money", value=_r(rev0, 1000)),
              dict(key="growth", label=T("Monthly growth", "النمو الشهري"), type="pct", value=0.06),
              dict(key="margin", label=T("Gross margin", "هامش الربح الإجمالي"), type="pct", value=0.55),
              dict(key="fixed", label=T("Fixed costs / month", "تكاليف ثابتة شهرياً"), type="money", value=_r(rev0 * 0.6, 1000))]
    if det == "advanced": params.append(dict(key="mkt", label=T("Marketing % of revenue", "التسويق % من الإيراد"), type="pct", value=0.08))
    cols = [dict(key="m", h=T("Month no.", "رقم الشهر"), type="int", w=10),
            dict(key="date", h=T("Month", "الشهر"), type="date", fmt="mmm yyyy", w=12, f="EDATE({@model.start},{m}-1)"),
            dict(key="rev", h=T("Revenue", "الإيراد"), type="money", w=14, first_f="{@model.rev0}", f="{rev^}*(1+{@model.growth})", guard="m"),
            dict(key="cogs", h=T("Cost of sales", "تكلفة المبيعات"), type="money", w=14, f="{rev}*(1-{@model.margin})", guard="m"),
            dict(key="gross", h=T("Gross profit", "مجمل الربح"), type="money", w=14, f="{rev}-{cogs}", guard="m")]
    if det == "advanced": cols.append(dict(key="mkt", h=T("Marketing", "التسويق"), type="money", w=13, f="{rev}*{@model.mkt}", guard="m"))
    cols += [dict(key="fixed", h=T("Fixed costs", "تكاليف ثابتة"), type="money", w=13, f="{@model.fixed}", guard="m"),
             dict(key="net", h=T("Net profit", "صافي الربح"), type="money", w=14, f="{gross}-{fixed}" + ("-{mkt}" if det == "advanced" else ""), guard="m", bold=True, cf=[dict(k="neg")]),
             dict(key="cum", h=T("Cumulative cash", "النقد التراكمي"), type="money", w=15, first_f="{net}", f="{cum^}+{net}", guard="m", cf=[dict(k="neg")])]
    sh = dict(id="model", name=T("Model", "النموذج"), type="table", title=T("Monthly financial model", "النموذج المالي الشهري"), subtitle=p["title"], params=params,
              columns=cols, rows=[dict(m=i + 1) for i in range(n)], spare=12, freeze_cols=2)
    labels = list(range(1, min(n, 36) + 1))
    dash = dict(id="dash", name=T("Dashboard", "لوحة المعلومات"), type="dashboard", title=p["title"],
                kpis=[dict(label=T("Total revenue", "إجمالي الإيراد"), f="SUM({model.rev})", type="money"),
                      dict(label=T("Net profit", "صافي الربح"), f="SUM({model.net})", type="money", color="059669"),
                      dict(label=T("Net margin", "هامش الصافي"), f="IFERROR(SUM({model.net})/SUM({model.rev}),0)", type="pct"),
                      dict(label=T("Lowest cash point", "أدنى رصيد نقدي"), f="MIN({model.cum})", type="money", color="DC2626"),
                      dict(label=T("Payback month", "شهر الاسترداد"), f='IF(MAX({model.cum})<0,"' + T("beyond horizon", "خارج الفترة") + '",COUNTIF({model.cum},"<0")+1)', type="int")],
                blocks=[dict(key="mo", label_h=T("Month", "الشهر"), labels=labels,
                             cols=[dict(h=T("Revenue", "الإيراد"), type="money", f="INDEX({model.rev},MATCH({label},{model.m},0))"),
                                   dict(h=T("Net profit", "صافي الربح"), type="money", f="INDEX({model.net},MATCH({label},{model.m},0))"),
                                   dict(h=T("Cumulative", "التراكمي"), type="money", f="INDEX({model.cum},MATCH({label},{model.m},0))")])],
                charts=[dict(type="bar", block="mo", series=[0, 1], title=T("Revenue and net profit", "الإيراد وصافي الربح"), fmt="#,##0", colors=["10B981", "0EA5E9"]),
                        dict(type="line", block="mo", series=[2], title=T("Cumulative cash", "النقد التراكمي"), fmt="#,##0", colors=["8B5CF6"])])
    return dict(title=p["title"], lang=p["lang"], currency=cur, sheets=[dash, sh],
                notes=[T("Change the yellow assumptions on the Model sheet; every month recalculates.", "غيّر الافتراضات الصفراء في ورقة النموذج وتُعاد حسابات كل الأشهر."),
                       T("Illustrative assumptions, not a forecast: replace with your own figures.", "افتراضات توضيحية وليست توقعاً: استبدلها بأرقامك.")])


# ---------------------------------------------------------------- 5. personal
def _personal(p):
    ar, T, s, cur, det = _ctx(p)
    inc = float(p.get("budget") or 12000)
    INC, EXP = T("Income", "دخل"), T("Expense", "مصروف")
    OKS, WATCH, OVER = T("OK", "ضمن الحد"), T("Near limit", "قرب الحد"), T("Over", "تجاوز")
    cats = [(T("Housing", "السكن"), .30), (T("Food", "الطعام"), .18), (T("Transport", "المواصلات"), .08), (T("Utilities", "الفواتير"), .06),
            (T("Health", "الصحة"), .04), (T("Leisure", "الترفيه"), .08), (T("Savings", "الادخار"), .15), (T("Other", "أخرى"), .05)]
    d = lambda i: iso(s.replace(day=1) + dt.timedelta(i))
    tx = [(0, INC, T("Salary", "الراتب"), T("Monthly salary", "الراتب الشهري"), inc), (1, EXP, cats[0][0], T("Rent", "الإيجار"), inc * .29),
          (3, EXP, cats[1][0], T("Groceries", "بقالة"), inc * .06), (5, EXP, cats[3][0], T("Electricity & water", "كهرباء ومياه"), inc * .035),
          (7, EXP, cats[2][0], T("Fuel", "وقود"), inc * .035), (9, EXP, cats[5][0], T("Cinema & dinner", "سينما وعشاء"), inc * .04),
          (12, EXP, cats[1][0], T("Groceries", "بقالة"), inc * .07), (14, EXP, cats[4][0], T("Pharmacy", "صيدلية"), inc * .015),
          (17, EXP, cats[6][0], T("Savings transfer", "تحويل ادخار"), inc * .15), (20, EXP, cats[1][0], T("Restaurants", "مطاعم"), inc * .05),
          (24, EXP, cats[2][0], T("Car service", "صيانة سيارة"), inc * .03), (26, INC, T("Side income", "دخل إضافي"), T("Freelance", "عمل حر"), inc * .06)]
    txr = [dict(date=d(a), type=b, cat=c, desc=e, amt=_r(f, 10)) for a, b, c, e, f in tx]
    # income categories must be in list too
    inc_cats = [T("Salary", "الراتب"), T("Side income", "دخل إضافي")]
    bud = dict(id="bud", name=T("Categories", "الفئات"), type="table", title=T("Category limits", "حدود الفئات"), subtitle=p["title"], spare=8, freeze_cols=1,
               params=[dict(key="warn", label=T("Near-limit at", "تنبيه عند"), type="pct", value=0.9)],
               columns=[dict(key="cat", h=T("Category", "الفئة"), w=20), dict(key="plan", h=T("Monthly limit", "الحد الشهري"), type="money", w=15),
                        dict(key="act", h=T("Spent", "المصروف"), type="money", w=14, f='SUMIFS({tx.amt},{tx.cat},{cat},{tx.type},"' + EXP + '")', guard="cat"),
                        dict(key="left", h=T("Left", "المتبقي"), type="money", w=13, f="{plan}-{act}", guard="cat", cf=[dict(k="neg")]),
                        dict(key="use", h=T("Used", "المستهلك"), type="pct", w=10, f="IF({plan}=0,0,{act}/{plan})", guard="cat", cf=[dict(k="bar", color="F59E0B")]),
                        dict(key="st", h=T("Status", "الحالة"), w=13, guard="cat", f='IF({plan}=0,"",IF({use}>1,"' + OVER + '",IF({use}>={@bud.warn},"' + WATCH + '","' + OKS + '")))',
                             cf=[dict(k="map", map={OVER: "DC2626", WATCH: "D97706", OKS: "059669"})])],
               rows=[dict(cat=c, plan=_r(inc * f, 10)) for c, f in cats] + [dict(cat=x) for x in inc_cats])
    txs = dict(id="tx", name=T("Transactions", "المعاملات"), type="table", title=T("Income & expenses", "الدخل والمصروفات"), subtitle=p["title"], spare=40, freeze_cols=1,
               params=[dict(key="open", label=T("Opening balance", "الرصيد الافتتاحي"), type="money", value=_r(inc * .8, 100)), dict(key="goal", label=T("Savings goal %", "هدف الادخار %"), type="pct", value=0.2)],
               columns=[dict(key="date", h=T("Date", "التاريخ"), type="date", w=12), dict(key="type", h=T("Type", "النوع"), w=11, opts=[INC, EXP]),
                        dict(key="cat", h=T("Category", "الفئة"), w=20, list_ref="{bud.cat}"), dict(key="desc", h=T("Description", "الوصف"), w=26),
                        dict(key="amt", h=T("Amount", "المبلغ"), type="money", w=13),
                        dict(key="signed", h=T("Signed", "الأثر"), type="money", w=13, f='IF({type}="' + INC + '",{amt},-{amt})', guard="amt", cf=[dict(k="neg")])],
               rows=txr)
    ii = 'SUMIFS({tx.amt},{tx.type},"' + INC + '")'
    ee = 'SUMIFS({tx.amt},{tx.type},"' + EXP + '")'
    dash = dict(id="dash", name=T("Dashboard", "لوحة المعلومات"), type="dashboard", title=p["title"],
                kpis=[dict(label=T("Income", "الدخل"), f=ii, type="money", color="059669"), dict(label=T("Expenses", "المصروفات"), f=ee, type="money", color="DC2626"),
                      dict(label=T("Net this month", "الصافي"), f=ii + "-" + ee, type="money"),
                      dict(label=T("Savings rate", "نسبة الادخار"), f="IFERROR((" + ii + "-" + ee + ")/" + ii + ",0)", type="pct"),
                      dict(label=T("Balance", "الرصيد"), f="{@tx.open}+" + ii + "-" + ee, type="money"),
                      dict(label=T("Over-limit categories", "فئات متجاوزة"), f='COUNTIF({bud.st},"' + OVER + '")', color="DC2626")],
                blocks=[dict(key="c", label_h=T("Category", "الفئة"), labels=[c for c, _ in cats],
                             cols=[dict(h=T("Limit", "الحد"), type="money", f="SUMIFS({bud.plan},{bud.cat},{label})"), dict(h=T("Spent", "المصروف"), type="money", f="SUMIFS({bud.act},{bud.cat},{label})")])],
                charts=[dict(type="doughnut", block="c", series=[1], title=T("Where the money went", "أين ذهب المال")),
                        dict(type="bar", block="c", series=[0, 1], title=T("Limit vs spent", "الحد مقابل المصروف"), fmt="#,##0", colors=["94A3B8", "10B981"])])
    return dict(title=p["title"], lang=p["lang"], currency=cur, sheets=[dash, txs, bud],
                notes=[T("Add transactions in the Transactions sheet; categories come from the Categories sheet.", "أضف المعاملات في ورقة المعاملات؛ الفئات تؤخذ من ورقة الفئات."),
                       T("Sample figures are illustrative.", "الأرقام النموذجية توضيحية.")])


# ---------------------------------------------------------------- 6. hr
def _hr(p):
    ar, T, s, cur, det = _ctx(p)
    n = max(4, min(int(p.get("people") or 8), 40))
    SH = (["M", "E", "N", "Off"] if not ar else ["ص", "م", "ل", "إجازة"])
    DAYS = [T("Sun", "الأحد"), T("Mon", "الإثنين"), T("Tue", "الثلاثاء"), T("Wed", "الأربعاء"), T("Thu", "الخميس"), T("Fri", "الجمعة"), T("Sat", "السبت")]
    names_en = ["Ahmed", "Noura", "Faisal", "Reem", "Yousef", "Huda", "Saad", "Maha", "Turki", "Dana", "Majed", "Lina"]
    names_ar = ["أحمد", "نورة", "فيصل", "ريم", "يوسف", "هدى", "سعد", "مها", "تركي", "دانة", "ماجد", "لينا"]
    roles = [T("Supervisor", "مشرف"), T("Cashier", "كاشير"), T("Sales", "مبيعات"), T("Support", "دعم")]
    rows = []
    patterns = [[0, 0, 0, 0, 0, 3, 3], [1, 1, 1, 1, 1, 3, 3], [3, 0, 0, 0, 0, 0, 3], [3, 3, 1, 1, 1, 1, 1], [2, 2, 2, 2, 3, 3, 0], [0, 1, 0, 1, 0, 1, 3]]
    for i in range(n):
        pat = patterns[i % len(patterns)]
        r = dict(emp=(names_ar if ar else names_en)[i % 12] + ("" if i < 12 else f" {i//12+1}"), role=roles[i % 4])
        for j in range(7): r[f"d{j}"] = SH[pat[j]]
        rows.append(r)
    OKT, OT = T("OK", "سليم"), T("Overtime", "عمل إضافي")
    cnt = lambda c: 'COUNTIF({d0}:{d6},"' + c + '")*{@roster.h' + str(c) + '}'
    cols = [dict(key="emp", h=T("Employee", "الموظف"), w=16), dict(key="role", h=T("Role", "الدور"), w=12)]
    cols += [dict(key=f"d{j}", h=DAYS[j], w=8, opts=SH, align="center", cf=[dict(k="map", map={SH[0]: "0284C7", SH[1]: "D97706", SH[2]: "7C3AED", SH[3]: "6B7280"})]) for j in range(7)]
    cols += [dict(key="hours", h=T("Hours", "الساعات"), type="num", w=9, bold=True,
                  f='COUNTIF({d0}:{d6},"' + SH[0] + '")*{@roster.hm}+COUNTIF({d0}:{d6},"' + SH[1] + '")*{@roster.he}+COUNTIF({d0}:{d6},"' + SH[2] + '")*{@roster.hn}', guard="emp"),
             dict(key="flag", h=T("Check", "الفحص"), w=11, guard="emp", f='IF({hours}>{@roster.maxh},"' + OT + '","' + OKT + '")', cf=[dict(k="map", map={OT: "DC2626", OKT: "059669"})]),
             dict(key="cost", h=T("Weekly cost", "التكلفة الأسبوعية"), type="money", w=14, f="{hours}*{@roster.rate}", guard="emp")]
    roster = dict(id="roster", name=T("Roster", "الجدول"), type="table", title=T("Weekly shift roster", "جدول الورديات الأسبوعي"), subtitle=p["title"], spare=10, freeze_cols=2,
                  params=[dict(key="hm", label=T("Morning hrs", "ساعات الصباح"), type="num", value=8), dict(key="he", label=T("Evening hrs", "ساعات المساء"), type="num", value=8),
                          dict(key="hn", label=T("Night hrs", "ساعات الليل"), type="num", value=8), dict(key="maxh", label=T("Max hrs/week", "أقصى ساعات/أسبوع"), type="num", value=40),
                          dict(key="rate", label=T("Hourly rate", "أجر الساعة"), type="money", value=35)], columns=cols, rows=rows)
    # block: staff per day per shift
    blk = dict(key="cov", label_h=T("Day", "اليوم"), labels=DAYS, cols=[
        dict(h=T("Morning", "صباح"), f='COUNTIF(INDEX({roster.d0:d6},0,MATCH({label},{roster.d0:d6#h},0)),"' + SH[0] + '")'),
        dict(h=T("Evening", "مساء"), f='COUNTIF(INDEX({roster.d0:d6},0,MATCH({label},{roster.d0:d6#h},0)),"' + SH[1] + '")'),
        dict(h=T("Night", "ليل"), f='COUNTIF(INDEX({roster.d0:d6},0,MATCH({label},{roster.d0:d6#h},0)),"' + SH[2] + '")'),
        dict(h=T("Off", "إجازة"), f='COUNTIF(INDEX({roster.d0:d6},0,MATCH({label},{roster.d0:d6#h},0)),"' + SH[3] + '")')])
    dash = dict(id="dash", name=T("Dashboard", "لوحة المعلومات"), type="dashboard", title=p["title"],
                kpis=[dict(label=T("Employees", "الموظفون"), f='COUNTIF({roster.emp},"?*")'), dict(label=T("Weekly hours", "ساعات الأسبوع"), f="SUM({roster.hours})"),
                      dict(label=T("Overtime staff", "عمل إضافي"), f='COUNTIF({roster.flag},"' + OT + '")', color="DC2626"),
                      dict(label=T("Weekly labour cost", "تكلفة العمالة"), f="SUM({roster.cost})", type="money")],
                blocks=[blk], charts=[dict(type="bar", block="cov", series=[0, 1, 2], stacked=True, title=T("Coverage per day by shift", "التغطية اليومية حسب الوردية"), colors=["0EA5E9", "F59E0B", "8B5CF6"]),
                                      dict(type="line", block="cov", series=[3], title=T("Staff off per day", "الإجازات يومياً"), colors=["64748B"])])
    return dict(title=p["title"], lang=p["lang"], currency=cur, sheets=[dash, roster],
                notes=[T("Pick a shift code from the dropdown in each day cell. Hours and cost follow the yellow assumptions.", "اختر رمز الوردية من القائمة في كل يوم؛ الساعات والتكلفة تتبع الافتراضات الصفراء."),
                       T("Shift codes: M morning, E evening, N night.", "رموز الورديات: ص صباح، م مساء، ل ليل.")])


# ---------------------------------------------------------------- 7. wedding
def _wedding(p):
    ar, T, s, cur, det = _ctx(p)
    G = max(20, min(int(p.get("guests") or 150), 400))
    total = float(p.get("budget") or 120000)
    CAT = [T("Venue", "القاعة"), T("Catering", "الضيافة"), T("Photo & video", "التصوير"), T("Attire", "الأزياء"), T("Decor & flowers", "الديكور والورد"), T("Music", "الموسيقى"), T("Other", "أخرى")]
    PAID, PART, UNP = T("Paid", "مدفوع"), T("Partial", "جزئي"), T("Unpaid", "غير مدفوع")
    RS = [T("Confirmed", "مؤكد"), T("Pending", "بانتظار الرد"), T("Declined", "اعتذر")]
    split = [(CAT[0], T("Grand hall", "القاعة الكبرى"), .30), (CAT[1], T("Catering", "الضيافة"), .27), (CAT[2], T("Photographer", "مصور"), .08), (CAT[3], T("Dress & suit", "الفستان والبدلة"), .10),
             (CAT[4], T("Flowers & stage", "ورد ومنصة"), .09), (CAT[5], T("DJ / band", "فرقة"), .05), (CAT[6], T("Invitations & favours", "دعوات وهدايا"), .04)]
    rows = []
    for i, (c, n, f) in enumerate(split):
        est = _r(total * f, 100); act = est if i < 3 else (0 if i > 4 else int(est * 0.97))
        paid = int(act * .5) if act and i < 3 else (act if i == 3 else 0)
        rows.append(dict(item=n, cat=c, est=est, act=act or None, paid=paid or None))
    bud = dict(id="bud", name=T("Budget", "الميزانية"), type="table", title=T("Wedding budget", "ميزانية الزفاف"), subtitle=p["title"], spare=12, freeze_cols=1,
               params=[dict(key="total", label=T("Total budget", "الميزانية الكلية"), type="money", value=_r(total, 100)), dict(key="date", label=T("Wedding date", "تاريخ الزفاف"), type="date", value=iso(s + dt.timedelta(120)))],
               columns=[dict(key="item", h=T("Item / vendor", "البند / المورد"), w=26), dict(key="cat", h=T("Category", "الفئة"), w=16, opts=CAT),
                        dict(key="est", h=T("Estimated", "التقديري"), type="money", w=14), dict(key="act", h=T("Contracted", "المتعاقد"), type="money", w=14), dict(key="paid", h=T("Paid", "المدفوع"), type="money", w=13),
                        dict(key="cost", h=T("Expected cost", "التكلفة المتوقعة"), type="money", w=15, f="IF({act}>0,{act},{est})", guard="item", bold=True),
                        dict(key="rem", h=T("Balance due", "المتبقي للدفع"), type="money", w=14, f="{cost}-{paid}", guard="item"),
                        dict(key="st", h=T("Payment", "الدفع"), w=12, guard="item", f='IF({paid}>={cost},"' + PAID + '",IF({paid}>0,"' + PART + '","' + UNP + '"))',
                             cf=[dict(k="map", map={PAID: "059669", PART: "D97706", UNP: "6B7280"})])], rows=rows)
    fn = (["Abdullah", "Mona", "Rakan", "Shahad", "Bader", "Joud", "Nasser", "Alanoud", "Hamad", "Sarah"] if not ar else ["عبدالله", "منى", "راكان", "شهد", "بدر", "جود", "ناصر", "العنود", "حمد", "سارة"])
    side = [T("Bride", "العروس"), T("Groom", "العريس")]; grp = [T("Family", "عائلة"), T("Friends", "أصدقاء"), T("Colleagues", "زملاء")]
    guests = [dict(name=fn[i % 10] + f" {i//10+1}", side=side[i % 2], grp=grp[i % 3], rsvp=RS[0 if i % 5 < 3 else (1 if i % 5 == 3 else 2)], seats=1 + (i % 3 == 0), tbl=f"T{i//8+1}") for i in range(min(G // 8, 30))]
    gs = dict(id="guests", name=T("Guests", "الضيوف"), type="table", title=T("Guest list & RSVP", "قائمة الضيوف والتأكيد"), subtitle=p["title"], spare=40, freeze_cols=1,
              params=[dict(key="target", label=T("Expected guests", "عدد الضيوف المتوقع"), type="num", value=G)],
              columns=[dict(key="name", h=T("Guest", "الضيف"), w=22), dict(key="side", h=T("Side", "الطرف"), w=11, opts=side), dict(key="grp", h=T("Group", "المجموعة"), w=13, opts=grp),
                       dict(key="rsvp", h=T("RSVP", "التأكيد"), w=14, opts=RS, cf=[dict(k="map", map={RS[0]: "059669", RS[1]: "D97706", RS[2]: "DC2626"})]),
                       dict(key="seats", h=T("Seats", "المقاعد"), type="int", w=8), dict(key="tbl", h=T("Table", "الطاولة"), w=9)], rows=guests)
    dash = dict(id="dash", name=T("Dashboard", "لوحة المعلومات"), type="dashboard", title=p["title"],
                kpis=[dict(label=T("Total budget", "الميزانية"), f="{@bud.total}", type="money"), dict(label=T("Expected cost", "التكلفة المتوقعة"), f="SUM({bud.cost})", type="money", color="F59E0B"),
                      dict(label=T("Paid so far", "المدفوع"), f="SUM({bud.paid})", type="money"), dict(label=T("Budget left", "المتبقي من الميزانية"), f="{@bud.total}-SUM({bud.cost})", type="money", color="059669"),
                      dict(label=T("Confirmed seats", "مقاعد مؤكدة"), f='SUMIFS({guests.seats},{guests.rsvp},"' + RS[0] + '")'),
                      dict(label=T("Cost per confirmed seat", "تكلفة المقعد المؤكد"), f='IFERROR(SUM({bud.cost})/SUMIFS({guests.seats},{guests.rsvp},"' + RS[0] + '"),0)', type="money"),
                      dict(label=T("Days to wedding", "أيام للزفاف"), f="MAX(0,{@bud.date}-TODAY())", type="int")],
                blocks=[dict(key="c", label_h=T("Category", "الفئة"), labels=CAT, cols=[dict(h=T("Estimated", "التقديري"), type="money", f="SUMIFS({bud.est},{bud.cat},{label})"), dict(h=T("Expected", "المتوقع"), type="money", f="SUMIFS({bud.cost},{bud.cat},{label})")]),
                        dict(key="r", label_h=T("RSVP", "التأكيد"), labels=RS, cols=[dict(h=T("Guests", "الضيوف"), f="COUNTIF({guests.rsvp},{label})"), dict(h=T("Seats", "المقاعد"), f="SUMIFS({guests.seats},{guests.rsvp},{label})")])],
                charts=[dict(type="bar", block="c", series=[0, 1], title=T("Estimated vs expected by category", "التقديري مقابل المتوقع"), fmt="#,##0", colors=["94A3B8", "10B981"]),
                        dict(type="doughnut", block="r", series=[1], title=T("RSVP by seats", "التأكيدات حسب المقاعد"))])
    return dict(title=p["title"], lang=p["lang"], currency=cur, sheets=[dash, bud, gs], notes=[T("Contracted amount overrides the estimate once filled in.", "المبلغ المتعاقد عليه يحل محل التقديري عند إدخاله."), T("Sample guests and vendors are placeholders.", "الضيوف والموردون نماذج توضيحية.")])


# ---------------------------------------------------------------- 8. inventory
def _inventory(p):
    ar, T, s, cur, det = _ctx(p)
    IN, OUT = T("In", "دخول"), T("Out", "خروج")
    OKS, LOW, ZERO = T("OK", "متوفر"), T("Reorder", "إعادة طلب"), T("Out of stock", "نفد")
    CT = [T("Electronics", "إلكترونيات"), T("Office", "مكتبي"), T("Cleaning", "تنظيف"), T("Packaging", "تغليف")]
    items = [("SKU-001", T("Wireless mouse", "ماوس لاسلكي"), 0, 45, 20, 60), ("SKU-002", T("USB-C cable", "كابل USB-C"), 0, 12, 50, 200), ("SKU-003", T("A4 paper box", "علبة ورق A4"), 1, 85, 15, 40),
             ("SKU-004", T("Marker set", "طقم أقلام"), 1, 18, 25, 90), ("SKU-005", T("Floor cleaner 5L", "منظف أرضيات 5 لتر"), 2, 32, 10, 24), ("SKU-006", T("Hand soap", "صابون يدين"), 2, 9, 30, 120),
             ("SKU-007", T("Carton box M", "كرتون مقاس M"), 3, 3.5, 200, 800), ("SKU-008", T("Bubble wrap roll", "رول فقاعات"), 3, 55, 12, 30)]
    its = dict(id="items", name=T("Items", "الأصناف"), type="table", title=T("Item master & stock", "الأصناف والمخزون"), subtitle=p["title"], spare=20, freeze_cols=2,
               columns=[dict(key="sku", h=T("SKU", "الكود"), w=11), dict(key="name", h=T("Item", "الصنف"), w=24), dict(key="cat", h=T("Category", "الفئة"), w=14, opts=CT),
                        dict(key="cost", h=T("Unit cost", "تكلفة الوحدة"), type="money", w=12, fmt="#,##0.00"), dict(key="reo", h=T("Reorder level", "حد إعادة الطلب"), type="int", w=12),
                        dict(key="open", h=T("Opening qty", "رصيد افتتاحي"), type="int", w=12),
                        dict(key="in", h=T("Received", "المستلم"), type="int", w=10, f='SUMIFS({mov.qty},{mov.sku},{sku},{mov.type},"' + IN + '")', guard="sku"),
                        dict(key="out", h=T("Issued", "المصروف"), type="int", w=10, f='SUMIFS({mov.qty},{mov.sku},{sku},{mov.type},"' + OUT + '")', guard="sku"),
                        dict(key="stock", h=T("In stock", "المتوفر"), type="int", w=10, f="{open}+{in}-{out}", guard="sku", bold=True),
                        dict(key="val", h=T("Stock value", "قيمة المخزون"), type="money", w=14, f="{stock}*{cost}", guard="sku"),
                        dict(key="st", h=T("Status", "الحالة"), w=13, guard="sku", f='IF({stock}<=0,"' + ZERO + '",IF({stock}<={reo},"' + LOW + '","' + OKS + '"))',
                             cf=[dict(k="map", map={ZERO: "DC2626", LOW: "D97706", OKS: "059669"})])],
               rows=[dict(sku=a, name=b, cat=CT[c], cost=d, reo=e, open=f) for a, b, c, d, e, f in items])
    mv = []
    for i, (a, *_r_) in enumerate(items):
        mv.append(dict(date=iso(s + dt.timedelta(i)), sku=a, type=IN, qty=[40, 100, 10, 30, 6, 40, 300, 8][i], note=T("Supplier delivery", "توريد")))
        mv.append(dict(date=iso(s + dt.timedelta(i + 3)), sku=a, type=OUT, qty=[70, 260, 38, 100, 28, 150, 1050, 36][i] // (1 if i % 3 else 2), note=T("Department request", "طلب إدارة")))
    mov = dict(id="mov", name=T("Movements", "الحركة"), type="table", title=T("Stock movements", "حركة المخزون"), subtitle=p["title"], spare=60, freeze_cols=1,
               columns=[dict(key="date", h=T("Date", "التاريخ"), type="date", w=12), dict(key="sku", h=T("SKU", "الكود"), w=12, list_ref="{items.sku}"),
                        dict(key="type", h=T("Type", "النوع"), w=10, opts=[IN, OUT]), dict(key="qty", h=T("Qty", "الكمية"), type="int", w=9), dict(key="note", h=T("Note", "ملاحظة"), w=26)], rows=mv)
    dash = dict(id="dash", name=T("Dashboard", "لوحة المعلومات"), type="dashboard", title=p["title"],
                kpis=[dict(label=T("Items", "الأصناف"), f='COUNTIF({items.sku},"?*")'), dict(label=T("Stock value", "قيمة المخزون"), f="SUM({items.val})", type="money"),
                      dict(label=T("Reorder now", "إعادة طلب"), f='COUNTIF({items.st},"' + LOW + '")', color="D97706"), dict(label=T("Out of stock", "نفد"), f='COUNTIF({items.st},"' + ZERO + '")', color="DC2626")],
                blocks=[dict(key="c", label_h=T("Category", "الفئة"), labels=CT, cols=[dict(h=T("Stock value", "قيمة المخزون"), type="money", f="SUMIFS({items.val},{items.cat},{label})"), dict(h=T("Units", "الوحدات"), f="SUMIFS({items.stock},{items.cat},{label})")]),
                        dict(key="s", label_h=T("Status", "الحالة"), labels=[OKS, LOW, ZERO], cols=[dict(h=T("Items", "الأصناف"), f="COUNTIF({items.st},{label})")])],
                charts=[dict(type="bar", block="c", series=[0], title=T("Stock value by category", "قيمة المخزون حسب الفئة"), fmt="#,##0"), dict(type="doughnut", block="s", title=T("Items by status", "الأصناف حسب الحالة"))])
    return dict(title=p["title"], lang=p["lang"], currency=cur, sheets=[dash, its, mov], notes=[T("Stock = opening + received - issued. Record every movement in the Movements sheet.", "المتوفر = الافتتاحي + المستلم - المصروف. سجّل كل حركة في ورقة الحركة.")])
