# Track Advisor — Classical, Default & Fuzzy Reasoning
# مستشار المسارات — المنطق الكلاسيكي، الافتراضي والضبابي

A small expert system that recommends one of three study tracks (**AI**, **Software Engineering (SE)**, **Cybersecurity (SEC)**) to students, using **three different reasoning approaches** on the **same data**, then compares them.

نظام خبير صغير يوصي الطالب بمسار من ثلاثة (الذكاء الاصطناعي، هندسة البرمجيات، الأمن السيبراني) باستعمال **ثلاث مقاربات استدلال مختلفة** على **نفس البيانات**، ثم نقارن بينها.

---

## 1. Project structure / هيكل المشروع

```
track-advisor/
├── data/
│   ├── tracks.json         # tracks: admission rules + fit criteria
│   └── students.json       # 12 student profiles (edge cases)
├── classic.py              # Step 2: forward + backward chaining
├── default.py              # Step 3: three-valued Reiter-style default engine
├── fuzzy.py                # Step 4: Mamdani fuzzy system (NumPy only)
├── combined.py             # Step 5: combined decision layer
├── app.py                  # local API + dashboard server
├── ui/                     # interactive dashboard (HTML/CSS/JS)
├── run_all.py              # runs all four stages in order
├── outputs/                # generated logs / csv / json
├── report.pdf              # report (<= 6 pages)
└── Readme.md
```

## 2. How to run / طريقة التشغيل

Requirements: Python 3.9+ and NumPy only.
المتطلبات: بايثون 3.9 أو أحدث ومكتبة NumPy فقط.

```bash
pip install numpy

# run everything / تشغيل الكل
python run_all.py

# or step by step / أو خطوة بخطوة
python classic.py        # -> outputs/classical_log.txt, classical_results.json
python default.py    # -> outputs/default_log.txt
python fuzzy.py      # -> outputs/fuzzy_log.txt, fuzzy_scores.csv
python combined.py   # -> outputs/combined_log.txt (final combined decision)
```

> `classic.py` creates the `outputs/` folder, so run it first (`run_all.py` already does).
> الملف `classic.py` ينشئ مجلد `outputs/`، لذلك يُشغَّل أولاً (و`run_all.py` يفعل ذلك).

---

## 3. Step 1 — Knowledge modeling / نمذجة المعرفة

**Tracks / المسارات:** AI, SE, SEC.

**4 criterion categories / 4 فئات من المعايير:**

| Category | Attributes (grades 0–20, interests 0–10) |
|---|---|
| Academic results / النتائج الدراسية | `gpa`, `math`, `algorithms` |
| Skills / المهارات | `programming`, `networking`, `teamwork` |
| Interests / الاهتمامات | `interest_ai`, `interest_se`, `interest_sec` |
| Admission rules / شروط القبول | minimum thresholds + required courses (`passed`) |

`tracks.json` separates two kinds of rules for each track:

- **`admission`**: hard prerequisites. Can the student enter the track? (**eligible**)
  شروط القبول الصارمة: هل يحق للطالب دخول المسار؟
- **`fit`**: suitability criteria. Is the track a good match? (**recommended**)
  معايير الملاءمة: هل المسار مناسب له؟

A missing value is stored as `null` (`None` in Python). This is intentional: it is what exposes the difference between the three approaches.
القيمة المفقودة تُخزَّن `null` عمداً، وهي التي تُظهر الفرق بين المقاربات الثلاث.

### The 12 test profiles / ملفات الاختبار الاثني عشر

| ID | Case / الحالة | Purpose / الغرض |
|---|---|---|
| S01 | Strong all-round | baseline: everything fires |
| S02 | Strong grades, **missing interests** | classical silence vs default guess |
| S03 | Borderline grades | near thresholds |
| S04 | Great coder, weak math | one strong skill only |
| S05 | Networking strong, security interest | misses a threshold by 1 point |
| S06 | High math, **missing prerequisite** | strict admission rule |
| S07 | Strong coder, **aversion to teamwork** | the exception case |
| S08 | Average everywhere, no clear interest | no clear winner |
| S09 | Low GPA, very high AI interest | interest vs admission |
| S10 | **Missing skill data** (programming, networking) | unknown vs false |
| S11 | Interest contradicts skills | interest cannot replace skill |
| S12 | Top profile, eligible for all | tie between tracks |

---

## 4. Step 2 — Classical logic / المنطق الكلاسيكي (`classic.py`)

Every condition is strictly **true or false**. Rules are Horn clauses generated from `tracks.json`:

```
eligible(S, T)     <- gpa(S) >= min_gpa  AND ... AND passed(S, required_course)
recommended(S, T)  <- eligible(S, T)     AND fit criteria (including interest >= 7)
```

- **Forward chaining** (`forward_chain`): applies all rules repeatedly until no new fact appears (fixpoint). `eligible` is derived first, then `recommended`.
  يطبّق القواعد مراراً حتى لا يظهر استنتاج جديد.
- **Backward chaining** (`prove`): starts from a goal such as `recommended(S, AI)` and proves it through its sub-conditions.
  يبدأ من الهدف وينزل إلى الشروط الفرعية.
- **Explanation** (`explain`): for every failed rule it prints which condition blocked it and whether it was `false` or `unknown`.
  يطبع سبب كل فشل، هل كان الشرط خاطئاً أم مجهولاً.

**Key behavior / السلوك الأهم:**

- A missing value (`unknown`) can never be proven, so the rule does not fire. Classical logic **cannot distinguish "unknown" from "false"** (closed-world assumption).
  المنطق الكلاسيكي لا يفرّق بين "مجهول" و"خاطئ".
- A course absent from `passed` is treated as not passed (e.g. S06 and `linear_algebra`).

---

## 5. Step 3 — Default reasoning / المنطق الافتراضي (`default.py`)

### Classical vs three-valued vs default vs revision

- **Classical logic** is monotonic and bivalent: adding true facts never removes a conclusion.
- **Three-valued logic** keeps `TRUE`, `FALSE`, and `UNKNOWN`: `NOT TRUE = FALSE`, `NOT FALSE = TRUE`, `NOT UNKNOWN = UNKNOWN`. A missing value is `UNKNOWN`, never silently treated as `FALSE`.
- **Default logic (Reiter)** adds defeasible rules of the form `prerequisite : justification / conclusion`. A rule applies when its prerequisite is known true and its justification (here: no exception is true and the conclusion is not contradicted) is consistent.
- **Non-monotonicity and belief revision**: adding information can withdraw a previous conclusion. The engine recomputes from scratch on every change and records why each conclusion was derived or withdrawn.

### Three-valued condition semantics

- A prerequisite is satisfied only when **all** its atoms are `TRUE`; a `FALSE` or `UNKNOWN` prerequisite does not fire the rule.
- An exception blocks only when it is **known `TRUE`**. An `UNKNOWN` exception does not block, but the result reports the uncertainty explicitly.
- Admission checks use the same three values: a refuted admission blocks the default, unknown admission allows it with a warning, satisfied admission is consistent.
- Implicit conclusion consistency is enforced: a default cannot derive a conclusion whose negation is already known.

### Explicit contradictions vs default conflicts

- **Type A (default conclusion contradicted)** — a new fact disproves a previously derived default conclusion. The conclusion is withdrawn and affected downstream defaults are recomputed.
- **Type B (explicit facts contradict each other)** — for example `math = 15` together with `math < 10`, `ge(math, 14)` with `lt(math, 12)`, or both `passed(oop)` and `not passed(oop)`. The knowledge base is marked **inconsistent**, the conflicting facts and their sources are listed, and reasoning is suspended instead of silently choosing one side. Retracting or revising a conflicting fact resumes reasoning.
- **Competing defaults** are handled by enumerating consistent **extensions** rather than forcing one answer. `credulous` conclusions hold in at least one extension; `skeptical` conclusions hold in every extension.

### Formal extension semantics implemented

For the finite set of defaults, the engine enumerates subsets `S`, builds the grounded closure of explicit facts plus conclusions of defaults in `S` (iterating until no new conclusion appears), and accepts the subset only when:

1. every default in `S` eventually fires (groundedness),
2. the resulting beliefs are consistent, and
3. `S` is exactly the set of defaults applicable in the final belief set (prerequisite true, exception not true, admission not refuted, opposite conclusion not true).

Each accepted final belief set is an extension. This is a finite, propositional Reiter-style approximation with explicit justifications and implicit conclusion consistency; it is not a full first-order theorem prover.

| Rule | Prerequisite (must be known true) | Exception (blocks when true) | Tentative conclusion |
|---|---|---|---|
| D1 | `programming >= 14` | `teamwork < 5` | SE |
| D2 | `math >= 14` and `algorithms >= 13` | `interest_ai < 4` | AI |
| D3 | `networking >= 13` and `programming >= 12` | `interest_sec < 4` | SEC |
| D4 | `interest_ai >= 9` | `math < 8` | AI |

Legacy statuses in the log remain:

- `TENTATIVE`: derived by default (reason notes `consistent`, `admission unknown (missing data)`, unknown exceptions, or extension count).
- `BLOCKED`: withdrawn or contradicted (`exception [...]`, `admission refuted`, conclusion contradicted, or suspended inconsistent KB).
- `n/a`: prerequisite is not known true.

### Engine API and history

- `FactBase(profile)` stores numeric values, passed courses, and explicit assertions with sources; `base_status(atom)` implements three-valued evaluation; `conflicts()` finds literal, numeric-bound, numeric-value, and passed-course contradictions.
- `DefaultReasoner(profile, tracks, defaults=...)` exposes `extensions`, `credulous`, `skeptical`, `tentative_tracks`, per-rule details (`prerequisite_status`, `exception_status`, `justification_status`, `admission_status`, `applicable`, `conclusion_derived`, `conclusion_withdrawn`, `reason`), `conflicts`, `inconsistent`, `reasoning_suspended`, and `history`.
- Revision operations: `add_fact(atom, source)`, `retract_fact(atom, source=None)`, `set_value(attr, value, source)`, `clear_value(attr)`, `add_passed(course)`, `remove_passed(course)`, `recompute()`. Every operation triggers recomputation and logs events such as `fact_added`, `fact_updated`, `fact_retracted`, `recomputation`, `contradiction`, `reasoning_suspended`, `contradiction_resolved`, `conclusion_derived`, `conclusion_withdrawn`, `default_applied`, and `default_blocked`.
- `apply_defaults(student, tracks)` and `st` / `admission_status` remain backward-compatible for the dashboard and legacy logs.

**Belief revision test / اختبار مراجعة الاعتقاد:** `revision_demo()` starts with S10 (programming unknown, D2 tentatively concludes AI), then adds `programming = 8`. Admission becomes refuted, the AI conclusion is withdrawn, and the history records `fact_added → recomputation → conclusion_withdrawn → default_blocked`.
عند ظهور معلومة جديدة تناقض الاستنتاج المؤقت، يُسحب الاستنتاج ويُعاد الحساب.

---

## 6. Step 4 — Fuzzy logic / المنطق الضبابي (`fuzzy.py`)

Mamdani system, implemented by hand with NumPy (no `scikit-fuzzy`), so every line can be explained. One system per track, same rules for all.

| Track | Input a (main skill) | Input b (supporting) | Input i (interest) |
|---|---|---|---|
| AI | `math` | `algorithms` | `interest_ai` |
| SE | `programming` | `algorithms` | `interest_se` |
| SEC | `networking` | `programming` | `interest_sec` |

**Output:** `fit_score` on a 0–100 scale.

### Membership functions / دوال العضوية

Trapezoids `(a, b, c, d)`; a triangle is the special case `b == c`.

| Variable | low | medium | high |
|---|---|---|---|
| Grades 0–20 | (0, 0, 6, 10) | (6, 10, 10, 14) | (10, 14, 20, 20) |
| Interest 0–10 | (0, 0, 3, 5) | (3, 5, 5, 7) | (5, 7, 10, 10) |
| Output 0–100 | (0, 0, 20, 40) | (30, 50, 50, 70) | (60, 80, 100, 100) |

### Rules (11) / القواعد

| # | IF | THEN fit is |
|---|---|---|
| R1 | a high AND b high AND i high | high |
| R2 | a high AND i high | high |
| R3 | a high AND i low | medium |
| R4 | a medium AND b medium | medium |
| R5 | a medium AND i high | medium |
| R6 | a low | low |
| R7 | i low AND b low | low |
| R8 | a high AND b low | medium |
| R9 | a high AND b high AND i medium | high |
| R10 | a high AND i medium | medium |
| R11 | a medium | medium |

R9–R11 were added after the first run revealed a **gap** in the rule base: a student with a high main skill and a *medium* interest (e.g. imputed interest) fired no rule and got a score of 0. `coverage_check()` now scans the input space and reports `coverage gaps: 0`.
القواعد R9 إلى R11 أضيفت بعد اكتشاف ثغرة في قاعدة القواعد، والدالة `coverage_check()` تثبت أنه لا توجد حالة بلا قاعدة.

### Inference pipeline / مراحل الاستدلال

1. **Fuzzification** (`fuzzify`): crisp value to membership degrees.
2. **Rule evaluation**: AND = `min` of the antecedent degrees.
3. **Aggregation**: each output set is clipped at the rule strength, then combined with `max`.
4. **Defuzzification**: **centroid**, `sum(y * mu) / sum(mu)`.

### Design decisions to state openly / قرارات تصميمية

- **Missing data** is imputed with the middle of the scale (10 for grades, 5 for interest) and flagged `[imputed]` in the log.
  القيمة المفقودة تُستبدل بمنتصف المقياس مع علامة `[imputed]`.
- **Maximum score is about 84.5, not 100**: the centroid of the `high` output set sits near 84.4, so 100 is unreachable. Labels (`low < 40 <= medium < 65 <= high`) are calibrated on this scale.
  أقصى درجة ممكنة حوالي 84.5 بسبب طريقة مركز الثقل.
- **Ties** are reported (e.g. `AI/SE`) instead of silently picking the first track; if the best score is below 40 the result is `none (all low)`.
- The fuzzy system sees **only** the three inputs of each track. It has no notion of `passed` courses or `teamwork`.

---

## 7. Results summary / ملخص النتائج

(From `outputs/*_log.txt`. Default column lists the tentative conclusions of rules D1–D4.)

| ID | Classical: recommended | Default | Fuzzy: best (score) | Combined final |
|---|---|---|---|---|
| S01 | AI, SE | SE, AI | AI/SE (84.5) | AI (firm) |
| S02 | none | AI, SE (tentative) | AI/SE (70.8) | AI (firm) |
| S03 | none | none | SE (67.6) | SE (firm) |
| S04 | SE | SE | SE (84.5) | SE (firm) |
| S05 | none | none | SEC (84.5) | SEC (firm) |
| S06 | none | AI **blocked** (admission refuted) | AI (84.5) | SE (firm) |
| S07 | none | SE **blocked** (exception `teamwork < 5`) | SE (84.5) | AI (firm) |
| S08 | none | none | AI/SE (67.6) | AI (firm) |
| S09 | none | AI **blocked** (admission refuted) | AI (50.0) | none |
| S10 | none | AI (tentative, admission unknown) | AI (84.5) | AI (tentative) |
| S11 | none | none | AI/SE (67.6); SEC only 15.5 | SE (firm) |
| S12 | AI, SE, SEC | SE, AI, SEC | AI/SE/SEC (84.5) | AI (firm) |

---

## 8. Comparison highlights / أهم نقاط المقارنة

| Aspect | Classical | Default | Fuzzy |
|---|---|---|---|
| Representation | Horn rules, crisp thresholds | Prerequisite : justification / exception | Linguistic sets + `IF-THEN` rules |
| Inference | Forward / backward chaining | Consistency check + exception | Mamdani: min, max, centroid |
| Missing data | Silent (unknown = false) | Tentative guess, revisable | Imputed value, flagged |
| Exceptions | Only as extra hard conditions | First-class, withdraws conclusions | Not supported |
| Vagueness | Hard cutoffs (S05 missed by 1 point) | Hard cutoffs in prerequisites | Graded scores (S05 gets SEC high) |
| Output | eligible / recommended (yes/no) | tentative yes, with status | score 0–100 + label |

Concrete evidence in the data / أدلة من البيانات:

- **S02, S10**: classical is silent, default guesses (S10's guess is withdrawn after `programming = 8`).
- **S07**: default reveals the exception `teamwork < 5` explicitly, while the fuzzy score for SE stays at 84.5 because `teamwork` is not a fuzzy input.
- **S05**: classical and default are silent (`programming = 11` is one point below the D3 threshold), fuzzy gives SEC 84.5.
- **S06**: fuzzy gives AI 84.5 although the classical admission rule fails. Fuzzy ranks fit but knows nothing about prerequisite courses.
- **S11**: fuzzy does not let a high SEC interest compensate for weak networking (SEC = 15.5).

### Implemented combined decision layer / طبقة القرار المدمجة (`combined.py`)

The suggested architecture is now implemented as a deterministic pipeline:

1. **Classical admission gate** — a track is a *firm* candidate only when its hard admission rule is classically satisfied (`eligible`). Refuted or unknown admission alone is not enough.
2. **Default missing-data and exception layer** — a track that is not classically eligible can still become a *tentative* candidate when a default rule supports it and admission is not refuted (e.g. S10 → AI because `programming` is unknown). A triggered default exception excludes that track even if classical/fuzzy would allow it (e.g. S07's SE is blocked by `teamwork < 5`).
3. **Fuzzy ranking** — fuzzy scores rank only the surviving candidates. The highest score wins; exact score ties are resolved by canonical track order for the single final major while all tied alternatives remain in `tiedCandidates`. Candidates scoring below the fuzzy threshold 40 yield `none`.
4. **Consistency guard** — if the default knowledge base is inconsistent, the combined decision is suspended (`confidence: blocked`) rather than choosing an arbitrary side.

`combined.decide(student, tracks, policy="gated")` returns a single final `major` (plus `recommended` as a one-item list, or empty if none), `label`, `confidence` (`firm`, `tentative`, `mixed`, `none`, or `blocked`), `tiedCandidates`, `ranking`, per-track `tracks` details with a reason, and `reason`. Because the project requires choosing one specialty, exact top ties are resolved deterministically by the canonical order in `data/tracks.json` (`AI → SE → SEC`) while the tied alternatives remain visible in `tiedCandidates`. Examples for the default gated policy:

- **S06**: AI has the top fuzzy score (84.5) but fails hard admission → excluded; SE wins.
- **S07**: SE has the top fuzzy score (84.5) and is eligible, but the default exception forbids it → excluded; AI wins.
- **S09**: no track passes admission and no default fallback applies → `none`.
- **S10**: hard admission is unknown, D2 gives tentative AI, and fuzzy ranks AI top → `AI (tentative)`.
- **S10 after `programming = 8`**: all admissions are refuted and defaults are blocked → `none`.

#### Equal-vote option / خيار التصويت المتساوي

`combined.decide(..., policy="vote")` is an alternative aggregation where each method chooses **one major** and casts **one equal vote**:

- **Classical** votes for one of its `recommended` tracks (if several, canonical order).
- **Default** votes for one of its `tentative` tracks (if several, canonical order).
- **Fuzzy** votes for its highest-scoring track at or above threshold 40 (canonical order on an exact score tie).
- If a method has no justified conclusion, it abstains rather than fabricating a choice.

The single track with the most votes wins. A 2/3 majority or 3/3 unanimous winner has `firm` confidence; a 1/3 plurality winner is marked `tentative`. If the vote is tied (e.g. a 1–1–1 split), the canonical order `AI → SE → SEC` selects one final major and the tie is reported in `tiedCandidates`. Inconsistency still yields `blocked`. This policy can overrule the classical gate (e.g. S06 → gated SE, equal vote AI tentative; S07 → gated AI, equal vote SE tentative; S10 → gated AI tentative, equal vote AI firm with 2/3 default + fuzzy votes). The CLI writes both sections to `outputs/combined_log.txt`, the API includes `combinedVote` alongside `combined`, and the UI banner has a **Gated / Equal vote** toggle that switches the banner, matrix, track cards and revision view.

---

## 9. Known limitations / حدود النظام

- Thresholds in `tracks.json`, the default rules and the membership functions are **design choices**, not learned from data.
- The fuzzy labels are generous for borderline profiles (e.g. S08, average everywhere, gets 67.6 = high for AI and SE). The label cutoffs (40 / 65) can be tuned.
- Imputing missing values at the scale midpoint is a simple strategy; S10's SE and SEC scores come from imputed `programming` / `networking`.
- The default-rule layer implements finite propositional Reiter-style extension enumeration over the configured defaults. It is a transparent teaching implementation, not a first-order theorem prover; extension enumeration is exponential in the number of defaults (four built-in rules).
- Contradictory explicit facts suspend default reasoning until a conflicting fact is retracted or revised; there is no automatic truth-maintenance preference between sources.

## 10. Output files / ملفات المخرجات

| File | Content |
|---|---|
| `outputs/classical_log.txt` | per student: eligible, recommended, reason for each failure |
| `outputs/classical_results.json` | machine-readable classical results |
| `outputs/default_log.txt` | default rules fired / blocked + belief revision demo and history |
| `outputs/combined_log.txt` | gated and equal-vote combined recommendations, confidence, ranking and per-track reasons |
| `outputs/fuzzy_log.txt` | coverage check, scores, rules fired, imputed fields |
| `outputs/fuzzy_scores.csv` | AI / SE / SEC scores and best track per student |

## 11. Interactive UI / واجهة تفاعلية

A local web dashboard is included to explore the experiment visually (no extra dependencies):

```bash
python3 app.py
# open http://127.0.0.1:8000
```

It provides:
- **Profile explorer**: all 12 students with edge-case labels and missing-value badges.
- **Combined recommendation banner**: the final decision with `firm` / `tentative` confidence, top ranked candidates, track-level reasons and a **Gated / Equal vote** policy toggle.
- **Cross-method comparison**: classical / default / fuzzy / combined conclusions per track and an all-profiles matrix.
- **Rule inspection**: three-valued condition traces for classical logic, default rule cards, and fuzzy fired-rule strengths.
- **What-if / belief revision lab**: edit any attribute (or mark it unknown) and re-run all engines plus the combined decision live; includes the classic `S10 programming = 8` demonstration (combined result changes from tentative AI to none).
- **Light / dark theme** and responsive layout.

Port can be changed with `PORT=8080 python3 app.py`.
