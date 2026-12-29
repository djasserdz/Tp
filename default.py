import json
import os
from dataclasses import dataclass

from classic import build_rules, forward_chain

TRUE, FALSE, UNKNOWN = "true", "false", "unknown"
_METADATA = {"id", "name", "case"}


def negate3(v):
    return FALSE if v == TRUE else TRUE if v == FALSE else UNKNOWN


def conjunction3(values):
    values = list(values)
    if any(v == FALSE for v in values):
        return FALSE
    if any(v == UNKNOWN for v in values):
        return UNKNOWN
    return TRUE


def disjunction3(values):
    values = list(values)
    if any(v == TRUE for v in values):
        return TRUE
    if any(v == UNKNOWN for v in values):
        return UNKNOWN
    return FALSE


def _is_neg(atom):
    return isinstance(atom, tuple) and len(atom) == 2 and atom[0] == "not"


def _canon_atom(atom):
    if isinstance(atom, (list, tuple)):
        return tuple(_canon_atom(x) for x in atom)
    return atom


def _canon_lit(atom):
    atom = _canon_atom(atom)
    if _is_neg(atom):
        inner = _canon_lit(atom[1])
        return inner[1] if _is_neg(inner) else ("not", inner)
    return atom


def neg_lit(atom):
    atom = _canon_lit(atom)
    return atom[1] if _is_neg(atom) else ("not", atom)


def _strip_neg(atom):
    atom = _canon_lit(atom)
    negated = False
    while _is_neg(atom):
        atom, negated = atom[1], not negated
    return atom, negated


def atom_name(atom):
    if _is_neg(atom):
        return f"not {atom_name(atom[1])}"
    if isinstance(atom, tuple) and atom:
        op = atom[0]
        if op in ("ge", "lt") and len(atom) == 3:
            return f"{atom[1]} {'>=' if op == 'ge' else '<'} {atom[2]}"
        if op == "passed" and len(atom) == 2:
            return f"passed({atom[1]})"
        if op == "tentative" and len(atom) == 2:
            return f"tentative({atom[1]})"
        return f"{op}({', '.join(str(x) for x in atom[1:])})"
    return str(atom)


def _as_atom_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return list(value)
    if isinstance(value, tuple):
        if len(value) == 3 and value[0] in ("ge", "lt", "gt", "le", "eq"):
            return [value]
        if len(value) == 2 and value[0] in ("passed", "tentative", "not"):
            return [value]
        return list(value)
    return [value]


class FactBase:
    """Three-valued source-aware store for profile values and explicit facts."""

    def __init__(self, profile=None):
        self.values = {}
        self.value_sources = {}
        self.passed = None
        self.passed_source = None
        self.assertions = []
        self.missing = set()
        if profile is not None:
            self.load_profile(profile)

    def load_profile(self, profile):
        for key, value in profile.items():
            if key == "passed":
                if value is None:
                    self.missing.add("passed")
                else:
                    self.passed = set(value)
                    self.passed_source = "profile"
            elif key in _METADATA or value is None:
                if key not in _METADATA:
                    self.missing.add(key)
            elif isinstance(value, bool):
                continue
            elif isinstance(value, (int, float)):
                self.values[key] = value
                self.value_sources[key] = "profile"

    def add_assertion(self, atom, source="user"):
        literal = _canon_lit(atom)
        for item in self.assertions:
            if item["atom"] == literal and item["source"] == source:
                return literal
        self.assertions.append({"atom": literal, "source": source})
        return literal

    add_fact = add_assertion

    def retract_assertion(self, atom, source=None):
        literal = _canon_lit(atom)
        removed, kept = [], []
        for item in self.assertions:
            if item["atom"] == literal and (source is None or item["source"] == source):
                removed.append(item)
            else:
                kept.append(item)
        self.assertions = kept
        return removed

    retract_fact = retract_assertion

    def set_value(self, attr, value, source="user"):
        existed = attr in self.values
        if value is None:
            self.values.pop(attr, None)
            self.value_sources.pop(attr, None)
            self.missing.add(attr)
            return "retracted" if existed else "unchanged"
        self.values[attr] = value
        self.value_sources[attr] = source
        self.missing.discard(attr)
        return "updated" if existed else "added"

    def clear_value(self, attr):
        existed = attr in self.values
        self.values.pop(attr, None)
        self.value_sources.pop(attr, None)
        self.missing.add(attr)
        return existed

    def add_passed(self, course):
        if self.passed is None:
            self.passed = set()
        changed = course not in self.passed
        self.passed.add(course)
        self.passed_source = "user"
        return changed

    def remove_passed(self, course):
        if self.passed is None or course not in self.passed:
            return False
        self.passed.remove(course)
        self.passed_source = "user"
        return True

    def _records(self, atom):
        literal = _canon_lit(atom)
        return [a for a in self.assertions if a["atom"] == literal]

    def _value_status(self, atom):
        if atom[1] not in self.values:
            return UNKNOWN
        value = self.values[atom[1]]
        ok = value >= atom[2] if atom[0] == "ge" else value < atom[2]
        return TRUE if ok else FALSE

    def base_status(self, atom):
        atom = _canon_lit(atom)
        if _is_neg(atom):
            return negate3(self.base_status(atom[1]))
        positive, negative = self._records(atom), self._records(neg_lit(atom))
        if isinstance(atom, tuple) and len(atom) == 2 and atom[0] == "passed":
            value_status = UNKNOWN
            if self.passed is not None:
                value_status = TRUE if atom[1] in self.passed else FALSE
        elif isinstance(atom, tuple) and len(atom) == 3 and atom[0] in ("ge", "lt"):
            value_status = self._value_status(atom)
        else:
            value_status = UNKNOWN
        if positive and negative:
            return UNKNOWN
        if positive:
            return UNKNOWN if value_status == FALSE else TRUE
        if negative:
            return UNKNOWN if value_status == TRUE else FALSE
        return value_status

    status = base_status
    atom_status = base_status

    def conflicts(self):
        out, seen = [], set()

        def add(conflict):
            key = tuple(sorted(conflict["facts"], key=repr))
            if key not in seen:
                seen.add(key)
                out.append(conflict)

        by_atom = {}
        for item in self.assertions:
            by_atom.setdefault(item["atom"], []).append(item)
        for atom, records in by_atom.items():
            opposite = neg_lit(atom)
            if opposite in by_atom:
                add({
                    "type": "literal_contradiction",
                    "facts": [atom, opposite],
                    "sources": sorted({r["source"] for r in records + by_atom[opposite]}),
                    "message": f"both {atom_name(atom)} and {atom_name(opposite)} are asserted",
                })

        lower, upper, passed_assertions = {}, {}, []
        for item in self.assertions:
            literal = item["atom"]
            base, is_neg = _strip_neg(literal)
            if isinstance(base, tuple) and len(base) == 3 and base[0] in ("ge", "lt"):
                attr, threshold = base[1], base[2]
                if (base[0] == "ge") != is_neg:
                    lower.setdefault(attr, []).append((threshold, literal, item["source"]))
                else:
                    upper.setdefault(attr, []).append((threshold, literal, item["source"]))
            elif isinstance(base, tuple) and len(base) == 2 and base[0] == "passed":
                passed_assertions.append((base[1], is_neg, literal, item["source"]))

        for attr in set(lower) & set(upper):
            for low, low_lit, low_src in lower[attr]:
                for high, high_lit, high_src in upper[attr]:
                    if low >= high:
                        add({
                            "type": "numeric_bounds",
                            "attribute": attr,
                            "facts": [low_lit, high_lit],
                            "sources": sorted({low_src, high_src}),
                            "message": f"{attr} must be >= {low} and < {high}",
                        })

        for attr, value in self.values.items():
            source = self.value_sources.get(attr, "profile")
            for threshold, literal, lit_source in lower.get(attr, []):
                if value < threshold:
                    add({
                        "type": "numeric_value",
                        "attribute": attr,
                        "facts": [("value", attr, value), literal],
                        "sources": sorted({source, lit_source}),
                        "message": f"{attr} = {value} contradicts {atom_name(literal)}",
                    })
            for threshold, literal, lit_source in upper.get(attr, []):
                if value >= threshold:
                    add({
                        "type": "numeric_value",
                        "attribute": attr,
                        "facts": [("value", attr, value), literal],
                        "sources": sorted({source, lit_source}),
                        "message": f"{attr} = {value} contradicts {atom_name(literal)}",
                    })

        if self.passed is not None:
            passed_source = self.passed_source or "profile"
            for course, is_neg, literal, lit_source in passed_assertions:
                if (not is_neg) != (course in self.passed):
                    add({
                        "type": "passed_contradiction",
                        "facts": [("passed_list", tuple(sorted(self.passed))), literal],
                        "sources": sorted({passed_source, lit_source}),
                        "message": f"passed list and {atom_name(literal)} disagree about {course}",
                    })
        return out

    def summary(self):
        return {
            "values": dict(self.values),
            "value_sources": dict(self.value_sources),
            "passed": sorted(self.passed) if self.passed is not None else None,
            "passed_source": self.passed_source,
            "assertions": [dict(a) for a in self.assertions],
            "missing": sorted(self.missing),
        }


@dataclass
class Extension:
    index: int
    derived: frozenset
    default_indices: tuple
    defaults: tuple

    @property
    def conclusions(self):
        return self.derived

    @property
    def applied_rules(self):
        return self.defaults

    def as_dict(self):
        return {
            "index": self.index,
            "defaults": list(self.defaults),
            "conclusions": sorted(self.derived, key=repr),
        }


DEFAULTS = [
    {"name": "D1_SE_coder", "track": "SE",
     "prereq": [("ge", "programming", 14)],
     "exceptions": [("lt", "teamwork", 5)],
     "conclusion": ("tentative", "SE")},
    {"name": "D2_AI_math", "track": "AI",
     "prereq": [("ge", "math", 14), ("ge", "algorithms", 13)],
     "exceptions": [("lt", "interest_ai", 4)],
     "conclusion": ("tentative", "AI")},
    {"name": "D3_SEC_network", "track": "SEC",
     "prereq": [("ge", "networking", 13), ("ge", "programming", 12)],
     "exceptions": [("lt", "interest_sec", 4)],
     "conclusion": ("tentative", "SEC")},
    {"name": "D4_AI_interest", "track": "AI",
     "prereq": [("ge", "interest_ai", 9)],
     "exceptions": [("lt", "math", 8)],
     "conclusion": ("tentative", "AI")},
]


def normalize_defaults(defaults):
    result = []
    for i, raw in enumerate(defaults):
        rule = dict(raw)
        track = rule.get("track")
        conclusion = rule.get("conclusion")
        if conclusion is None:
            conclusion = ("tentative", track)
        result.append({
            "name": rule.get("name", f"D{i + 1}"),
            "track": track,
            "prereq": _as_atom_list(rule.get("prereq", rule.get("prerequisites", []))),
            "exceptions": _as_atom_list(rule.get("exceptions", rule.get("exception", []))),
            "conclusion": _canon_lit(conclusion),
        })
    return result


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (set, frozenset)):
        return sorted((_jsonable(v) for v in value), key=repr)
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


class DefaultReasoner:
    """Finite Reiter-style default engine with 3-valued facts and revision."""

    def __init__(self, profile=None, tracks=None, defaults=None, factbase=None, log=True):
        self.tracks = tracks or {}
        self.defaults = normalize_defaults(DEFAULTS if defaults is None else defaults)
        self.fb = factbase if factbase is not None else FactBase(profile)
        self.history = []
        self._step = 0
        self._log_enabled = log
        self.conflicts = []
        self.inconsistent = False
        self.reasoning_suspended = False
        self.extensions = []
        self.has_extensions = True
        self.credulous = frozenset()
        self.skeptical = frozenset()
        self.tentative_tracks = []
        self.skeptical_tracks = []
        self.rules = []
        self._prev_credulous = frozenset()
        self._prev_skeptical = frozenset()
        self._prev_status = {}
        self._prev_applicable_indices = set()
        self._prev_inconsistent = False
        self._prev_conflict_signature = ()
        self._prev_extension_signature = ()
        self._log("initial_facts", facts=self.fb.summary())
        self.recompute(reason="initialization", log_recompute=True)

    def _log(self, event, **fields):
        if not self._log_enabled:
            return None
        self._step += 1
        entry = {"step": self._step, "event": event}
        entry.update(_jsonable(fields))
        self.history.append(entry)
        return entry

    def _admission_status(self, track, derived):
        if not track or track not in self.tracks:
            return "satisfied"
        statuses = []
        for key, value in self.tracks[track].get("admission", {}).items():
            if key.startswith("min_"):
                statuses.append(self._atom_status(("ge", key[4:], value), derived))
            elif key == "required_courses":
                statuses.extend(self._atom_status(("passed", c), derived) for c in value)
        if FALSE in statuses:
            return "refuted"
        if UNKNOWN in statuses:
            return "unknown"
        return "satisfied"

    def _atom_status(self, atom, derived):
        atom = _canon_lit(atom)
        if _is_neg(atom):
            return negate3(self._atom_status(atom[1], derived))
        base = self.fb.base_status(atom)
        d_true, d_false = atom in derived, neg_lit(atom) in derived
        if d_true and d_false:
            return UNKNOWN
        if d_true:
            return UNKNOWN if base == FALSE else TRUE
        if d_false:
            return UNKNOWN if base == TRUE else FALSE
        return base

    def _rule_evaluation(self, rule, derived):
        prereq_details = [
            {"atom": a, "status": self._atom_status(a, derived)}
            for a in rule["prereq"]
        ]
        prereq_status = conjunction3(d["status"] for d in prereq_details)
        exception_details = [
            {"atom": a, "status": self._atom_status(a, derived)}
            for a in rule["exceptions"]
        ]
        if not exception_details:
            exception_status = FALSE
        elif any(d["status"] == TRUE for d in exception_details):
            exception_status = TRUE
        elif any(d["status"] == UNKNOWN for d in exception_details):
            exception_status = UNKNOWN
        else:
            exception_status = FALSE
        admission = self._admission_status(rule["track"], derived)
        complement = self._atom_status(neg_lit(rule["conclusion"]), derived)
        conclusion_status = self._atom_status(rule["conclusion"], derived)
        if exception_status == TRUE or admission == "refuted" or complement == TRUE or conclusion_status == FALSE:
            justification_status = "inconsistent"
        elif exception_status == UNKNOWN:
            justification_status = "unknown"
        else:
            justification_status = "consistent"
        applicable = (
            prereq_status == TRUE
            and exception_status != TRUE
            and admission != "refuted"
            and complement != TRUE
            and conclusion_status != FALSE
        )
        return {
            "prerequisite_status": prereq_status,
            "prerequisite_details": prereq_details,
            "exception_status": exception_status,
            "exception_details": exception_details,
            "admission_status": admission,
            "conclusion_status": conclusion_status,
            "complement_status": complement,
            "justification_status": justification_status,
            "applicable": applicable,
        }

    def _build_extension(self, indices):
        derived, fired = set(), set()
        changed = True
        while changed:
            changed = False
            for idx in indices:
                if idx in fired:
                    continue
                rule = self.defaults[idx]
                if not self._rule_evaluation(rule, derived)["applicable"]:
                    continue
                conclusion = rule["conclusion"]
                if conclusion in derived:
                    fired.add(idx)
                    changed = True
                    continue
                if self._atom_status(neg_lit(conclusion), derived) == TRUE:
                    continue
                derived.add(conclusion)
                fired.add(idx)
                changed = True
        if len(fired) != len(indices):
            return None
        for atom in derived:
            if neg_lit(atom) in derived or self.fb.base_status(atom) == FALSE:
                return None
        applicable = {
            idx for idx, rule in enumerate(self.defaults)
            if self._rule_evaluation(rule, derived)["applicable"]
        }
        if applicable != set(indices):
            return None
        return frozenset(derived), tuple(indices)

    def _enumerate_extensions(self):
        seen, extensions = set(), []
        n = len(self.defaults)
        for mask in range(1 << n):
            indices = tuple(i for i in range(n) if mask & (1 << i))
            built = self._build_extension(indices)
            if built is None:
                continue
            derived, used = built
            if derived in seen:
                continue
            seen.add(derived)
            extensions.append(Extension(
                index=len(extensions) + 1,
                derived=derived,
                default_indices=used,
                defaults=tuple(self.defaults[i]["name"] for i in used),
            ))
        return extensions

    @staticmethod
    def _conclusion_track(atom):
        base, is_neg = _strip_neg(atom)
        if (
            not is_neg and isinstance(base, tuple) and len(base) == 2
            and base[0] in ("tentative", "recommended", "eligible")
        ):
            return base[1]
        return None

    def _empty_rule_report(self, rule, idx, status, reason, detail):
        return {
            "name": rule["name"], "track": rule["track"],
            "prereq": rule["prereq"], "exceptions": rule["exceptions"],
            "conclusion": rule["conclusion"],
            "prerequisite_status": detail["prerequisite_status"],
            "prerequisite_details": detail["prerequisite_details"],
            "exception_status": detail["exception_status"],
            "exception_details": detail["exception_details"],
            "admission_status": detail["admission_status"],
            "justification_status": "inconsistent" if status == "BLOCKED" else "unknown",
            "conclusion_status": detail["conclusion_status"],
            "conclusion_contradicted": detail["complement_status"] == TRUE,
            "applicable": False, "applicable_all": False,
            "applied_in_extensions": [], "extensions_applicable_count": 0,
            "conclusion_derived": False,
            "conclusion_withdrawn": idx in self._prev_applicable_indices,
            "status": status, "reason": reason,
        }

    def _build_rule_reports(self):
        reports = []
        for idx, rule in enumerate(self.defaults):
            base = self._rule_evaluation(rule, frozenset())
            if self.inconsistent:
                reason = "knowledge base inconsistent: " + self.conflicts[0]["message"]
                reports.append(self._empty_rule_report(rule, idx, "BLOCKED", reason, base))
                continue
            if not self.extensions:
                reports.append(self._empty_rule_report(
                    rule, idx, "BLOCKED", "no consistent extension exists", base
                ))
                continue

            details = [
                (ext, self._rule_evaluation(rule, ext.derived))
                for ext in self.extensions
            ]
            applied = [(ext, d) for ext, d in details if d["applicable"]]
            applicable_any = bool(applied)
            applicable_all = len(applied) == len(details)
            rep_detail = applied[0][1] if applied else details[0][1]

            if applicable_any:
                status = "TENTATIVE"
                reason = (
                    "admission unknown (missing data)"
                    if rep_detail["admission_status"] == "unknown" else "consistent"
                )
                if rep_detail["exception_status"] == UNKNOWN:
                    unknown_atoms = [
                        d["atom"] for d in rep_detail["exception_details"]
                        if d["status"] == UNKNOWN
                    ]
                    reason += f"; exception unknown: {unknown_atoms}"
                if len(self.extensions) > 1 and not applicable_all:
                    reason += (
                        f"; applicable in {len(applied)}/{len(self.extensions)} extensions"
                    )
            else:
                status, reason = "n/a", ""
                if rep_detail["prerequisite_status"] != TRUE:
                    blockers = [
                        f"{atom_name(d['atom'])} -> {d['status']}"
                        for d in rep_detail["prerequisite_details"]
                        if d["status"] != TRUE
                    ]
                    reason = "prerequisite not known true: " + ("; ".join(blockers) or "one or more")
                elif rep_detail["admission_status"] == "refuted":
                    status, reason = "BLOCKED", "admission refuted"
                elif rep_detail["exception_status"] == TRUE:
                    status = "BLOCKED"
                    true_atoms = [
                        d["atom"] for d in rep_detail["exception_details"]
                        if d["status"] == TRUE
                    ]
                    reason = f"exception {true_atoms}"
                elif (
                    rep_detail["complement_status"] == TRUE
                    or rep_detail["conclusion_status"] == FALSE
                ):
                    status = "BLOCKED"
                    reason = "conclusion contradicted: " + atom_name(rule["conclusion"])
                else:
                    status = "BLOCKED"
                    reason = "not applicable in any consistent extension"

            reports.append({
                "name": rule["name"], "track": rule["track"],
                "prereq": rule["prereq"], "exceptions": rule["exceptions"],
                "conclusion": rule["conclusion"],
                "prerequisite_status": rep_detail["prerequisite_status"],
                "prerequisite_details": rep_detail["prerequisite_details"],
                "exception_status": rep_detail["exception_status"],
                "exception_details": rep_detail["exception_details"],
                "admission_status": rep_detail["admission_status"],
                "justification_status": rep_detail["justification_status"],
                "conclusion_status": rep_detail["conclusion_status"],
                "conclusion_contradicted": rep_detail["complement_status"] == TRUE,
                "applicable": applicable_any,
                "applicable_all": applicable_all,
                "applied_in_extensions": [ext.index for ext, _ in applied],
                "extensions_applicable_count": len(applied),
                "conclusion_derived": applicable_any,
                "conclusion_withdrawn": (
                    idx in self._prev_applicable_indices and not applicable_any
                ),
                "status": status, "reason": reason,
            })
        return reports

    def recompute(self, reason=None, log_recompute=True):
        previous_credulous = set(self._prev_credulous)
        previous_status = dict(self._prev_status)
        previous_applicable = set(self._prev_applicable_indices)
        previous_extensions = self._prev_extension_signature
        previous_inconsistent = self._prev_inconsistent
        previous_conflict_signature = self._prev_conflict_signature

        self.conflicts = self.fb.conflicts()
        self.inconsistent = bool(self.conflicts)
        self.reasoning_suspended = self.inconsistent
        if self.inconsistent:
            self.extensions, self.has_extensions = [], False
        else:
            self.extensions = self._enumerate_extensions()
            self.has_extensions = bool(self.extensions)

        if self.extensions:
            self.credulous = frozenset().union(*(e.derived for e in self.extensions))
            self.skeptical = frozenset(self.extensions[0].derived).intersection(
                *(e.derived for e in self.extensions[1:])
            )
        else:
            self.credulous, self.skeptical = frozenset(), frozenset()

        self.rules = self._build_rule_reports()
        self.tentative_tracks = sorted({
            r["track"] for r in self.rules
            if r["status"] == "TENTATIVE" and r["track"] is not None
        })
        self.skeptical_tracks = sorted({
            track for track in (
                self._conclusion_track(atom) for atom in self.skeptical
            ) if track is not None
        })
        applicable_now = {
            idx for idx, rule in enumerate(self.rules) if rule["applicable"]
        }

        extension_signature = tuple(
            (tuple(sorted(e.defaults)), tuple(sorted(repr(a) for a in e.derived)))
            for e in self.extensions
        )
        conflict_signature = tuple(
            tuple(sorted(str(f) for f in c["facts"])) for c in self.conflicts
        )

        if self._log_enabled and log_recompute:
            self._log(
                "recomputation",
                reason=reason or "manual",
                extensions=len(self.extensions),
                inconsistent=self.inconsistent,
                tentative_tracks=list(self.tentative_tracks),
            )

        if self.inconsistent:
            if (
                not previous_inconsistent
                or conflict_signature != previous_conflict_signature
            ):
                self._log(
                    "contradiction",
                    conflicts=self.conflicts,
                    sources=sorted({
                        source for conflict in self.conflicts
                        for source in conflict.get("sources", [])
                    }),
                )
            if not previous_inconsistent:
                self._log(
                    "reasoning_suspended",
                    reason="explicit facts contradict each other",
                    conflicts=self.conflicts,
                )
        elif previous_inconsistent:
            self._log(
                "contradiction_resolved",
                reason="conflicting facts were retracted or revised",
            )
            self._log("reasoning_resumed", extensions=len(self.extensions))

        withdrawn = previous_credulous - set(self.credulous)
        added = set(self.credulous) - previous_credulous

        for atom in sorted(withdrawn, key=repr):
            event = {
                "conclusion": atom,
                "rules": [
                    rule["name"] for idx, rule in enumerate(self.rules)
                    if idx in previous_applicable
                    and rule["conclusion"] == atom
                ],
                "reason": reason or "recomputation",
            }
            track = self._conclusion_track(atom)
            if track is not None:
                event["track"] = track
            if self.inconsistent:
                event["cause"] = "reasoning suspended by fact contradiction"
            elif self._atom_status(neg_lit(atom), frozenset()) == TRUE:
                event["cause"] = "contradicted by explicit fact"
            self._log("conclusion_withdrawn", **event)

        if not self.inconsistent:
            for atom in sorted(added, key=repr):
                event = {
                    "conclusion": atom,
                    "rules": [
                        rule["name"] for rule in self.rules
                        if rule["conclusion"] == atom and rule["applicable"]
                    ],
                    "reason": "default became applicable",
                    "extensions": len(self.extensions),
                }
                track = self._conclusion_track(atom)
                if track is not None:
                    event["track"] = track
                self._log("conclusion_derived", **event)

            if (
                extension_signature != previous_extensions
                and not added and not withdrawn
            ):
                self._log("extensions_changed", extensions=len(self.extensions))

        for idx, rule in enumerate(self.rules):
            old_status = previous_status.get(rule["name"])
            if rule["status"] == "TENTATIVE" and old_status != "TENTATIVE":
                self._log(
                    "default_applied",
                    rule=rule["name"], track=rule["track"],
                    conclusion=rule["conclusion"],
                    extensions_applicable=rule["extensions_applicable_count"],
                )
            elif rule["status"] == "BLOCKED" and old_status != "BLOCKED":
                self._log(
                    "default_blocked",
                    rule=rule["name"], track=rule["track"], reason=rule["reason"],
                )

        self._prev_credulous = self.credulous
        self._prev_skeptical = self.skeptical
        self._prev_status = {r["name"]: r["status"] for r in self.rules}
        self._prev_applicable_indices = applicable_now
        self._prev_inconsistent = self.inconsistent
        self._prev_conflict_signature = conflict_signature
        self._prev_extension_signature = extension_signature
        return self

    def add_fact(self, atom, source="user"):
        before = len(self.fb.assertions)
        literal = self.fb.add_assertion(atom, source)
        if len(self.fb.assertions) == before:
            return literal
        self._log("fact_added", atom=literal, source=source)
        self.recompute(reason=f"add_fact({atom_name(literal)})")
        return literal

    assert_fact = add_fact

    def retract_fact(self, atom, source=None):
        removed = self.fb.retract_assertion(atom, source)
        if not removed:
            return 0
        for item in removed:
            self._log("fact_retracted", atom=item["atom"], source=item["source"])
        self.recompute(reason=f"retract_fact({atom_name(atom)})")
        return len(removed)

    retract = retract_fact

    def set_value(self, attr, value, source="user"):
        change = self.fb.set_value(attr, value, source)
        if change == "unchanged":
            return self
        if value is None:
            self._log("fact_retracted", attribute=attr, value=None, source=source)
        else:
            self._log(
                "fact_updated" if change == "updated" else "fact_added",
                attribute=attr, value=value, source=source,
            )
        self.recompute(reason=f"set_value({attr}={value!r})")
        return self

    update_attribute = set_value
    set_attribute = set_value

    def clear_value(self, attr, source="retraction"):
        if not self.fb.clear_value(attr):
            return self
        self._log("fact_retracted", attribute=attr, value=None, source=source)
        self.recompute(reason=f"retract_attribute({attr})")
        return self

    retract_attribute = clear_value
    clear_attribute = clear_value
    retract_value = clear_value

    def add_passed(self, course, source="user"):
        if not self.fb.add_passed(course):
            return self
        self._log("fact_added", fact=("passed", course), source=source)
        self.recompute(reason=f"add_passed({course})")
        return self

    def remove_passed(self, course, source="user"):
        if not self.fb.remove_passed(course):
            return self
        self._log("fact_retracted", fact=("passed", course), source=source)
        self.recompute(reason=f"retract_passed({course})")
        return self

    def legacy_rows(self):
        return [
            (r["name"], r["track"], r["status"], r["reason"])
            for r in self.rules
        ]

    def rule(self, name):
        for item in self.rules:
            if item["name"] == name:
                return item
        return None

    def explain(self):
        lines = []
        if self.inconsistent:
            lines.append("KB INCONSISTENT - reasoning suspended")
            for conflict in self.conflicts:
                lines.append(
                    f"  conflict: {conflict['message']} "
                    f"(sources: {', '.join(conflict.get('sources', []))})"
                )
        lines.append(f"extensions: {len(self.extensions)}")
        for ext in self.extensions:
            concl = ", ".join(atom_name(a) for a in sorted(ext.derived, key=repr))
            lines.append(f"  E{ext.index}: rules={list(ext.defaults)} conclusions=[{concl}]")
        for r in self.rules:
            lines.append(
                f"  {r['name']}: {r['status']} "
                f"(prereq={r['prerequisite_status']}, "
                f"exception={r['exception_status']}, "
                f"admission={r['admission_status']}, "
                f"justification={r['justification_status']}) - {r['reason']}"
            )
        return "\n".join(lines)

    def snapshot(self):
        return {
            "rules": _jsonable(self.rules),
            "extensions": [e.as_dict() for e in self.extensions],
            "credulous": sorted(self.credulous, key=repr),
            "skeptical": sorted(self.skeptical, key=repr),
            "tentative": list(self.tentative_tracks),
            "skeptical_tracks": list(self.skeptical_tracks),
            "inconsistent": self.inconsistent,
            "reasoning_suspended": self.reasoning_suspended,
            "conflicts": _jsonable(self.conflicts),
            "history": self.history,
        }


def st(atom, s):
    return FactBase(s).base_status(atom)


def admission_status(track, tracks, s):
    reasoner = DefaultReasoner(s, tracks, defaults=[])
    return reasoner._admission_status(track, frozenset())


def apply_defaults(s, tracks, defaults=None):
    if isinstance(s, DefaultReasoner):
        return s.legacy_rows()
    reasoner = DefaultReasoner(s, tracks, defaults=defaults)
    return reasoner.legacy_rows()


def run(tracks, students):
    rules = build_rules(tracks)
    lines = []
    for s in students:
        strict = sorted(t for h, t in forward_chain(s, rules) if h == "recommended")
        reasoner = DefaultReasoner(s, tracks)
        res = reasoner.legacy_rows()
        tent = sorted({t for _, t, status, _ in res if status == "TENTATIVE"})
        lines.append(f"=== {s['id']} {s['name']} ({s['case']})")
        lines.append(f"  classical (firm) = {strict}   default (tentative) = {tent}")
        for n, t, status, why in res:
            if status != "n/a":
                lines.append(f"    {n:16s} -> {t:4s} {status:9s} {why}")
        if reasoner.inconsistent:
            lines.append("    KB INCONSISTENT: " + reasoner.conflicts[0]["message"])
        lines.append("")
    return "\n".join(lines)


def revision_demo(tracks, students):
    hiba = next(s for s in students if s["id"] == "S10")
    reasoner = DefaultReasoner(hiba, tracks)
    before = [r for r in reasoner.legacy_rows() if r[2] != "n/a"]
    start = len(reasoner.history)
    reasoner.set_value("programming", 8, source="new_information")
    after = [r for r in reasoner.legacy_rows() if r[2] != "n/a"]
    events = [e["event"] for e in reasoner.history[start:]]
    return (
        f"S10 BEFORE new info: {before}\n"
        f"S10 AFTER programming=8: {after}\n"
        f"HISTORY after new info: {events}"
    )


if __name__ == "__main__":
    with open("data/tracks.json", encoding="utf-8") as f:
        tracks = json.load(f)
    with open("data/students.json", encoding="utf-8") as f:
        students = json.load(f)
    os.makedirs("outputs", exist_ok=True)
    log = run(tracks, students) + "\n" + revision_demo(tracks, students)
    print(log)
    with open("outputs/default_log.txt", "w", encoding="utf-8") as f:
        f.write(log)

