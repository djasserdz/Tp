import json, csv, os
import numpy as np

# ---------- دوال العضوية ----------
def trap(x, a, b, c, d):
    """شبه منحرف (a,b,c,d). المثلث = trap(x,a,b,b,c)."""
    x = np.asarray(x, dtype=float)
    up = np.ones_like(x) if b == a else (x - a) / (b - a)
    dn = np.ones_like(x) if d == c else (d - x) / (d - c)
    return np.clip(np.minimum(up, dn), 0, 1)

GRADE = {"low": (0, 0, 6, 10),  "medium": (6, 10, 10, 14), "high": (10, 14, 20, 20)}
INTR  = {"low": (0, 0, 3, 5),   "medium": (3, 5, 5, 7),    "high": (5, 7, 10, 10)}
OUT   = {"low": (0, 0, 20, 40), "medium": (30, 50, 50, 70), "high": (60, 80, 100, 100)}

INPUTS = {
    "AI":  ("math", "algorithms", "interest_ai"),
    "SE":  ("programming", "algorithms", "interest_se"),
    "SEC": ("networking", "programming", "interest_sec"),
}

# كل قاعدة: (شروط [(رقم المدخل, المجموعة)], مجموعة الإخراج)
# 0 = a (مهارة رئيسية) ، 1 = b (مهارة داعمة) ، 2 = i (اهتمام)
RULES = [
    ([(0, "high"), (1, "high"), (2, "high")],   "high"),    # R1
    ([(0, "high"), (2, "high")],                "high"),    # R2
    ([(0, "high"), (2, "low")],                 "medium"),  # R3
    ([(0, "medium"), (1, "medium")],            "medium"),  # R4
    ([(0, "medium"), (2, "high")],              "medium"),  # R5
    ([(0, "low")],                              "low"),     # R6
    ([(2, "low"), (1, "low")],                  "low"),     # R7
    ([(0, "high"), (1, "low")],                 "medium"),  # R8
    ([(0, "high"), (1, "high"), (2, "medium")], "high"),    # R9  (جديدة)
    ([(0, "high"), (2, "medium")],              "medium"),  # R10 (جديدة)
    ([(0, "medium")],                           "medium"),  # R11 (جديدة)
]

Y = np.linspace(0, 100, 1001)
MID = (10, 10, 5)   # قيم الاستبدال للمفقود (منتصف المقياس)

# ---------- 1) Fuzzification ----------
def fuzzify(vals):
    mu = []
    for k, v in enumerate(vals):
        sets = GRADE if k < 2 else INTR
        mu.append({t: float(trap(v, *p)) for t, p in sets.items()})
    return mu

# ---------- 2-4) تقييم القواعد + تجميع + defuzzification ----------
def fit_score(vals):
    mu = fuzzify(vals)
    agg = np.zeros_like(Y)
    fired = []
    for n, (conds, out) in enumerate(RULES, 1):
        w = min(mu[k][t] for k, t in conds)                      # AND = min
        if w > 0:
            fired.append((f"R{n}", round(w, 2), out))
        agg = np.maximum(agg, np.minimum(w, trap(Y, *OUT[out])))  # clip + max
    score = float((Y * agg).sum() / agg.sum()) if agg.sum() > 0 else 0.0  # centroid
    return score, fired

def label(score):
    return "low" if score < 40 else "medium" if score < 65 else "high"

def student_scores(s):
    res = {}
    for t, attrs in INPUTS.items():
        vals, imputed = [], []
        for k, a in enumerate(attrs):
            v = s.get(a)
            if v is None:
                v = MID[k]
                imputed.append(a)
            vals.append(v)
        sc, fired = fit_score(vals)
        res[t] = {"score": round(sc, 1), "label": label(sc),
                  "fired": fired, "imputed": imputed}
    return res

# ---------- فحص اكتمال قاعدة القواعد ----------
def coverage_check():
    """يرجع القيم التي لا تُطلق عندها أي قاعدة (المتوقع: قائمة فارغة)."""
    gaps = []
    for a in range(0, 21):
        for b in range(0, 21, 2):
            for i in range(0, 11):
                _, fired = fit_score((a, b, i))
                if not fired:
                    gaps.append((a, b, i))
    return gaps

# ---------- التشغيل ----------
if __name__ == "__main__":
    students = json.load(open("data/students.json"))
    os.makedirs("outputs", exist_ok=True)

    gaps = coverage_check()
    header = f"coverage gaps: {len(gaps)}\n"
    print(header)

    lines, rows = [header], []
    for s in students:
        r = student_scores(s)
        lines.append(f"=== {s['id']} {s['name']} ({s['case']})")
        for t, d in r.items():
            imp = f" [imputed: {d['imputed']}]" if d["imputed"] else ""
            lines.append(f"  {t:3s} score={d['score']:5.1f} ({d['label']}){imp}  rules={d['fired']}")

        ranked = sorted(r, key=lambda t: -r[t]["score"])
        top = r[ranked[0]]["score"]
        ties = [t for t in ranked if top - r[t]["score"] < 1.0]
        best = "/".join(ties) if top >= 40 else "none (all low)"
        lines.append(f"  -> best track: {best}\n")
        rows.append([s["id"], s["name"]] + [r[t]["score"] for t in INPUTS] + [best])

    log = "\n".join(lines)
    print(log)
    open("outputs/fuzzy_log.txt", "w").write(log)
    with open("outputs/fuzzy_scores.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "AI", "SE", "SEC", "best"])
        w.writerows(rows)