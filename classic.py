import json

INTEREST = {"AI": "interest_ai", "SE": "interest_se", "SEC": "interest_sec"}

# ---------- 1) بناء القواعد من tracks.json ----------
def build_rules(tracks):
    """كل قاعدة = (head, body) حيث body قائمة ذرّات (atoms)."""
    rules = []
    for t, spec in tracks.items():
        body = []
        for k, v in spec["admission"].items():
            if k.startswith("min_"):
                body.append(("ge", k[4:], v))          # ("ge","gpa",12)
            elif k == "required_courses":
                body += [("passed", c) for c in v]
        rules.append((("eligible", t), body))

        fbody = [("eligible", t)]
        for k, v in spec["fit"].items():
            attr = k[4:]
            if attr == "interest":
                attr = INTEREST[t]
            fbody.append(("ge", attr, v))
        rules.append((("recommended", t), fbody))
    return rules

# ---------- 2) تقييم ذرّة واحدة ----------
def status(atom, s, facts):
    """يرجع 'true' أو 'false' أو 'unknown' (قيمة مفقودة)."""
    if atom[0] == "ge":
        v = s.get(atom[1])
        if v is None:
            return "unknown"
        return "true" if v >= atom[2] else "false"
    if atom[0] == "passed":
        return "true" if atom[1] in s["passed"] else "false"
    return "true" if atom in facts else "false"       # eligible / recommended

# ---------- 3) Forward chaining ----------
def forward_chain(s, rules):
    facts, changed = set(), True
    while changed:
        changed = False
        for head, body in rules:
            if head in facts:
                continue
            if all(status(a, s, facts) == "true" for a in body):
                facts.add(head)
                changed = True
    return facts

# ---------- 4) Backward chaining (إثبات هدف واحد) ----------
def prove(goal, s, rules, facts_cache=None):
    if goal[0] in ("ge", "passed"):
        return status(goal, s, set()) == "true"
    for head, body in rules:
        if head == goal:
            return all(prove(a, s, rules) for a in body)
    return False

# ---------- 5) التبرير: لماذا فشلت القاعدة؟ ----------
def explain(s, rules, facts):
    lines = []
    for head, body in rules:
        if head in facts:
            lines.append(f"  [OK]   {head[0]}({head[1]})")
        else:
            blockers = []
            for a in body:
                st = status(a, s, facts)
                if st != "true":
                    blockers.append(f"{a[1:]} -> {st}")
            lines.append(f"  [FAIL] {head[0]}({head[1]})  because: " + "; ".join(blockers))
    return "\n".join(lines)

# ---------- 6) التشغيل ----------
def run(tracks, students):
    rules = build_rules(tracks)
    out, results = [], {}
    for s in students:
        facts = forward_chain(s, rules)
        el  = sorted(t for h, t in facts if h == "eligible")
        rec = sorted(t for h, t in facts if h == "recommended")
        results[s["id"]] = {"eligible": el, "recommended": rec}
        out.append(f"=== {s['id']} {s['name']} ({s['case']})")
        out.append(f"  eligible={el}  recommended={rec}")
        out.append(explain(s, rules, facts))
        out.append("")
    return results, "\n".join(out)

if __name__ == "__main__":
    tracks = json.load(open("data/tracks.json"))
    students = json.load(open("data/students.json"))
    results, log = run(tracks, students)
    print(log)
    import os; os.makedirs("outputs", exist_ok=True)
    open("outputs/classical_log.txt", "w").write(log)
    json.dump(results, open("outputs/classical_results.json", "w"), indent=2)