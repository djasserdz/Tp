import json, copy
from classic import build_rules, forward_chain

# ---------- تقييم ثلاثي القيم: true / false / unknown ----------
def st(atom, s):
    op = atom[0]
    if op in ("ge", "lt"):
        v = s.get(atom[1])
        if v is None:
            return "unknown"
        ok = v >= atom[2] if op == "ge" else v < atom[2]
        return "true" if ok else "false"
    if op == "passed":
        return "true" if atom[1] in s["passed"] else "false"

def admission_status(track, tracks, s):
    sts = []
    for k, v in tracks[track]["admission"].items():
        if k.startswith("min_"):
            sts.append(st(("ge", k[4:], v), s))
        elif k == "required_courses":
            sts += [st(("passed", c), s) for c in v]
    if "false" in sts:   return "refuted"      # فشل مؤكد
    if "unknown" in sts: return "unknown"      # لا نعرف
    return "satisfied"

# ---------- القواعد الافتراضية ----------
DEFAULTS = [
    {"name": "D1_SE_coder", "track": "SE",
     "prereq": [("ge", "programming", 14)],
     "exceptions": [("lt", "teamwork", 5)]},
    {"name": "D2_AI_math", "track": "AI",
     "prereq": [("ge", "math", 14), ("ge", "algorithms", 13)],
     "exceptions": [("lt", "interest_ai", 4)]},
    {"name": "D3_SEC_network", "track": "SEC",
     "prereq": [("ge", "networking", 13), ("ge", "programming", 12)],
     "exceptions": [("lt", "interest_sec", 4)]},
    {"name": "D4_AI_interest", "track": "AI",
     "prereq": [("ge", "interest_ai", 9)],
     "exceptions": [("lt", "math", 8)]},
]

def apply_defaults(s, tracks):
    """يرجع قائمة (rule, track, status, reason)."""
    out = []
    for d in DEFAULTS:
        n, t = d["name"], d["track"]
        if not all(st(a, s) == "true" for a in d["prereq"]):
            out.append((n, t, "n/a", "prerequisite not known true"))
            continue
        adm = admission_status(t, tracks, s)
        if adm == "refuted":
            out.append((n, t, "BLOCKED", "admission refuted"))
            continue
        exc = [a for a in d["exceptions"] if st(a, s) == "true"]
        if exc:
            out.append((n, t, "BLOCKED", f"exception {exc}"))
            continue
        note = "admission unknown (missing data)" if adm == "unknown" else "consistent"
        out.append((n, t, "TENTATIVE", note))
    return out

def run(tracks, students):
    rules = build_rules(tracks)
    lines = []
    for s in students:
        strict = sorted(t for h, t in forward_chain(s, rules) if h == "recommended")
        res = apply_defaults(s, tracks)
        tent = sorted({t for _, t, status, _ in res if status == "TENTATIVE"} - set(strict))
        lines.append(f"=== {s['id']} {s['name']} ({s['case']})")
        lines.append(f"  classical (firm) = {strict}   default (tentative) = {tent}")
        for n, t, status, why in res:
            if status != "n/a":
                lines.append(f"    {n:16s} -> {t:4s} {status:9s} {why}")
        lines.append("")
    return "\n".join(lines)

# ---------- اختبار المراجعة (belief revision) ----------
def revision_demo(tracks, students):
    hiba = next(s for s in students if s["id"] == "S10")
    before = [r for r in apply_defaults(hiba, tracks) if r[2] != "n/a"]
    new = copy.deepcopy(hiba); new["programming"] = 8     # معلومة جديدة
    after = [r for r in apply_defaults(new, tracks) if r[2] != "n/a"]
    return f"S10 BEFORE new info: {before}\nS10 AFTER programming=8: {after}"

if __name__ == "__main__":
    tracks = json.load(open("data/tracks.json"))
    students = json.load(open("data/students.json"))
    log = run(tracks, students) + "\n" + revision_demo(tracks, students)
    print(log)
    open("outputs/default_log.txt", "w").write(log)