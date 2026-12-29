import json
import os

import classic
import default as default_logic
import fuzzy


FUZZY_THRESHOLD = 40.0
POLICY_GATED = "gated"
POLICY_VOTE = "vote"
POLICIES = (POLICY_GATED, POLICY_VOTE)


def _get(row, *names, default=None):
    for name in names:
        if name in row:
            return row[name]
    return default


def _normalize_default_rows(default_result):
    if isinstance(default_result, default_logic.DefaultReasoner):
        rows = default_result.rules
        return rows, default_result.inconsistent
    if default_result is None:
        reasoner = default_logic.DefaultReasoner({}, {})
        return reasoner.rules, reasoner.inconsistent
    rows = default_result.get("rules", [])
    normalized = []
    for row in rows:
        normalized.append({
            "name": _get(row, "name"),
            "track": _get(row, "track"),
            "status": _get(row, "status"),
            "prerequisite_status": _get(
                row, "prerequisite_status", "prerequisiteStatus"
            ),
            "exception_status": _get(row, "exception_status", "exceptionStatus"),
            "reason": _get(row, "reason", default=""),
        })
    return normalized, bool(_get(default_result, "inconsistent", default=False))


def _fuzzy_scores(fuzzy_result):
    if fuzzy_result is None:
        return {}
    data = fuzzy_result.get("tracks", fuzzy_result)
    scores = {}
    for track, value in data.items():
        if isinstance(value, dict):
            scores[track] = {
                "score": float(value.get("score", 0.0)),
                "label": value.get("label", ""),
            }
        else:
            scores[track] = {"score": float(value), "label": ""}
    return scores


def _classical_eligibility(student, tracks, classical_result):
    eligible = set()
    statuses = {}
    if classical_result is not None:
        eligible = set(classical_result.get("eligible", []))
        for row in classical_result.get("rules", []):
            if row.get("head") == "eligible":
                statuses[row.get("track")] = row.get("status")
        for track in tracks:
            if track in statuses:
                continue
            if track in eligible:
                statuses[track] = "true"
    else:
        rules = classic.build_rules(tracks)
        facts = classic.forward_chain(student, rules)
        eligible = {track for head, track in facts if head == "eligible"}
        for track in tracks:
            statuses[track] = classic.atom_status(
                ("eligible", track), student, rules
            )
    for track in eligible:
        statuses.setdefault(track, "true")
    return eligible, statuses


def _classical_recommended(student, tracks, classical_result):
    if classical_result is not None and "recommended" in classical_result:
        return set(classical_result.get("recommended", []))
    rules = classic.build_rules(tracks)
    facts = classic.forward_chain(student, rules)
    return {track for head, track in facts if head == "recommended"}


def _vote_ballots(student, tracks, classical_result, default_rows, fuzzy_tracks):
    classical_votes = _classical_recommended(student, tracks, classical_result)
    default_votes = {
        row.get("track") for row in default_rows
        if row.get("status") == "TENTATIVE" and row.get("track") is not None
    }
    fuzzy_votes = set()
    if fuzzy_tracks:
        top_score = max(info["score"] for info in fuzzy_tracks.values())
        if top_score >= FUZZY_THRESHOLD:
            fuzzy_votes = {
                track for track, info in fuzzy_tracks.items()
                if abs(info["score"] - top_score) < 1e-9
            }
    return {
        "classical": classical_votes,
        "default": default_votes,
        "fuzzy": fuzzy_votes,
    }


def decide(student, tracks, classical_result=None, default_result=None,
           fuzzy_result=None, policy=POLICY_GATED):
    """Combine hard admission, default evidence and fuzzy ranking.

    ``policy="gated"`` applies the hard classical gate, default exceptions
    and tentative fallback, then fuzzy ranking. ``policy="vote"`` gives each
    method one equal vote per track and selects the highest vote-getters.
    """
    policy = policy or POLICY_GATED
    if policy not in POLICIES:
        raise ValueError(f"Unknown combined policy: {policy}")
    tracks = tracks or {}
    eligible, eligibility_status = _classical_eligibility(
        student, tracks, classical_result
    )

    if default_result is None:
        reasoner = default_logic.DefaultReasoner(student, tracks)
        default_rows, default_inconsistent = reasoner.rules, reasoner.inconsistent
    else:
        default_rows, default_inconsistent = _normalize_default_rows(default_result)

    fuzzy_tracks = _fuzzy_scores(fuzzy_result)
    if not fuzzy_tracks and tracks:
        fuzzy_tracks = {
            track: {"score": float(data["score"]), "label": data["label"]}
            for track, data in fuzzy.student_scores(student).items()
        }

    all_tracks = list(tracks.keys())
    for track in list(fuzzy_tracks.keys()) + [
        row["track"] for row in default_rows if row.get("track") is not None
    ]:
        if track not in all_tracks:
            all_tracks.append(track)

    ballots = {}
    if policy == POLICY_VOTE:
        ballots = _vote_ballots(
            student, tracks, classical_result, default_rows, fuzzy_tracks
        )
        ballots = {
            method: votes.intersection(all_tracks)
            for method, votes in ballots.items()
        }

    track_details = {}
    candidates = []

    for track in all_tracks:
        rules = [row for row in default_rows if row.get("track") == track]
        tentative_rules = [row for row in rules if row.get("status") == "TENTATIVE"]
        exception_blocked = any(
            row.get("prerequisite_status") == "true"
            and row.get("exception_status") == "true"
            and row.get("status") == "BLOCKED"
            for row in rules
        )
        has_tentative = bool(tentative_rules)
        if has_tentative:
            default_status = "TENTATIVE"
            default_reason = "; ".join(
                row.get("reason", "") for row in tentative_rules if row.get("reason")
            )
        elif any(row.get("status") == "BLOCKED" for row in rules):
            default_status = "BLOCKED"
            blocked = next(row for row in rules if row.get("status") == "BLOCKED")
            default_reason = blocked.get("reason", "")
        elif rules:
            default_status = "n/a"
            default_reason = rules[0].get("reason", "")
        else:
            default_status = "none"
            default_reason = ""

        score_info = fuzzy_tracks.get(track, {"score": 0.0, "label": ""})
        is_eligible = track in eligible
        eligibility = eligibility_status.get(track, "unknown")

        vote_methods = []
        vote_count = 0
        if policy == POLICY_VOTE:
            vote_methods = [
                method for method, votes in ballots.items() if track in votes
            ]
            vote_count = len(vote_methods)

        if default_inconsistent:
            candidate = False
            confidence = "excluded"
            reason = "default knowledge base inconsistent; combined decision suspended"
        elif policy == POLICY_VOTE:
            if vote_count == 0:
                candidate = False
                confidence = "excluded"
                reason = "no method votes for this track"
            else:
                candidate = True
                confidence = "firm" if vote_count >= 2 else "tentative"
                reason = (
                    f"equal vote: {vote_count}/3 votes "
                    f"({', '.join(vote_methods)})"
                )
        elif is_eligible:
            if exception_blocked and not has_tentative:
                candidate = False
                confidence = "excluded"
                reason = "classically eligible but blocked by a triggered default exception"
            else:
                candidate = True
                confidence = "firm"
                reason = "classically eligible (hard admission satisfied)"
                if has_tentative:
                    reason += "; consistent with tentative default"
        elif has_tentative:
            candidate = True
            confidence = "tentative"
            reason = "tentative default supports this track with admission not refuted"
        else:
            candidate = False
            confidence = "excluded"
            if exception_blocked:
                reason = "blocked by a triggered default exception"
            elif eligibility == "false":
                reason = "classical admission not satisfied"
            elif eligibility == "unknown":
                reason = "classical admission unknown and no tentative default"
            else:
                reason = "not supported by classical admission or defaults"

        detail = {
            "track": track,
            "score": score_info["score"],
            "fitLabel": score_info.get("label", ""),
            "classicalEligible": is_eligible,
            "classicalEligibility": eligibility,
            "defaultStatus": default_status,
            "defaultReason": default_reason,
            "defaultTentative": has_tentative,
            "exceptionBlocked": exception_blocked,
            "candidate": candidate,
            "confidence": confidence,
            "selected": False,
            "reason": reason,
        }
        if policy == POLICY_VOTE:
            detail["votes"] = {
                method: track in votes for method, votes in ballots.items()
            }
            detail["voteMethods"] = vote_methods
            detail["voteCount"] = vote_count
        track_details[track] = detail
        if candidate:
            candidates.append(detail)

    recommended = []
    if policy == POLICY_VOTE:
        candidates.sort(key=lambda item: (-item["voteCount"], -item["score"], item["track"]))
        max_votes = candidates[0]["voteCount"] if candidates else 0
        if not default_inconsistent and candidates and max_votes > 0:
            recommended = [
                item["track"] for item in candidates
                if item["voteCount"] == max_votes
            ]
            recommended.sort(key=lambda track: all_tracks.index(track))
            for track in recommended:
                track_details[track]["selected"] = True
        top_score = (
            max(track_details[track]["score"] for track in recommended)
            if recommended else None
        )
        if default_inconsistent:
            confidence = "blocked"
            reason = "Knowledge base inconsistent: combined decision suspended"
        elif not candidates:
            confidence = "none"
            reason = "No method cast a vote for any track"
        else:
            parts = []
            for track in recommended:
                detail = track_details[track]
                parts.append(
                    f"{track}: {detail['voteCount']}/3 "
                    f"({', '.join(detail['voteMethods'])})"
                )
            vote_label = "Unanimous" if max_votes == 3 else (
                "Majority" if max_votes == 2 else "Plurality"
            )
            confidence = "tentative" if max_votes == 1 else "firm"
            reason = f"Equal vote ({vote_label}): " + "; ".join(parts)
    else:
        candidates.sort(key=lambda item: (-item["score"], item["track"]))
        top_score = candidates[0]["score"] if candidates else None
        if (
            not default_inconsistent
            and candidates
            and top_score is not None
            and top_score >= FUZZY_THRESHOLD
        ):
            recommended = [
                item["track"] for item in candidates
                if abs(item["score"] - top_score) < 1e-9
            ]
            recommended.sort(key=lambda track: all_tracks.index(track))
            for track in recommended:
                track_details[track]["selected"] = True

        if default_inconsistent:
            confidence = "blocked"
            reason = "Knowledge base inconsistent: combined decision suspended"
        elif not candidates:
            confidence = "none"
            reason = "No classically eligible track and no tentative default fallback"
        elif not recommended:
            confidence = "none"
            reason = f"Best candidate score {top_score:.1f} is below fuzzy threshold {FUZZY_THRESHOLD:.0f}"
        else:
            selected_statuses = {track_details[track]["confidence"] for track in recommended}
            if selected_statuses == {"firm"}:
                confidence = "firm"
                reason = "Highest fuzzy score among classically eligible tracks"
            elif selected_statuses == {"tentative"}:
                confidence = "tentative"
                reason = "Highest fuzzy score among tracks supported tentatively by defaults"
            else:
                confidence = "mixed"
                reason = "Highest fuzzy score ties across firm and tentative candidates"

    return {
        "policy": policy,
        "recommended": recommended,
        "label": "/".join(recommended) if recommended else "none",
        "confidence": confidence,
        "topScore": top_score,
        "reason": reason,
        "ranking": candidates,
        "tracks": track_details,
        "defaultInconsistent": default_inconsistent,
    }


def run(tracks, students, policy=POLICY_GATED):
    lines = []
    for student in students:
        result = decide(student, tracks, policy=policy)
        lines.append(f"=== {student['id']} {student['name']} ({student['case']})")
        lines.append(
            f"  combined [{policy}]: {result['label']} [{result['confidence']}] "
            f"- {result['reason']}"
        )
        for item in result["ranking"]:
            selected = "*" if item["selected"] else " "
            lines.append(
                f"    {selected} {item['track']:3s} score={item['score']:5.1f} "
                f"({item['confidence']}) - {item['reason']}"
            )
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    with open("data/tracks.json", encoding="utf-8") as f:
        tracks = json.load(f)
    with open("data/students.json", encoding="utf-8") as f:
        students = json.load(f)
    os.makedirs("outputs", exist_ok=True)
    log = "\n".join(
        f"########## POLICY: {policy} ##########\n{run(tracks, students, policy)}"
        for policy in POLICIES
    )
    print(log)
    with open("outputs/combined_log.txt", "w", encoding="utf-8") as f:
        f.write(log)
