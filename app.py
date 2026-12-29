import ast
import copy
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import classic
import combined as combined_logic
import default as default_logic
import fuzzy

ROOT = Path(__file__).resolve().parent
UI_DIR = ROOT / "ui"
DATA_DIR = ROOT / "data"

TRACKS = json.loads((DATA_DIR / "tracks.json").read_text(encoding="utf-8"))
STUDENTS = json.loads((DATA_DIR / "students.json").read_text(encoding="utf-8"))

TRACK_META = {
    "AI": {"name": "Artificial Intelligence", "color": "#8b5cf6"},
    "SE": {"name": "Software Engineering", "color": "#38bdf8"},
    "SEC": {"name": "Cybersecurity", "color": "#34d399"},
}

DEFAULT_DESCRIPTIONS = {
    "D1_SE_coder": "Strong programmer, unless teamwork is very low",
    "D2_AI_math": "Strong math + algorithms, unless AI interest is low",
    "D3_SEC_network": "Strong networking + programming, unless security interest is low",
    "D4_AI_interest": "Very high AI interest, unless math is weak",
}

ATTRIBUTES = [
    "gpa", "math", "algorithms", "programming",
    "networking", "teamwork", "interest_ai", "interest_se", "interest_sec",
]

ATTR_LABELS = {
    "gpa": "GPA",
    "math": "Mathematics",
    "algorithms": "Algorithms",
    "programming": "Programming",
    "networking": "Networking",
    "teamwork": "Teamwork",
    "interest_ai": "AI interest",
    "interest_se": "SE interest",
    "interest_sec": "SEC interest",
}


def fmt_atom(atom):
    op = atom[0]
    if op == "ge":
        return f"{ATTR_LABELS.get(atom[1], atom[1].replace('_', ' '))} ≥ {atom[2]}"
    if op == "lt":
        return f"{ATTR_LABELS.get(atom[1], atom[1].replace('_', ' '))} < {atom[2]}"
    if op == "passed":
        return f"passed({atom[1]})"
    return f"{atom[0]}({', '.join(str(x) for x in atom[1:])})"


def default_rule_metadata():
    rules = []
    for d in default_logic.DEFAULTS:
        rules.append({
            "name": d["name"],
            "track": d["track"],
            "description": DEFAULT_DESCRIPTIONS.get(d["name"], ""),
            "prerequisites": [fmt_atom(a) for a in d["prereq"]],
            "exceptions": [fmt_atom(a) for a in d["exceptions"]],
        })
    return rules


def pretty_default_reason(reason):
    if not reason.startswith("exception "):
        return reason
    try:
        atoms = ast.literal_eval(reason[len("exception "):])
        return "exception: " + ", ".join(fmt_atom(a) for a in atoms)
    except (ValueError, SyntaxError):
        return reason


def analyze_classical(student):
    rules = classic.build_rules(TRACKS)
    facts = classic.forward_chain(student, rules)
    eligible = sorted(t for h, t in facts if h == "eligible")
    recommended = sorted(t for h, t in facts if h == "recommended")
    rule_rows = []
    for head, body in rules:
        status = classic.atom_status(head, student, rules)
        conditions = [
            {
                "label": classic.atom_name(atom),
                "status": classic.atom_status(atom, student, rules),
            }
            for atom in body
        ]
        rule_rows.append({
            "head": head[0],
            "track": head[1],
            "status": status,
            "conditions": conditions,
        })
    return {
        "eligible": eligible,
        "recommended": recommended,
        "rules": rule_rows,
    }


def default_payload(reasoner):
    snap = reasoner.snapshot()
    rule_states = []
    for row in reasoner.rules:
        rule_states.append({
            "name": row["name"],
            "track": row["track"],
            "status": row["status"],
            "reason": pretty_default_reason(row["reason"]),
            "prerequisiteStatus": row["prerequisite_status"],
            "exceptionStatus": row["exception_status"],
            "admissionStatus": row["admission_status"],
            "justificationStatus": row["justification_status"],
            "applicable": row["applicable"],
            "applicableAll": row["applicable_all"],
            "extensionsApplicable": row["extensions_applicable_count"],
        })
    return {
        "tentative": reasoner.tentative_tracks,
        "skeptical": reasoner.skeptical_tracks,
        "rules": rule_states,
        "inconsistent": reasoner.inconsistent,
        "reasoningSuspended": reasoner.reasoning_suspended,
        "conflicts": snap["conflicts"],
        "extensions": [
            {
                "index": ext.index,
                "defaults": list(ext.defaults),
                "conclusions": [
                    default_logic.atom_name(atom)
                    for atom in sorted(ext.derived, key=repr)
                ],
            }
            for ext in reasoner.extensions
        ],
        "history": snap["history"],
    }


def analyze_default(student):
    return default_payload(default_logic.DefaultReasoner(student, TRACKS))


def analyze_fuzzy(student):
    raw = fuzzy.student_scores(student)
    tracks = {}
    for track in fuzzy.INPUTS:
        data = raw[track]
        tracks[track] = {
            "score": data["score"],
            "label": data["label"],
            "imputed": data["imputed"],
            "inputs": [
                {"attribute": attr, "value": student.get(attr)}
                for attr in fuzzy.INPUTS[track]
            ],
            "fired": [
                {"rule": name, "strength": strength, "output": output}
                for name, strength, output in data["fired"]
            ],
        }
    scores = {t: tracks[t]["score"] for t in tracks}
    top_score = max(scores.values())
    top_tracks = [
        t for t in fuzzy.INPUTS if abs(scores[t] - top_score) < 1e-9
    ]
    if top_score < 40:
        best = []
        best_label = "none (all low)"
    else:
        best = top_tracks
        best_label = "/".join(top_tracks)
    return {"tracks": tracks, "best": best, "best_label": best_label, "top_score": top_score}


def analyze_student(student):
    classical = analyze_classical(student)
    default = analyze_default(student)
    fuzzy_result = analyze_fuzzy(student)
    combined_args = {
        "classical_result": classical,
        "default_result": default,
        "fuzzy_result": fuzzy_result,
    }
    return {
        "classical": classical,
        "default": default,
        "fuzzy": fuzzy_result,
        "combined": combined_logic.decide(
            student, TRACKS, policy=combined_logic.POLICY_GATED, **combined_args
        ),
        "combinedVote": combined_logic.decide(
            student, TRACKS, policy=combined_logic.POLICY_VOTE, **combined_args
        ),
    }


def build_dataset():
    analyses = {student["id"]: analyze_student(student) for student in STUDENTS}
    s10 = next(s for s in STUDENTS if s["id"] == "S10")
    changed = copy.deepcopy(s10)
    changed["programming"] = 8
    revision_reasoner = default_logic.DefaultReasoner(s10, TRACKS)
    before_revision = analyze_student(s10)
    before_revision["default"] = default_payload(revision_reasoner)
    before_args = {
        "classical_result": before_revision["classical"],
        "default_result": before_revision["default"],
        "fuzzy_result": before_revision["fuzzy"],
    }
    before_revision["combined"] = combined_logic.decide(
        s10, TRACKS, policy=combined_logic.POLICY_GATED, **before_args
    )
    before_revision["combinedVote"] = combined_logic.decide(
        s10, TRACKS, policy=combined_logic.POLICY_VOTE, **before_args
    )
    revision_reasoner.set_value("programming", 8, source="built-in revision demo")
    after_revision = analyze_student(changed)
    after_revision["default"] = default_payload(revision_reasoner)
    after_args = {
        "classical_result": after_revision["classical"],
        "default_result": after_revision["default"],
        "fuzzy_result": after_revision["fuzzy"],
    }
    after_revision["combined"] = combined_logic.decide(
        changed, TRACKS, policy=combined_logic.POLICY_GATED, **after_args
    )
    after_revision["combinedVote"] = combined_logic.decide(
        changed, TRACKS, policy=combined_logic.POLICY_VOTE, **after_args
    )
    revision = {
        "studentId": "S10",
        "attribute": "programming",
        "value": 8,
        "before": before_revision,
        "after": after_revision,
    }
    return {
        "tracks": TRACKS,
        "trackMeta": TRACK_META,
        "students": STUDENTS,
        "attributes": ATTRIBUTES,
        "attributeLabels": ATTR_LABELS,
        "defaultRules": default_rule_metadata(),
        "analyses": analyses,
        "revision": revision,
        "fuzzyRuleCount": len(fuzzy.RULES),
    }


DATASET = build_dataset()


class Handler(BaseHTTPRequestHandler):
    server_version = "TrackAdvisorUI/1.0"

    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path):
        if not path.exists() or not path.is_file():
            self.send_error(404, "Not found")
            return
        content = path.read_bytes()
        mime = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        if mime.startswith("text/") or mime in ("application/javascript", "application/json"):
            mime += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/data":
            self.send_json(DATASET)
            return
        if parsed.path in ("/", "/index.html"):
            self.send_file(UI_DIR / "index.html")
            return
        target = (UI_DIR / parsed.path.lstrip("/")).resolve()
        try:
            target.relative_to(UI_DIR.resolve())
        except ValueError:
            self.send_error(403, "Forbidden")
            return
        self.send_file(target)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/evaluate":
            self.send_json({"error": "Not found"}, status=404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or b"{}")
            student = payload.get("student")
            if not isinstance(student, dict) or "id" not in student:
                raise ValueError("Missing student object")
            analysis = analyze_student(student)
            self.send_json({"analysis": analysis})
        except Exception as exc:
            self.send_json({"error": str(exc)}, status=400)


def main():
    port = int(os.environ.get("PORT", sys.argv[1] if len(sys.argv) > 1 else 8000))
    host = os.environ.get("HOST", "127.0.0.1")
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Track Advisor UI running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
