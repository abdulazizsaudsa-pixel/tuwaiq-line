/* TUWAIQ front end: hash-routed SPA, talks to the real generation API. No fake data: every number shown comes from a built + recalculated workbook. */
(() => {
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const S = { lang: (() => { try { return localStorage.getItem("tq_lang") } catch (e) { } return null })() || (/^ar/i.test(navigator.language) ? "ar" : "en"), cfg: null,
  studio: { prompt: "", tpl: "", wbLang: null, wbTouched: false, detail: "standard", mode: "template" }, tplCache: {}, dispose: null };
const t = k => (I18N[S.lang] && I18N[S.lang][k]) ?? I18N.en[k] ?? k;
const PAL = ["#10b981", "#38bdf8", "#f59e0b", "#a78bfa", "#fb7185", "#94a3b8", "#2dd4bf", "#f472b6"];
const IC = {
  sheet: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M3 10h18M9 4v16"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 4 6v6c0 4.5 3.4 7.8 8 9 4.6-1.2 8-4.5 8-9V6z"/><path d="m8.5 12 2.5 2.5L16 9.5"/></svg>',
  chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>',
  edit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4L19 9l-4-4L4 16z"/></svg>',
  globe: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/></svg>',
  spark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18"/></svg>',
  dl: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11m0 0-4-4m4 4 4-4M5 20h14"/></svg>',
  star: '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="m12 2.8 2.8 5.9 6.4.8-4.7 4.4 1.2 6.4L12 17.2 6.3 20.3l1.2-6.4L2.8 9.5l6.4-.8z"/></svg>',
  arrow: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" class="arr"><path d="M5 12h14m-6-6 6 6-6 6"/></svg>'
};

/* ---------- helpers ---------- */
async function api(path, opt = {}) {
  let r;
  try { r = await fetch(path, { credentials: "same-origin", ...opt, headers: { ...(opt.body ? { "content-type": "application/json" } : {}), ...(opt.headers || {}) }, body: opt.body ? JSON.stringify(opt.body) : undefined }); }
  catch (e) { throw { code: "network" }; }
  let j = null; try { j = await r.json(); } catch (e) { }
  if (!r.ok) throw { code: (j && j.error) || "unknown", status: r.status, data: j };
  return j;
}
const errMsg = e => t("e_" + (e && e.code)) !== "e_" + (e && e.code) ? t("e_" + e.code) : (e && e.message) || t("e_unknown");
function toast(msg, bad) { const d = document.createElement("div"); d.className = "toast" + (bad ? " bad" : ""); d.textContent = msg; $("#toasts").append(d); setTimeout(() => d.remove(), 3200); }
function fmt(v, type, f) {
  if (v === null || v === undefined || v === "") return "";
  if (type === "date" || (typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v))) { const m = String(v).match(/^(\d{4})-(\d{2})-(\d{2})/); return m ? `${m[3]}/${m[2]}/${m[1]}` : String(v); }
  if (typeof v !== "number") return String(v);
  if (type === "pct") return Math.round(v * 100) + "%";
  if (type === "dec" || type === "mult") return v.toLocaleString("en-US", { maximumFractionDigits: 2 });
  return v.toLocaleString("en-US", { maximumFractionDigits: Math.abs(v) < 100 && !Number.isInteger(v) ? 2 : 0 });
}
const compact = v => { const a = Math.abs(v); return a >= 1e9 ? (v / 1e9).toFixed(1).replace(/\.0$/, "") + "B" : a >= 1e6 ? (v / 1e6).toFixed(1).replace(/\.0$/, "") + "M" : a >= 1e3 ? (v / 1e3).toFixed(1).replace(/\.0$/, "") + "k" : String(Math.round(v * 100) / 100); };
const niceMax = m => { if (m <= 0) return 1; const p = 10 ** Math.floor(Math.log10(m)), n = m / p; return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p; };
const colL = i => { let s = ""; i++; while (i > 0) { s = String.fromCharCode(65 + (i - 1) % 26) + s; i = Math.floor((i - 1) / 26); } return s; };
const tplName = id => { const x = (S.cfg.templates || []).find(z => z.id === id); return x ? x[S.lang].name : id; };

/* ---------- charts (SVG, animated, tooltips via <title>) ---------- */
function chartHTML(ch, mini) {
  const ser = ch.series || [], n = ch.labels.length, type = ch.type, W = 520, H = mini ? 120 : 270;
  const vals = ser.map(s => s.values.map(v => typeof v === "number" ? v : 0));
  const f = (v, s) => fmt(v, s && s.type), pc = ser[0] && ser[0].type === "pct", cp = v => pc ? Math.round(v * 100) + "%" : compact(v);
  if (type === "doughnut" || type === "pie") {
    const v = vals[0] || [], tot = v.reduce((a, b) => a + b, 0), R = 60, C = 2 * Math.PI * R; let acc = 0;
    const arcs = tot > 0 ? v.map((x, i) => { const len = x / tot * C, o = `<circle class="slice" cx="80" cy="80" r="${R}" fill="none" stroke="${PAL[i % PAL.length]}" stroke-width="${mini ? 24 : 26}" stroke-dasharray="${Math.max(len - 1.5, 0)} ${C}" stroke-dashoffset="${-acc}" transform="rotate(-90 80 80)" style="animation:fade .8s ${i * 90}ms both"><title>${esc(ch.labels[i])}: ${f(x, ser[0])}</title></circle>`; acc += len; return o; }).join("") : `<circle cx="80" cy="80" r="${R}" fill="none" stroke="rgba(255,255,255,.08)" stroke-width="26"/>`;
    const svg = `<svg viewBox="0 0 160 160" role="img" aria-label="${esc(ch.title)}">${arcs}${mini ? "" : `<text x="80" y="78" text-anchor="middle" style="font-size:20px;font-weight:800;fill:#f1f5f3">${compact(tot)}</text><text x="80" y="96" text-anchor="middle" style="font-size:10px">${esc(ser[0] ? ser[0].name : "")}</text>`}</svg>`;
    if (mini) return svg;
    return `<div class="donut-wrap">${svg}<div class="legend" style="flex-direction:column;gap:8px;margin:0">${ch.labels.map((l, i) => `<span><i style="background:${PAL[i % PAL.length]}"></i>${esc(l)} <b style="color:#f1f5f3">${f(v[i], ser[0])}</b> <small>(${tot ? Math.round(v[i] / tot * 100) : 0}%)</small></span>`).join("")}</div></div>`;
  }
  const flat = vals.flat(), stacked = ch.stacked, mx = niceMax(stacked ? Math.max(...ch.labels.map((_, i) => vals.reduce((a, s) => a + (s[i] || 0), 0)), 0) : Math.max(...flat, 0)), mn = Math.min(0, ...flat);
  const ml = mini ? 6 : (type === "hbar" ? 96 : 54), mr = 10, mt = 12, mb = mini ? 6 : (n > 7 && type !== "hbar" ? 62 : 36);
  const pw = W - ml - mr, ph = H - mt - mb, rng = (mx - mn) || 1;
  const y = v => mt + ph - (v - mn) / rng * ph;
  let g = "", body = "";
  if (!mini) for (let i = 0; i <= 4; i++) { const v = mn + rng * i / 4, yy = y(v); if (type === "hbar") { g += `<line class="gl" x1="${ml + pw * i / 4}" x2="${ml + pw * i / 4}" y1="${mt}" y2="${mt + ph}"/><text x="${ml + pw * i / 4}" y="${H - mb + 16}" text-anchor="middle">${cp(v)}</text>`; } else g += `<line class="gl" x1="${ml}" x2="${W - mr}" y1="${yy}" y2="${yy}"/><text x="${ml - 6}" y="${yy + 4}" text-anchor="end">${cp(v)}</text>`; }
  if (type === "line") {
    const px = i => ml + (n === 1 ? pw / 2 : pw * i / (n - 1));
    ser.forEach((s, k) => {
      const pts = vals[k].map((v, i) => [px(i), y(v)]), d = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(" "), c = PAL[k % PAL.length];
      let len = 0; for (let i = 1; i < pts.length; i++) len += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
      body += `<defs><linearGradient id="lg${k}${mini ? "m" : ""}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${c}" stop-opacity=".35"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></linearGradient></defs><path class="area" d="${d} L${pts[pts.length - 1][0]} ${y(Math.max(mn, 0))} L${pts[0][0]} ${y(Math.max(mn, 0))}Z" fill="url(#lg${k}${mini ? "m" : ""})"/><path class="ln" style="--len:${len + 5}" d="${d}" fill="none" stroke="${c}" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>`;
      if (!mini && n <= 24) body += pts.map((p, i) => `<circle cx="${p[0]}" cy="${p[1]}" r="3.2" fill="#0a1411" stroke="${c}" stroke-width="2"><title>${esc(ch.labels[i])} · ${esc(s.name)}: ${f(vals[k][i], s)}</title></circle>`).join("");
    });
    if (!mini) { const step = Math.ceil(n / 9); body += ch.labels.map((l, i) => i % step ? "" : `<text x="${px(i)}" y="${H - 12}" text-anchor="middle">${esc(String(l).slice(0, 10))}</text>`).join(""); }
  } else {
    const hb = type === "hbar", band = (hb ? ph : pw) / Math.max(n, 1), S_ = stacked ? 1 : Math.max(ser.length, 1), bw = Math.min(band * .72 / S_, 44), x0 = y(Math.max(mn, 0));
    ch.labels.forEach((l, i) => {
      let acc = 0;
      ser.forEach((s, k) => {
        const v = vals[k][i] || 0, c = PAL[(ch.colors ? 0 : 0) + k % PAL.length];
        const col = (ch.colorList && ch.colorList[k]) || c, st = stacked ? acc : 0; acc += v;
        const tip = `<title>${esc(l)}${ser.length > 1 ? " · " + esc(s.name) : ""}: ${f(v, s)}</title>`, dl = `style="animation-delay:${(i * 35 + k * 60)}ms"`;
        if (hb) { const by = mt + band * i + (band - bw * S_) / 2 + (stacked ? 0 : k * bw), xa = ml + (st - mn) / rng * pw, xb = ml + (st + v - mn) / rng * pw; body += `<rect class="barh" ${dl} x="${Math.min(xa, xb)}" y="${by}" width="${Math.max(Math.abs(xb - xa), 1)}" height="${bw}" rx="4" fill="${col}">${tip}</rect>`; if (!mini && n <= 10 && !stacked) body += `<text x="${xb + 5}" y="${by + bw / 2 + 4}">${cp(v)}</text>`; }
        else { const bx = ml + band * i + (band - bw * S_) / 2 + (stacked ? 0 : k * bw), ya = y(st + v), yb = y(st); body += `<rect class="bar" ${dl} x="${bx}" y="${Math.min(ya, yb)}" width="${bw}" height="${Math.max(Math.abs(yb - ya), 1)}" rx="4" fill="${col}">${tip}</rect>`; if (!mini && n <= 8 && ser.length === 1 && !stacked && v) body += `<text x="${bx + bw / 2}" y="${ya - 5}" text-anchor="middle">${cp(v)}</text>`; }
      });
      if (!mini) { const lab = esc(String(l).slice(0, hb ? 16 : 11)); if (hb) body += `<text x="${ml - 8}" y="${mt + band * i + band / 2 + 4}" text-anchor="end">${lab}</text>`; else { const cx = ml + band * i + band / 2; body += n > 7 ? `<text transform="translate(${cx} ${H - mb + 14}) rotate(-38)" text-anchor="end">${lab}</text>` : `<text x="${cx}" y="${H - mb + 18}" text-anchor="middle">${lab}</text>`; } }
    });
  }
  const leg = !mini && ser.length > 1 ? `<div class="legend">${ser.map((s, k) => `<span><i style="background:${PAL[k % PAL.length]}"></i>${esc(s.name)}</span>`).join("")}</div>` : "";
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(ch.title)}" preserveAspectRatio="xMidYMid meet" style="direction:ltr">${g}${body}</svg>${leg}`;
}

/* ---------- workbook preview ---------- */
function kpiHTML(sh) { return `<div class="kpi-row">${sh.kpis.map((k, i) => `<div class="kpi" style="animation-delay:${i * 60}ms"><span>${esc(k.label)}</span><b>${esc(fmt(k.value, k.type) || "–")}</b></div>`).join("")}</div>`; }
function tableHTML(sh, cur) {
  const cols = sh.cols;
  const head = `<thead><tr class="letters"><th></th>${cols.map((c, i) => `<th>${colL(i)}</th>`).join("")}</tr><tr class="hdr"><th></th>${cols.map(c => `<th class="${c.input ? "" : "calc"}" title="${esc(c.input ? t("input_col") : t("calc_col"))}">${esc(c.header)}${c.type === "money" && !/\(/.test(c.header) ? ` (${esc(cur)})` : ""}</th>`).join("")}</tr></thead>`;
  const body = sh.rows.map((r, ri) => `<tr><td class="rn">${ri + 7}</td>${r.map((v, i) => {
    const c = cols[i], num = typeof v === "number" || c.type === "money", s = fmt(v, c.type);
    let inner = esc(s);
    if (c.type === "pct" && typeof v === "number") inner = `<span class="pb" style="width:${Math.round(Math.min(v, 1) * 46)}px"></span>${esc(s)}`;
    return `<td class="${c.input ? "" : "calc"} ${num && c.type !== "text" ? "num" : ""} ${["date", "pct", "int"].includes(c.type) ? "ctr" : ""}">${inner}</td>`;
  }).join("")}</tr>`).join("");
  let tl = "";
  if (sh.gantt) {
    const ix = k => cols.findIndex(c => c.key === k), si = ix(sh.gantt.start), ei = ix(sh.gantt.end), di = ix(sh.gantt.done), ni = Math.max(0, cols.findIndex(c => ["task", "phase"].includes(c.key)));
    const rows = sh.rows.filter(r => r[si] && r[ei]).map(r => ({ n: r[ni], s: new Date(r[si]), e: new Date(r[ei]), p: di >= 0 && typeof r[di] === "number" ? r[di] : 0 }));
    if (rows.length) {
      const a = Math.min(...rows.map(r => +r.s)), b = Math.max(...rows.map(r => +r.e)), span = Math.max(b - a, 864e5);
      tl = `<div class="tl"><h4>${esc(t("gantt"))}</h4>${rows.map(r => `<div class="tl-r"><span title="${esc(r.n)}">${esc(r.n)}</span><div class="tl-t"><div class="tl-b" style="left:${(r.s - a) / span * 100}%;width:${Math.max((r.e - r.s + 864e5) / span * 100, 1.2)}%"><i style="width:${Math.round(r.p * 100)}%"></i></div></div></div>`).join("")}</div>`;
    }
  }
  const prm = sh.params && sh.params.length ? `<div class="params">${sh.params.map(p => `<div class="param">${esc(p.label)}<b>${esc(fmt(p.value, p.type))}</b></div>`).join("")}</div>` : "";
  return `${prm}<div class="sheet"><table>${head}<tbody>${body}</tbody></table></div><div class="legend2"><span><i style="background:#0f2a21"></i>${esc(t("input_col"))}</span><span><i style="background:#1e293b"></i>${esc(t("calc_col"))}</span></div>${tl}<p class="note">${esc(t("not_in_preview"))}</p>`;
}
function workbookHTML(pv, id) {
  const tabs = pv.sheets.map((s, i) => `<button class="tab ${i === 0 ? "on" : ""}" data-i="${i}" role="tab">${esc(s.name)}</button>`).join("");
  const panes = pv.sheets.map((s, i) => `<div class="pane" data-i="${i}" ${i ? "hidden" : ""}>${s.kind === "dashboard" ? kpiHTML(s) + `<div class="charts">${s.charts.map(c => `<div class="chart"><h4>${esc(c.title)}</h4>${chartHTML(c)}</div>`).join("")}</div>` : tableHTML(s, pv.currency)}</div>`).join("");
  return `<div class="glass wbk" id="${id}"><div class="tabs" role="tablist">${tabs}</div><div class="wb-body">${panes}</div></div>`;
}
function bindTabs(root) {
  $$(".tab", root).forEach(b => b.onclick = () => { $$(".tab", root).forEach(x => x.classList.toggle("on", x === b)); $$(".pane", root).forEach(p => { p.hidden = p.dataset.i !== b.dataset.i; if (!p.hidden) { const c = $$(".chart", p); c.forEach(x => { const s = x.innerHTML; x.innerHTML = s; }); } }); });
}

/* ---------- shell ---------- */
function shell() {
  document.documentElement.lang = S.lang; document.documentElement.dir = S.lang === "ar" ? "rtl" : "ltr";
  const route = (location.hash.replace(/^#\/?/, "").split("/")[0]) || "";
  $("#links").innerHTML = [["", "nav_home"], ["studio", "nav_studio"], ["templates", "nav_templates"], ["projects", "nav_projects"]].map(([r, k]) => `<a href="#/${r}" class="${route === r || (route === "result" && r === "studio") ? "on" : ""}">${t(k)}</a>`).join("");
  $$("#langseg button").forEach(b => b.classList.toggle("on", b.dataset.l === S.lang));
  $("#foot").textContent = "© " + new Date().getFullYear() + "  " + t("foot"); $("#anon").textContent = t("anon_note");
  const ai = S.cfg && S.cfg.ai_enabled; $("#modepill").innerHTML = `<span class="dot ${ai ? "" : "off"}"></span>${esc(ai ? t("mode_badge_ai") : t("mode_badge_tpl"))}`;
  $("#modepill").title = ai ? t("eng_ai_note") : t("eng_tpl_note");
}

/* ---------- home ---------- */
function renderHome(v) {
  const ex = [t("ex_construction"), t("ex_wedding"), t("ex_personal"), t("ex_business")];
  const feats = [["f1", IC.sheet, "b3"], ["f2", IC.check, "b3"], ["f3", IC.chart, "b2"], ["f4", IC.edit, "b2"], ["f5", IC.globe, "b2"], ["f6", IC.spark, "b6"]];
  v.innerHTML = `
  <section class="wrap hero">
    <div>
      <span class="kick"><span class="dot"></span>${t("hero_kicker")}</span>
      <h1 dir="ltr" style="margin-top:18px;text-align:start">${t("hero_h1a")}<br><span class="g">${t("hero_h1b")}</span></h1>
      <p class="tag">${t("hero_tag")}</p>
      <p class="ar">${S.lang === "ar" ? t("hero_ar") : "حوّل أفكارك إلى خطط Excel جاهزة بالذكاء الاصطناعي."}</p>
      <p class="desc">${t("hero_desc")}</p>
      <div class="cta"><a class="btn pri lg" href="#/studio">${t("cta_start")} ${IC.arrow}</a><a class="btn lg" href="#/templates" id="how">${t("cta_how")}</a></div>
      <div class="hstats"><div><b>${S.cfg.templates.length}</b><span>${t("stat_tpl")}</span></div><div><b>0</b><span>${S.lang === "ar" ? "أخطاء معادلات قبل التسليم" : "formula errors before delivery"}</span></div><div><b>AR · EN</b><span>${t("stat_lang")}</span></div></div>
    </div>
    <div class="scene-wrap" id="scene"><div class="orb a"></div><div class="orb b"></div><span class="illus">${t("illustrative")}</span>
      <div class="scene"><div class="stack" data-s="0">
        <div class="plate p1"><span class="cap">01 · prompt</span><div class="prompt-t"></div></div>
        <div class="plate p2"><span class="cap">02 · workbook</span><div class="cells">${Array.from({ length: 45 }, (_, i) => `<i class="${i < 5 ? "h" : ""}"></i>`).join("")}</div></div>
        <div class="plate p3"><span class="cap">03 · dashboard</span><div class="kpis3" style="margin-top:28px"><b></b><b></b><b></b></div><div class="mini-bars">${[40, 62, 48, 80, 66, 92, 74].map(h => `<i style="--h:${h}%"></i>`).join("")}</div></div>
      </div></div>
      <div class="flow"><span>${S.lang === "ar" ? "وصف" : "Describe"}</span><span>${S.lang === "ar" ? "جدول" : "Sheet"}</span><span>${S.lang === "ar" ? "لوحة" : "Dashboard"}</span></div>
    </div>
  </section>
  <section class="wrap sec"><div class="sec-h"><span class="kick">TUWAIQ</span><h2>${t("f_h")}</h2><p>${t("f_sub")}</p></div>
    <div class="bento">${feats.map(([k, ic, sp], i) => `<div class="glass hov ${sp === "b6" ? "" : sp}" ${sp === "b6" ? 'style="grid-column:span 6"' : ""}><div class="ico">${ic}</div><h3>${t(k + "_h")}</h3><p class="mu">${t(k + "_p")}</p></div>`).join("")}</div></section>
  <section class="wrap sec"><div class="sec-h"><h2>${t("how_h")}</h2></div>
    <div class="steps">${[1, 2, 3].map(i => `<div class="glass hov step"><h3>${t("how" + i)}</h3><p class="mu">${t("how" + i + "p")}</p></div>`).join("")}</div></section>
  <section class="wrap sec"><div class="row" style="justify-content:space-between;margin-bottom:24px"><h2>${t("tpl_h")}</h2><a class="btn" href="#/templates">${t("tpl_all")} ${IC.arrow}</a></div><div class="grid" id="homegrid"></div></section>
  <section class="wrap"><div class="glass cta-final"><h2>${t("cta_final_h")}</h2><p class="mu">${t("cta_final_p")}</p><a class="btn pri lg" href="#/studio">${t("cta_start")} ${IC.arrow}</a></div></section>`;
  S.dispose = window.mountHero($("#scene"), ex);
  tplGrid($("#homegrid"), S.cfg.templates.slice(0, 4));
}

/* ---------- templates ---------- */
async function tplPreview(id) {
  const k = id + S.lang; if (S.tplCache[k]) return S.tplCache[k];
  return S.tplCache[k] = api(`/api/templates/${id}/preview?lang=${S.lang}`);
}
function thumb(pv) {
  const d = pv.sheets.find(s => s.kind === "dashboard"); if (!d) return "";
  const ch = d.charts[0];
  return `<div class="thumb-k">${d.kpis.slice(0, 3).map(k => `<b>${esc(compact(typeof k.value === "number" ? k.value : 0) || "")}</b>`).join("")}</div>${ch ? `<div class="thumb-c ${ch.type === "doughnut" ? "dn" : ""}">${chartHTML(ch, true)}</div>` : ""}`;
}
let favs = [];
function tplGrid(el, list) {
  el.innerHTML = list.map(x => `<article class="glass hov tpl" tabindex="0" role="button" data-id="${x.id}" aria-label="${esc(x[S.lang].name)}"><button class="star ${favs.includes(x.id) ? "on" : ""}" data-fav="${x.id}" aria-label="${t("fav")}">${IC.star}</button><div class="tpl-top"><div class="skel" style="height:100%"></div></div><div class="tpl-body"><span class="cat">${esc(t("c_" + x.cat))}</span><h3>${esc(x[S.lang].name)}</h3><p class="mu sm">${esc(x[S.lang].desc)}</p></div></article>`).join("");
  list.forEach(x => { const card = $(`.tpl[data-id="${x.id}"]`, el); tplPreview(x.id).then(r => { $(".tpl-top", card).innerHTML = thumb(r.preview); }).catch(() => { $(".tpl-top", card).innerHTML = `<p class="mu sm">${esc(t("e_unknown"))}</p>`; }); });
  $$(".tpl", el).forEach(c => { const open = () => openTpl(c.dataset.id); c.onclick = e => { if (e.target.closest(".star")) return; open(); }; c.onkeydown = e => { if (e.key === "Enter") open(); }; });
  $$(".star", el).forEach(b => b.onclick = async e => { e.stopPropagation(); try { const r = await api("/api/favorites/" + b.dataset.fav, { method: "POST" }); b.classList.toggle("on", r.favorite); favs = r.favorite ? [...favs, b.dataset.fav] : favs.filter(f => f !== b.dataset.fav); toast(t("toast_fav")); } catch (er) { toast(errMsg(er), 1); } });
}
async function openTpl(id) {
  const x = S.cfg.templates.find(z => z.id === id), m = document.createElement("div"); m.className = "mask";
  m.innerHTML = `<div class="glass modal" role="dialog" aria-modal="true"><div class="modal-h"><div><span class="badge">${esc(t("c_" + x.cat))}</span><h2 style="font-size:30px;margin-top:10px">${esc(x[S.lang].name)}</h2><p class="mu">${esc(x[S.lang].desc)}</p></div><button class="x" aria-label="close">✕</button></div><div id="tp"><div class="row" style="padding:40px"><span class="spinner"></span><span class="mu">${t("loading_preview")}</span></div></div><div class="row" style="margin-top:18px"><button class="btn pri" id="use">${t("use_tpl")} ${IC.arrow}</button></div></div>`;
  document.body.append(m); const close = () => m.remove(); $(".x", m).onclick = close; m.onclick = e => { if (e.target === m) close(); }; document.addEventListener("keydown", function k(e) { if (e.key === "Escape") { close(); document.removeEventListener("keydown", k); } });
  $("#use", m).onclick = () => { S.studio.tpl = id; S.studio.prompt = S.studio.prompt || x[S.lang].name; close(); location.hash = "#/studio"; };
  try { const r = await tplPreview(id); $("#tp", m).innerHTML = `<p class="note" style="margin:0 0 10px">${esc(t("preview_note"))} · ${r.stats.formulas} ${t("f_formulas")} · ${r.stats.sheets} ${t("f_sheets")}</p>` + workbookHTML(r.preview, "tpwb"); bindTabs($("#tpwb", m)); } catch (e) { $("#tp", m).innerHTML = `<div class="err">${esc(errMsg(e))}</div>`; }
}
async function renderTemplates(v) {
  try { favs = (await api("/api/projects")).favorites; } catch (e) { }
  const cats = [...new Set(S.cfg.templates.map(x => x.cat))];
  v.innerHTML = `<div class="wrap page"><div class="page-h"><h1>${t("tpl_page_h")}</h1><p>${t("tpl_page_sub")}</p></div><div class="chips" id="cc" style="margin-bottom:22px"><button class="chip on" data-c="">${t("tpl_all")}</button>${cats.map(c => `<button class="chip" data-c="${c}">${esc(t("c_" + c))}</button>`).join("")}</div><div class="grid" id="tg"></div></div>`;
  const draw = c => tplGrid($("#tg"), S.cfg.templates.filter(x => !c || x.cat === c));
  draw(""); $$("#cc .chip").forEach(b => b.onclick = () => { $$("#cc .chip").forEach(x => x.classList.toggle("on", x === b)); draw(b.dataset.c); });
}

/* ---------- studio + build ---------- */
function renderStudio(v) {
  const st = S.studio; if (!st.wbLang) st.wbLang = S.lang;
  const keys = ["construction", "wedding", "personal", "hr", "business", "project"];
  const left = S.cfg.monthly_limit - S.cfg.used;
  v.innerHTML = `<div class="wrap page"><div class="page-h"><span class="kick">${t("nav_studio")}</span><h1>${t("studio_h")}</h1><p>${t("studio_sub")}</p></div>
  <div class="studio"><div class="glass panel">
    <textarea class="ta" id="prompt" maxlength="2000" placeholder="${esc(t("studio_ph"))}" aria-label="${esc(t("studio_h"))}">${esc(st.prompt)}</textarea>
    <div class="row" style="justify-content:space-between;margin-top:10px"><span class="note" id="cnt" style="margin:0"></span><span class="note" style="margin:0">${left} ${t("usage_left")}</span></div>
    <span class="lab">${t("examples")}</span><div class="chips">${keys.map(k => `<button class="chip" data-ex="${k}">${t("ex_" + k + "_s")}</button>`).join("")}</div>
    <div id="err"></div>
    <div class="row" style="margin-top:24px"><button class="btn pri lg" id="gen">${IC.spark.replace("<svg", '<svg width="20" height="20"')} ${t("generate")}</button></div>
  </div>
  <div class="glass panel">
    <span class="lab" style="margin-top:0">${t("plan_type")}</span><select class="sel" id="tpl"><option value="">${t("plan_auto")}</option>${S.cfg.templates.map(x => `<option value="${x.id}" ${st.tpl === x.id ? "selected" : ""}>${esc(x[S.lang].name)}</option>`).join("")}</select>
    <span class="lab">${t("wb_lang")}</span><div class="seg full" id="wl"><button data-v="en" class="${st.wbLang === "en" ? "on" : ""}">English</button><button data-v="ar" class="${st.wbLang === "ar" ? "on" : ""}">العربية</button></div>
    <span class="lab">${t("detail")}</span><div class="seg full" id="dt">${["basic", "standard", "advanced"].map(d => `<button data-v="${d}" class="${st.detail === d ? "on" : ""}">${t("d_" + d)}</button>`).join("")}</div>
    <span class="lab">${t("engine")}</span><div class="seg full" id="en"><button data-v="template" class="${st.mode === "template" ? "on" : ""}">${t("eng_tpl")}</button><button data-v="ai" ${S.cfg.ai_enabled ? "" : "disabled"} class="${st.mode === "ai" ? "on" : ""}" title="${S.cfg.ai_enabled ? "" : esc(t("eng_ai_off"))}">${t("eng_ai")}</button></div>
    <p class="note" id="ennote"></p>
  </div></div></div>`;
  const ta = $("#prompt"), upd = () => { $("#cnt").textContent = ta.value.length + " / 2000 " + t("chars"); $("#ennote").textContent = st.mode === "ai" ? t("eng_ai_note") : t("eng_tpl_note") + (S.cfg.ai_enabled ? "" : " " + t("eng_ai_off") + "."); };
  ta.oninput = () => { st.prompt = ta.value; if (!st.wbTouched) { st.wbLang = /[؀-ۿ]/.test(ta.value) ? "ar" : (ta.value ? "en" : S.lang); $$("#wl button").forEach(b => b.classList.toggle("on", b.dataset.v === st.wbLang)); } upd(); };
  upd();
  $$("[data-ex]").forEach(b => b.onclick = () => { ta.value = t("ex_" + b.dataset.ex); st.prompt = ta.value; st.tpl = b.dataset.ex; $("#tpl").value = st.tpl; if (!st.wbTouched) { st.wbLang = S.lang; $$("#wl button").forEach(x => x.classList.toggle("on", x.dataset.v === st.wbLang)); } upd(); ta.focus(); });
  $("#tpl").onchange = e => st.tpl = e.target.value;
  [["wl", "wbLang"], ["dt", "detail"], ["en", "mode"]].forEach(([id, k]) => $$("#" + id + " button").forEach(b => b.onclick = () => { if (b.disabled) return; st[k] = b.dataset.v; if (k === "wbLang") st.wbTouched = true; $$("#" + id + " button").forEach(x => x.classList.toggle("on", x === b)); upd(); }));
  $("#gen").onclick = () => startBuild({ prompt: ta.value.trim(), lang: st.wbLang, detail: st.detail, template: st.tpl || undefined, mode: st.mode }, "studio");
}
function buildScreen(v, titleKey) {
  const names = ["analyze", "structure", "formulas", "dashboard", "verify", "package"];
  v.innerHTML = `<div class="wrap page"><div class="glass build"><h2>${t(titleKey || "build_h")}</h2><div class="bar-prog"><i id="pg"></i></div><div id="sts">${names.map((n, i) => `<div class="st" data-s="${n}"><div class="n">${i + 1}</div><div><b>${t("st_" + n)}</b><span>${t("st_" + n + "_s")}</span></div><span class="t"></span></div>`).join("")}</div><div id="berr"></div></div></div>`;
  $$(".st")[0].classList.add("act");
  return names;
}
async function pollJob(jid, names, signal) {
  const done = new Set();
  const paint = j => { names.forEach((n, i) => { const el = $(`.st[data-s="${n}"]`); if (!el) return; const d = j.stages && j.stages[n]; el.classList.toggle("done", !!d); if (d) { done.add(n); $(".t", el).textContent = d.t.toFixed(2) + "s"; } const first = names.find(x => !(j.stages && j.stages[x])); el.classList.toggle("act", n === first && j.status !== "done"); }); $("#pg") && ($("#pg").style.width = (done.size / names.length * 100) + "%"); };
  for (let i = 0; i < 400; i++) {
    if (signal.stop) return null;
    const j = await api("/api/jobs/" + jid); paint(j);
    if (j.status === "done") { await new Promise(r => setTimeout(r, 450)); return j; }
    if (j.status === "error") throw { code: "build", message: j.error };
    await new Promise(r => setTimeout(r, 250));
  }
  throw { code: "timeout", message: "Timed out" };
}
async function startBuild(req, from, editJob) {
  const v = $("#view"), sig = { stop: false }; S.dispose = () => { sig.stop = true; };
  if (!editJob) {
    if (req.prompt.length < 3) { $("#err").innerHTML = `<div class="err">${esc(t("e_prompt_too_short"))}</div>`; return; }
    $("#gen") && ($("#gen").disabled = true);
  }
  let names;
  try {
    let jid;
    if (editJob) { jid = editJob; } else { const r = await api("/api/generate", { method: "POST", body: req }); jid = r.job; S.cfg.used++; }
    names = buildScreen(v, editJob ? "rebuilding" : "build_h");
    const j = await pollJob(jid, names, sig);
    if (j) { location.hash = "#/result/" + j.project_id + (editJob ? "" : "?new=1"); if (editJob) route(); }
  } catch (e) {
    if (!$("#sts")) { $("#gen") && ($("#gen").disabled = false); $("#err").innerHTML = `<div class="err">${esc(errMsg(e))}</div>`; return; }
    $("#berr").innerHTML = `<div class="err"><b>${t("err_h")}</b><br>${esc(errMsg(e))}</div><div class="row" style="margin-top:16px"><a class="btn pri" href="#/studio">${t("back_studio")}</a></div>`;
    $$(".st.act").forEach(x => x.classList.remove("act"));
  }
}

/* ---------- result ---------- */
async function renderResult(v, id, isNew) {
  v.innerHTML = `<div class="wrap page"><div class="row" style="padding:60px 0"><span class="spinner"></span><span class="mu">${t("loading")}</span></div></div>`;
  let d; try { d = await api("/api/projects/" + id); } catch (e) { v.innerHTML = `<div class="wrap page"><div class="err">${esc(e.code === "not_found" ? t("not_found") : errMsg(e))}</div><p style="margin-top:16px"><a class="btn" href="#/studio">${t("back_studio")}</a></p></div>`; return; }
  const p = d.project, pv = d.preview, m = d.meta, s = p.stats;
  v.innerHTML = `<div class="wrap page">
    <div class="res-h"><div><span class="badge ${p.engine === "ai" ? "ai" : ""}">${p.engine === "ai" ? t("engine_label_ai") : t("engine_label_tpl")}</span> <span class="badge">${esc(tplName(m.template))}</span><h1 style="margin-top:12px">${esc(p.title)}</h1></div>
      <div class="acts"><a class="btn pri" id="dl" href="/api/projects/${id}/download" download>${IC.dl} ${t("download")}</a><button class="btn" id="pvb">${t("preview")}</button><button class="btn" id="edb">${t("edit")}</button><button class="btn" id="rgb" title="${esc(t("regen_note"))}">${t("regen")}</button><button class="btn ${p.saved ? "" : "pri"}" id="svb" ${p.saved ? "disabled" : ""}>${p.saved ? "✓ " + t("saved") : t("save")}</button></div></div>
    <div class="stats"><div class="stat"><b>${s.formulas}</b><span>${t("f_formulas")}</span></div><div class="stat"><b>${s.sheets}</b><span>${t("f_sheets")}</span></div><div class="stat"><b>${s.charts}</b><span>${t("f_charts")}</span></div><div class="stat"><b>${Math.max(1, Math.round(s.size / 1024))}</b><span>${t("f_size")}</span></div><div class="stat"><b>${s.seconds}</b><span>${t("f_secs")}</span></div><div class="stat" style="border-color:rgba(52,211,153,.4)"><b style="color:var(--em2);font-size:15px;margin-top:2px">✓ ${t("verified")}</b><span>${s.sheet_names.map(esc).join(" · ")}</span></div></div>
    ${m.matched === false && p.engine === "template" ? `<div class="warn">${t("matched_no")}</div>` : ""}
    <div id="wbhost">${workbookHTML(pv, "wb")}</div><p class="note">${t("preview_note")}</p></div>`;
  bindTabs($("#wb"));
  $("#pvb").onclick = () => $("#wb").scrollIntoView({ behavior: "smooth", block: "start" });
  $("#svb").onclick = async () => { try { await api(`/api/projects/${id}/save`, { method: "POST" }); $("#svb").disabled = true; $("#svb").classList.remove("pri"); $("#svb").textContent = "✓ " + t("saved"); toast(t("toast_saved")); } catch (e) { toast(errMsg(e), 1); } };
  $("#rgb").onclick = () => startBuild({ prompt: p.prompt, lang: p.lang, detail: p.detail, template: m.template, mode: p.engine === "ai" ? "ai" : "template" }, "result");
  $("#edb").onclick = () => openEdit(id, p);
}
async function openEdit(id, p) {
  const mk = document.createElement("div"); mk.className = "mask"; mk.innerHTML = `<div class="glass modal"><div class="row" style="padding:40px"><span class="spinner"></span></div></div>`; document.body.append(mk);
  let g; try { g = await api(`/api/projects/${id}/grid`); } catch (e) { mk.remove(); toast(errMsg(e), 1); return; }
  const data = JSON.parse(JSON.stringify(g.sheets)); let cur = 0; const close = () => mk.remove();
  const val = (c, v) => c.type === "pct" && typeof v === "number" ? Math.round(v * 10000) / 100 : (v ?? "");
  function draw() {
    const sh = data[cur], m = $(".modal", mk);
    m.innerHTML = `<div class="modal-h"><div><h2 style="font-size:28px">${t("edit_h")}</h2><p class="mu">${t("edit_sub")}</p></div><button class="x" id="cl">✕</button></div>
      <div class="tabs" style="border-radius:12px;margin-bottom:14px">${data.map((s, i) => `<button class="tab ${i === cur ? "on" : ""}" data-i="${i}">${esc(s.name)}</button>`).join("")}</div>
      ${sh.params.length ? `<span class="lab" style="margin-top:0">${t("settings")}</span><div class="pgrid">${sh.params.map((q, i) => `<div><label>${esc(q.label)}</label><input data-p="${i}" type="${q.type === "date" ? "date" : "number"}" step="any" value="${q.type === "pct" ? Math.round(q.value * 10000) / 100 : esc(q.value ?? "")}"></div>`).join("")}</div>` : ""}
      <div class="eg"><table><thead><tr>${sh.cols.map(c => `<th>${esc(c.header)}</th>`).join("")}<th></th></tr></thead><tbody>${sh.rows.map((r, ri) => `<tr>${sh.cols.map(c => `<td>${c.opts ? `<select data-r="${ri}" data-k="${c.key}"><option></option>${c.opts.map(o => `<option ${String(r[c.key]) === String(o) ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>` : `<input data-r="${ri}" data-k="${c.key}" type="${c.type === "date" ? "date" : ["num", "dec", "money", "pct", "int"].includes(c.type) ? "number" : "text"}" step="any" value="${esc(val(c, r[c.key]))}">`}</td>`).join("")}<td><button class="rm" data-rm="${ri}" aria-label="remove">✕</button></td></tr>`).join("")}</tbody></table></div>
      <div class="row" style="margin-top:16px"><button class="btn sm" id="ar" ${sh.rows.length >= sh.max_rows ? "disabled" : ""}>+ ${t("add_row")}</button><span class="sp"></span><button class="btn" id="cn">${t("cancel")}</button><button class="btn pri" id="ap">${t("apply")}</button></div>`;
    $("#cl", m).onclick = $("#cn", m).onclick = close;
    $$(".tab", m).forEach(b => b.onclick = () => { cur = +b.dataset.i; draw(); });
    $$("[data-p]", m).forEach(i => i.oninput = () => { const q = sh.params[+i.dataset.p]; q.value = q.type === "date" ? i.value : (i.value === "" ? null : (q.type === "pct" ? +i.value / 100 : +i.value)); });
    $$("[data-r]", m).forEach(i => i.oninput = i.onchange = () => { const c = sh.cols.find(x => x.key === i.dataset.k), r = sh.rows[+i.dataset.r]; let x = i.value; if (x === "") delete r[c.key]; else r[c.key] = ["num", "dec", "money", "int"].includes(c.type) ? +x : c.type === "pct" ? +x / 100 : x; });
    $$("[data-rm]", m).forEach(b => b.onclick = () => { sh.rows.splice(+b.dataset.rm, 1); draw(); });
    $("#ar", m).onclick = () => { sh.rows.push({}); draw(); const l = $$(".eg tbody tr", m).pop(); l && $("input", l).focus(); };
    $("#ap", m).onclick = async () => { try { const r = await api(`/api/projects/${id}/grid`, { method: "PUT", body: { sheets: data.map(s => ({ id: s.id, rows: s.rows, params: s.params.map(q => ({ key: q.key, value: q.value })) })) } }); close(); startBuild(null, "result", r.job); } catch (e) { toast(errMsg(e), 1); } };
  }
  draw(); mk.onclick = e => { if (e.target === mk) close(); };
}

/* ---------- my projects ---------- */
async function renderProjects(v) {
  v.innerHTML = `<div class="wrap page"><div class="row" style="padding:60px 0"><span class="spinner"></span></div></div>`;
  let d; try { d = await api("/api/projects"); } catch (e) { v.innerHTML = `<div class="wrap page"><div class="err">${esc(errMsg(e))}</div></div>`; return; }
  favs = d.favorites; const u = d.usage, pct = Math.min(u.used / u.limit, 1), R = 22, C = 2 * Math.PI * R, mx = Math.max(1, ...u.history.map(h => h.n));
  v.innerHTML = `<div class="wrap page"><div class="res-h"><div class="page-h" style="margin:0"><h1>${t("dash_h")}</h1><p>${t("dash_sub")}</p></div><a class="btn pri lg" href="#/studio">+ ${t("new_project")}</a></div>
    <div class="kgrid"><div class="glass kcard"><span>${t("s_projects")}</span><b>${d.projects.length}</b></div><div class="glass kcard"><span>${t("s_files")}</span><b>${d.projects.length}</b></div>
      <div class="glass kcard"><span>${t("s_usage")}</span><b>${u.used}<small style="font-size:16px;color:var(--mu)"> / ${u.limit}</small></b><svg class="ring" viewBox="0 0 56 56"><circle cx="28" cy="28" r="${R}" fill="none" stroke="rgba(255,255,255,.1)" stroke-width="6"/><circle cx="28" cy="28" r="${R}" fill="none" stroke="#10b981" stroke-width="6" stroke-linecap="round" stroke-dasharray="${C * pct} ${C}" transform="rotate(-90 28 28)"/></svg></div>
      <div class="glass kcard"><span>${t("s_favs")}</span><b>${d.favorites.length}</b></div></div>
    <div class="studio" style="grid-template-columns:1.6fr 1fr"><div class="plist" id="pl">${d.projects.length ? d.projects.map(p => `<div class="glass hov pitem"><div class="pic">${IC.sheet}</div><div><b>${esc(p.title)}</b><div class="mu sm">${esc(tplName(p.template))} · ${p.stats.formulas} ${t("f_formulas")} · ${p.engine === "ai" ? t("engine_label_ai") : t("engine_label_tpl")} · ${t("updated")} ${esc(p.updated.slice(0, 10))}</div></div><div class="acts"><a class="btn sm pri" href="#/result/${p.id}">${t("open")}</a><a class="btn sm" href="/api/projects/${p.id}/download" download>${IC.dl}</a><button class="btn sm danger" data-del="${p.id}">${t("delete")}</button></div></div>`).join("") : `<div class="glass empty"><h3>${t("no_projects")}</h3><p>${t("no_projects_p")}</p><a class="btn pri" style="margin-top:18px" href="#/studio">${t("new_project")}</a></div>`}</div>
    <div style="display:grid;gap:16px;align-content:start"><div class="glass panel"><h3>${t("s_favs")}</h3>${d.favorites.length ? `<div class="chips" style="margin-top:10px">${d.favorites.map(f => `<a class="chip on" href="#/templates">${esc(tplName(f))}</a>`).join("")}</div>` : `<p class="mu sm">${t("no_favs")}</p>`}</div>
    <div class="glass panel"><h3>${t("usage_hist")}</h3><div class="hist">${u.history.slice().reverse().map(h => `<div><i style="height:${Math.round(h.n / mx * 70) + 3}px" title="${h.n}"></i>${esc(h.month.slice(2))}</div>`).join("") || `<span class="mu sm">–</span>`}</div></div></div></div></div>`;
  $$("[data-del]").forEach(b => b.onclick = async () => { if (!confirm(t("confirm_del"))) return; try { await api("/api/projects/" + b.dataset.del, { method: "DELETE" }); toast(t("toast_deleted")); renderProjects(v); } catch (e) { toast(errMsg(e), 1); } });
}

/* ---------- router ---------- */
async function route() {
  if (S.dispose) { S.dispose(); S.dispose = null; }
  document.querySelectorAll(".mask").forEach(x => x.remove());
  if (!S.cfg) { try { S.cfg = await api("/api/config"); } catch (e) { $("#view").innerHTML = `<div class="wrap page"><div class="err">${esc(errMsg(e))}</div></div>`; return; } }
  shell(); $("#links").classList.remove("open");
  const [path, q] = location.hash.replace(/^#\/?/, "").split("?"), seg = path.split("/"), v = $("#view");
  v.className = ""; void v.offsetWidth; v.className = "view"; window.scrollTo(0, 0);
  if (seg[0] === "studio") renderStudio(v);
  else if (seg[0] === "templates") renderTemplates(v);
  else if (seg[0] === "projects") renderProjects(v);
  else if (seg[0] === "result" && /^[0-9a-f]{32}$/.test(seg[1] || "")) renderResult(v, seg[1], /new=1/.test(q || ""));
  else renderHome(v);
}
$("#langseg").onclick = e => { const b = e.target.closest("button"); if (!b) return; S.lang = b.dataset.l; S.studio.wbLang = S.studio.wbTouched ? S.studio.wbLang : S.lang; try { localStorage.setItem("tq_lang", S.lang); } catch (er) { } route(); };
$("#burger").onclick = () => $("#links").classList.toggle("open");
document.addEventListener("pointermove", e => { const c = e.target.closest && e.target.closest(".hov"); if (c) { const r = c.getBoundingClientRect(); c.style.setProperty("--mx", (e.clientX - r.left) + "px"); c.style.setProperty("--my", (e.clientY - r.top) + "px"); } });
window.addEventListener("hashchange", route);
route();
})();
