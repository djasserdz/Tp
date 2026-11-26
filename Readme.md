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
├── classical.py            # Step 2: forward + backward chaining
├── default_logic.py        # Step 3: default rules + exceptions
├── fuzzy_logic.py          # Step 4: Mamdani fuzzy system (NumPy only)
├── run_all.py              # runs the three methods in order
├── outputs/                # generated logs / csv / json
├── report.pdf              # report (<= 6 pages)
└── README.md
```

## 2. How to run / طريقة التشغيل

Requirements: Python 3.9+ and NumPy only.
المتطلبات: بايثون 3.9 أو أحدث ومكتبة NumPy فقط.

```bash
pip install numpy

# run everything / تشغيل الكل
python run_all.py

# or step by step / أو خطوة بخطوة
python classical.py        # -> outputs/classical_log.txt, classical_results.json
python default_logic.py    # -> outputs/default_log.txt
python fuzzy_logic.py      # -> outputs/fuzzy_log.txt, fuzzy_scores.csv
```

> `classical.py` creates the `outputs/` folder, so run it first (`run_all.py` already does).
> الملف `classical.py` ينشئ مجلد `outputs/`، لذلك يُشغَّل أولاً (و`run_all.py` يفعل ذلك).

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

## 4. Step 2 — Classical logic / المنطق الكلاسيكي (`classical.py`)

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

## 5. Step 3 — Default reasoning / المنطق الافتراضي (`default_logic.py`)

A default rule has the form (Reiter):

```
prerequisite : justification
-----------------------------
        conclusion
```

If the prerequisite is **known true** and the justification is **consistent** (nothing proves the opposite), conclude **tentatively**. The conclusion is withdrawn if an exception appears.
إذا ثبت الشرط المسبق ولم يثبت ما يناقض المبرر، نستنتج **مؤقتاً**، ويُسحب الاستنتاج إذا ظهر استثناء.

| Rule | Prerequisite (must be known true) | Exception (blocks it) | Tentative conclusion |
|---|---|---|---|
| D1 | `programming >= 14` | `teamwork < 5` | SE |
| D2 | `math >= 14` and `algorithms >= 13` | `interest_ai < 4` | AI |
| D3 | `networking >= 13` and `programming >= 12` | `interest_sec < 4` | SEC |
| D4 | `interest_ai >= 9` | `math < 8` | AI |

Every rule is also blocked when the **admission rules of its track are refuted** (a known-false condition), but **not** when they are merely `unknown`. Statuses in the log:

- `TENTATIVE`: concluded by default (note says `consistent` or `admission unknown (missing data)`).
- `BLOCKED`: withdrawn, with the reason (`exception [...]` or `admission refuted`).

**Belief revision test / اختبار مراجعة الاعتقاد:** `revision_demo()` takes S10 (programming unknown, default concludes AI), then adds the new fact `programming = 8`. The conclusion is **withdrawn** (`admission refuted`). This demonstrates non-monotonic reasoning.
عند ظهور معلومة جديدة تناقض الاستنتاج المؤقت، يُسحب الاستنتاج.

---

## 6. Step 4 — Fuzzy logic / المنطق الضبابي (`fuzzy_logic.py`)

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

| ID | Classical: recommended | Default | Fuzzy: best (score) |
|---|---|---|---|
| S01 | AI, SE | SE, AI | AI/SE (84.5) |
| S02 | none | AI, SE (tentative) | AI/SE (70.8) |
| S03 | none | none | SE (67.6) |
| S04 | SE | SE | SE (84.5) |
| S05 | none | none | SEC (84.5) |
| S06 | none | AI **blocked** (admission refuted) | AI (84.5) |
| S07 | none | SE **blocked** (exception `teamwork < 5`) | SE (84.5) |
| S08 | none | none | AI/SE (67.6) |
| S09 | none | AI **blocked** (admission refuted) | AI (50.0) |
| S10 | none | AI (tentative, admission unknown) | AI (84.5) |
| S11 | none | none | AI/SE (67.6); SEC only 15.5 |
| S12 | AI, SE, SEC | SE, AI, SEC | AI/SE/SEC (84.5) |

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

**Suggested combined architecture / بنية مقترحة:** classical logic for admission (hard rules), default logic for missing data and exceptions, fuzzy logic to rank the eligible tracks.

---

## 9. Known limitations / حدود النظام

- Thresholds in `tracks.json`, the default rules and the membership functions are **design choices**, not learned from data.
- The fuzzy labels are generous for borderline profiles (e.g. S08, average everywhere, gets 67.6 = high for AI and SE). The label cutoffs (40 / 65) can be tuned.
- Imputing missing values at the scale midpoint is a simple strategy; S10's SE and SEC scores come from imputed `programming` / `networking`.
- The default-rule layer is a simplified, rule-by-rule version of Reiter's default logic (no extension computation).

## 10. Output files / ملفات المخرجات

| File | Content |
|---|---|
| `outputs/classical_log.txt` | per student: eligible, recommended, reason for each failure |
| `outputs/classical_results.json` | machine-readable classical results |
| `outputs/default_log.txt` | default rules fired / blocked + belief revision demo |
| `outputs/fuzzy_log.txt` | coverage check, scores, rules fired, imputed fields |
| `outputs/fuzzy_scores.csv` | AI / SE / SEC scores and best track per student |