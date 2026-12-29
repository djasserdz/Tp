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
def prove(goal, s, rules, cache=None, visiting=None):
    if goal[0] in ("ge", "passed"):
        return status(goal, s, set()) == "true"
    if cache is None:
        cache = {}
    if goal in cache:
        return cache[goal]
    if visiting is None:
        visiting = set()
    if goal in visiting:
        return False
    visiting.add(goal)
    for head, body in rules:
        if head == goal and all(prove(a, s, rules, cache, visiting) for a in body):
            visiting.remove(goal)
            cache[goal] = True
            return True
    visiting.remove(goal)
    cache[goal] = False
    return False

# ---------- 5) التبرير ثلاثي القيم: لماذا فشلت القاعدة؟ ----------
def atom_name(atom):
    if atom[0] == "ge":
        return f"{atom[1]} >= {atom[2]}"
    if atom[0] == "passed":
        return f"passed({atom[1]})"
    return f"{atom[0]}({atom[1]})"

def atom_status(atom, s, rules, cache=None):
    if atom[0] in ("ge", "passed"):
        return status(atom, s, set())
    if cache is None:
        cache = {}
    if atom in cache:
        return cache[atom]
    values = []
    for head, body in rules:
        if head != atom:
            continue
        bst = [atom_status(a, s, rules, cache) for a in body]
        if all(v == "true" for v in bst):
            values.append("true")
        elif any(v == "false" for v in bst):
            values.append("false")
        else:
            values.append("unknown")
    if "true" in values:
        result = "true"
    elif not values or all(v == "false" for v in values):
        result = "false"
    else:
        result = "unknown"
    cache[atom] = result
    return result

def explain(s, rules, facts):
    lines = []
    for head, body in rules:
        if atom_status(head, s, rules) == "true":
            lines.append(f"  [OK]   {head[0]}({head[1]})")
        else:
            blockers = []
            for a in body:
                st = atom_status(a, s, rules)
                if st != "true":
                    blockers.append(f"{atom_name(a)} -> {st}")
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