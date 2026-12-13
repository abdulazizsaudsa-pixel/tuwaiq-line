import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.recalc import recalc_copy, scan
d = sys.argv[1]; pat = sys.argv[2] if len(sys.argv) > 2 else "*"
for f in sorted(glob.glob(f"{d}/{pat}.xlsx")):
    rc = recalc_copy(f, d + "/rc")
    r = scan(rc, f)
    print(os.path.basename(f), r["formulas"], "errors:", len(r["errors"]), r["errors"][:4], flush=True)
