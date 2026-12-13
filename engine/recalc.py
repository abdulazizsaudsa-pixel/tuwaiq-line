"""LibreOffice recalculation: returns a path to a recalculated COPY (cached values filled in)."""
import os, subprocess, shutil, tempfile, threading, glob
_lock = threading.Lock()
ERRS = ("#DIV/0!", "#N/A", "#NAME?", "#NULL!", "#NUM!", "#REF!", "#VALUE!", "Err:")


def recalc_copy(src, outdir, timeout=120):
    os.makedirs(outdir, exist_ok=True)
    with _lock:
        prof = tempfile.mkdtemp(prefix="lo_prof_")
        try:
            r = subprocess.run(["soffice", f"-env:UserInstallation=file://{prof}", "--headless", "--norestore", "--convert-to", "xlsx:Calc MS Excel 2007 XML",
                                "--outdir", outdir, src], capture_output=True, text=True, timeout=timeout)
        finally:
            shutil.rmtree(prof, ignore_errors=True)
    out = os.path.join(outdir, os.path.basename(src))
    if not os.path.exists(out): raise RuntimeError("recalc failed: " + (r.stderr or r.stdout)[:300])
    return out


def scan(recalced, original):
    """Return dict(formulas, errors[list], sheets)."""
    from openpyxl import load_workbook
    wf = load_workbook(original); wv = load_workbook(recalced, data_only=True)
    nf, errs = 0, []
    for ws in wf.worksheets:
        v = wv[ws.title]
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    nf += 1
                    val = v[c.coordinate].value
                    if isinstance(val, str) and val.startswith(ERRS): errs.append(f"{ws.title}!{c.coordinate}={val}")
    return dict(formulas=nf, errors=errs, sheets=[w.title for w in wf.worksheets])
