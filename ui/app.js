const state = {
  data: null,
  selectedId: "S01",
  tab: "overview",
  search: "",
  whatIf: null,
  whatIfReq: 0,
  combinedPolicy: "gated",
};

const SHORT_LABELS = {
  gpa: "GPA",
  math: "Math",
  algorithms: "Algo",
  programming: "Prog",
  networking: "Network",
  teamwork: "Teamwork",
  interest_ai: "AI interest",
  interest_se: "SE interest",
  interest_sec: "SEC interest",
};

const $ = (sel, root = document) => root.querySelector(sel);

const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
})[ch]);

const fmtScore = (value) => Number(value).toFixed(1);

const trackChip = (track) => {
  const meta = state.data?.trackMeta?.[track];
  return `<span class="track-chip ${esc(track)}" title="${esc(meta?.name || track)}"><span class="track-dot"></span>${esc(track)}</span>`;
};

const trackChips = (tracks, noneLabel = "None") => {
  if (!tracks || tracks.length === 0) {
    return `<span class="muted">${esc(noneLabel)}</span>`;
  }
  return tracks.map(trackChip).join("");
};

function currentStudent() {
  return state.data.students.find((s) => s.id === state.selectedId) || state.data.students[0];
}

function defaultRuleMeta(name) {
  return state.data.defaultRules.find((r) => r.name === name) || {};
}

function classicalRule(analysis, kind, track) {
  return analysis.classical.rules.find((r) => r.head === kind && r.track === track);
}

function statusBadge(status, labels) {
  const text = labels?.[status] || status;
  if (status === "true") return `<span class="badge yes">${esc(text)}</span>`;
  if (status === "false") return `<span class="badge no">${esc(text)}</span>`;
  if (status === "unknown") return `<span class="badge unknown">${esc(text)}</span>`;
  return `<span class="badge neutral">${esc(text)}</span>`;
}

function defaultStatusForTrack(analysis, track) {
  const rules = analysis.default.rules.filter((r) => r.track === track);
  const tentative = rules.filter((r) => r.status === "TENTATIVE");
  const blocked = rules.filter((r) => r.status === "BLOCKED");
  const chips = [];
  if (tentative.length) {
    chips.push(`<span class="badge tentative" title="${esc(tentative.map((r) => r.reason).join("; "))}">Tentative</span>`);
  }
  if (blocked.length) {
    chips.push(`<span class="badge blocked" title="${esc(blocked.map((r) => r.reason).join("; "))}">Blocked</span>`);
  }
  return chips.length ? chips.join("") : '<span class="muted">—</span>';
}

function renderSidebar() {
  const { students, analyses } = state.data;
  const query = state.search.trim().toLowerCase();
  const list = students.filter((student) => {
    if (!query) return true;
    return [student.id, student.name, student.case].some((value) => value.toLowerCase().includes(query));
  });
  $("#student-count").textContent = query ? `${list.length}/${students.length}` : String(students.length);
  $("#student-list").innerHTML = list.length
    ? list.map((student) => {
        const analysis = analyses[student.id];
        const dots = [
          ["classical", analysis.classical.recommended.length > 0, "Classical recommendation"],
          ["default", analysis.default.tentative.length > 0, "Default tentative conclusion"],
          ["fuzzy", analysis.fuzzy.best.length > 0, "Fuzzy best track"],
        ].map(([cls, on, title]) =>
          `<span class="dot ${cls} ${on ? "" : "off"}" title="${esc(title)}: ${on ? "yes" : "no"}"></span>`
        ).join("");
        return `
          <button class="student-item ${student.id === state.selectedId ? "active" : ""}" data-student-id="${esc(student.id)}" type="button">
            <div class="student-top">
              <span class="student-id">${esc(student.id)}</span>
              <span class="student-name">${esc(student.name)}</span>
            </div>
            <div class="student-case">${esc(student.case)}</div>
            <div class="mini-dots">${dots}</div>
          </button>`;
      }).join("")
    : `<div class="empty-state" style="min-height:140px"><p>No profile matches your search.</p></div>`;
}

function renderTopbar() {
  const student = currentStudent();
  $("#top-title").textContent = `${student.name} · ${student.id}`;
  $("#dataset-pill").textContent = `${state.data.students.length} profiles · 3 engines`;
}

function renderHero(student) {
  const metrics = [
    "gpa", "math", "algorithms", "programming", "networking", "teamwork",
    "interest_ai", "interest_se", "interest_sec",
  ];
  const chips = metrics.map((attr) => {
    const value = student[attr];
    const missing = value === null || value === undefined;
    return `
      <div class="metric-chip ${missing ? "missing" : ""}">
        <span class="chip-label">${esc(SHORT_LABELS[attr] || state.data.attributeLabels[attr] || attr)}</span>
        <span class="chip-value">${missing ? "missing" : esc(value)}</span>
      </div>`;
  }).join("");
  const courses = (student.passed || []).map((course) => `<span class="course-chip">${esc(course)}</span>`).join("");
  const initial = (student.name || "?").trim().charAt(0).toUpperCase();
  return `
    <section class="panel hero">
      <div class="hero-top">
        <div class="hero-id">
          <div class="student-avatar">${esc(initial)}</div>
          <div>
            <h3>${esc(student.name)} <span class="hero-id-badge">${esc(student.id)}</span></h3>
            <p class="hero-case">${esc(student.case)}</p>
          </div>
        </div>
        <span class="badge neutral">${state.data.students.indexOf(student) + 1} / ${state.data.students.length}</span>
      </div>
      <div class="hero-chips">${chips}</div>
      <div class="passed-row"><span>Passed courses</span>${courses || '<span class="muted">none</span>'}</div>
    </section>`;
}

function combinedBadge(confidence) {
  const labels = {
    firm: "Firm",
    tentative: "Tentative",
    mixed: "Mixed",
    none: "None",
    blocked: "Suspended",
  };
  const cls = confidence === "firm"
    ? "yes"
    : confidence === "tentative"
      ? "tentative"
      : confidence === "blocked"
        ? "blocked"
        : "neutral";
  return `<span class="badge ${cls}">${esc(labels[confidence] || confidence || "None")}</span>`;
}

function combinedFor(analysis) {
  if (!analysis) return null;
  return state.combinedPolicy === "vote"
    ? (analysis.combinedVote || analysis.combined)
    : (analysis.combined || analysis.combinedVote);
}

function renderCombinedBanner(analysis) {
  const c = combinedFor(analysis);
  if (!c) return "";
  const selected = c.recommended || [];
  const isVote = state.combinedPolicy === "vote";
  const ranking = (c.ranking || []).slice(0, 3).map((item) => `
    <span class="combined-rank-item ${selected.includes(item.track) ? "selected" : ""}" title="${esc(item.reason)}">
      ${trackChip(item.track)}
      <span class="mono">${fmtScore(item.score)}</span>
      <span>${isVote ? `${item.voteCount ?? 0}/3 votes` : esc(item.confidence)}</span>
    </span>`).join("");
  const methodText = isVote
    ? "Equal vote: classical recommended, default tentative and fuzzy best each cast one vote; the highest vote-getters win."
    : "Hard admission from classical logic → missing-data and exception handling from defaults → fuzzy ranking.";
  return `
    <div class="callout combined">
      <div class="callout-icon">C</div>
      <div>
        <div class="combined-header">
          <p class="callout-title">Combined recommendation</p>
          <div class="combined-policy-toggle" role="group" aria-label="Combined policy">
            <button type="button" class="combined-policy-btn ${!isVote ? "active" : ""}" data-combined-policy="gated">Gated</button>
            <button type="button" class="combined-policy-btn ${isVote ? "active" : ""}" data-combined-policy="vote">Equal vote</button>
          </div>
          ${selected.length ? trackChips(selected, "None") : '<span class="none">No recommendation</span>'}
          ${combinedBadge(c.confidence)}
        </div>
        <p class="callout-text">${methodText} ${esc(c.reason)}.</p>
        ${ranking ? `<div class="combined-ranking">${ranking}</div>` : ""}
      </div>
    </div>`;
}

function renderMethodCards(analysis) {
  const classical = analysis.classical;
  const defaultRes = analysis.default;
  const fuzzy = analysis.fuzzy;
  const fuzzyTopTrack = fuzzy.best[0];
  const fuzzyLabel = fuzzyTopTrack ? fuzzy.tracks[fuzzyTopTrack].label : (fuzzy.top_score >= 40 ? "" : "low");
  const imputed = [...new Set(Object.values(fuzzy.tracks).flatMap((t) => t.imputed))];
  const tentatives = defaultRes.tentative.length;
  const blocked = defaultRes.rules.filter((r) => r.status === "BLOCKED").length;

  return `
    <section class="method-grid" aria-label="Method summaries">
      <button class="method-card classical" type="button" data-tab="classical">
        <div class="method-top">
          <span class="method-label"><span class="method-dot classical"></span>Classical logic</span>
          <span class="method-arrow">→</span>
        </div>
        <div class="method-value">${classical.recommended.length ? trackChips(classical.recommended) : '<span class="none">No firm recommendation</span>'}</div>
        <div class="method-meta">${classical.eligible.length} eligible · ${classical.recommended.length} recommended</div>
        <div class="method-foot">Horn rules · forward chaining · closed world</div>
      </button>

      <button class="method-card default" type="button" data-tab="default">
        <div class="method-top">
          <span class="method-label"><span class="method-dot default"></span>Default logic</span>
          <span class="method-arrow">→</span>
        </div>
        <div class="method-value">${tentatives ? trackChips(defaultRes.tentative) : '<span class="none">No default conclusion</span>'}</div>
        <div class="method-meta">${tentatives ? "Tentative conclusion" : "All defaults inactive or blocked"}${blocked ? ` · ${blocked} blocked` : ""}</div>
        <div class="method-foot">Reiter defaults · exceptions · revisable</div>
      </button>

      <button class="method-card fuzzy" type="button" data-tab="fuzzy">
        <div class="method-top">
          <span class="method-label"><span class="method-dot fuzzy"></span>Fuzzy logic</span>
          <span class="method-arrow">→</span>
        </div>
        <div class="method-value">
          ${fuzzy.best.length
            ? `<span class="method-score-big"><strong>${fmtScore(fuzzy.top_score)}</strong><span>${esc(fuzzyLabel)} fit</span></span>`
            : '<span class="none">Below threshold</span>'}
        </div>
        <div class="method-meta">${fuzzy.best.length ? `Best track: ${fuzzy.best.join(" / ")}` : "All tracks are low"}</div>
        <div class="method-foot">Mamdani · ${state.data.fuzzyRuleCount} rules · centroid${imputed.length ? ` · imputed: ${imputed.join(", ")}` : ""}</div>
      </button>
    </section>`;
}

function renderTabs() {
  const tabs = [
    ["overview", "Overview"],
    ["classical", "Classical"],
    ["default", "Default"],
    ["fuzzy", "Fuzzy"],
    ["whatif", "What-if lab"],
  ];
  return `
    <div class="tabs" role="tablist" aria-label="Analysis views">
      ${tabs.map(([id, label]) => `
        <button class="tab ${state.tab === id ? "active" : ""}" role="tab" aria-selected="${state.tab === id}" data-tab="${id}" type="button">${label}</button>
      `).join("")}
    </div>`;
}

function renderTrackCard(track, analysis) {
  const meta = state.data.trackMeta[track];
  const fuzzy = analysis.fuzzy.tracks[track];
  const eligibleRule = classicalRule(analysis, "eligible", track);
  const recommendedRule = classicalRule(analysis, "recommended", track);
  const eligibleBadge = statusBadge(eligibleRule?.status, {
    true: "Eligible", false: "Not eligible", unknown: "Eligibility unknown",
  });
  const recommendedBadge = statusBadge(recommendedRule?.status, {
    true: "Recommended", false: "Not recommended", unknown: "Recommendation unknown",
  });
  const defaultRow = defaultStatusForTrack(analysis, track);
  const combinedTrack = combinedFor(analysis)?.tracks?.[track];
  const combinedClass = combinedTrack?.selected
    ? combinedTrack.confidence === "tentative" ? "tentative" : "yes"
    : combinedTrack?.candidate ? "neutral" : "no";
  const combinedLabel = combinedTrack?.selected
    ? (state.combinedPolicy === "vote"
      ? `Selected · ${combinedTrack.voteCount ?? 0}/3`
      : combinedTrack.confidence === "tentative" ? "Selected · tentative" : "Selected")
    : combinedTrack?.candidate ? "Candidate" : "Excluded";
  const combinedBadgeHtml = combinedTrack
    ? `<span class="badge ${combinedClass}" title="${esc(combinedTrack.reason)}">${esc(combinedLabel)}</span>`
    : '<span class="muted">—</span>';
  const imputedBadge = fuzzy.imputed.length
    ? `<span class="badge imputed" title="Imputed: ${esc(fuzzy.imputed.join(", "))}">imputed</span>`
    : "";
  const score = Math.min(100, Math.max(0, Number(fuzzy.score)));
  return `
    <article class="track-card ${esc(track)}">
      <div class="track-head">
        <div class="track-title-wrap">
          <div class="track-badge">${esc(track)}</div>
          <div>
            <p class="track-name">${esc(meta?.name || track)}</p>
            <p class="track-full">${analysis.fuzzy.best.includes(track) && analysis.fuzzy.top_score >= 40 ? "Top fuzzy fit" : "Fit profile"}</p>
          </div>
        </div>
        <div class="track-score-wrap">
          <div class="track-score">${fmtScore(fuzzy.score)}</div>
          <div class="track-label">${esc(fuzzy.label)} fit</div>
        </div>
      </div>
      <div class="bar-track"><div class="bar-fill" style="width:${score}%"></div></div>
      <div class="track-rows">
        <div class="track-row">
          <span class="track-row-label">Classical</span>
          <span class="track-row-val">${eligibleBadge}${recommendedBadge}</span>
        </div>
        <div class="track-row">
          <span class="track-row-label">Default</span>
          <span class="track-row-val">${defaultRow}</span>
        </div>
        <div class="track-row">
          <span class="track-row-label">Fuzzy</span>
          <span class="track-row-val"><span class="badge neutral">${esc(fuzzy.label)}</span>${imputedBadge}</span>
        </div>
        <div class="track-row">
          <span class="track-row-label">Combined</span>
          <span class="track-row-val">${combinedBadgeHtml}</span>
        </div>
      </div>
    </article>`;
}

function renderOverview(analysis) {
  const tracks = Object.keys(state.data.trackMeta);
  const policyName = state.combinedPolicy === "vote" ? "equal vote" : "gated";
  const rows = state.data.students.map((student) => {
    const a = state.data.analyses[student.id];
    const combined = combinedFor(a);
    const bestScore = a.fuzzy.best.length
      ? `<span class="mono muted" style="margin-left:4px">${fmtScore(a.fuzzy.top_score)}</span>`
      : '<span class="muted">—</span>';
    return `
      <tr class="clickable-row ${student.id === state.selectedId ? "selected" : ""}" data-select-student="${esc(student.id)}">
        <td>
          <div class="student-cell">
            <span class="sid">${esc(student.id)}</span>
            <span class="sname">${esc(student.name)}</span>
          </div>
        </td>
        <td><div class="cell-chips">${trackChips(a.classical.recommended, "—")}</div></td>
        <td><div class="cell-chips">${trackChips(a.default.tentative, "—")}</div></td>
        <td><div class="cell-chips">${trackChips(a.fuzzy.best, "—")}${a.fuzzy.best.length ? bestScore : ""}</div></td>
        <td><div class="cell-chips">${trackChips(combined?.recommended || [], "—")}${combined ? combinedBadge(combined.confidence) : ""}</div></td>
      </tr>`;
  }).join("");

  return `
    <div class="panel-head">
      <div>
        <h4 class="panel-title">Track comparison</h4>
        <p class="panel-sub">One profile, four views: hard classical eligibility, tentative defaults, fuzzy fit, and the combined final recommendation.</p>
      </div>
      <span class="eyebrow">Selected profile</span>
    </div>
    <div class="track-grid">${tracks.map((track) => renderTrackCard(track, analysis)).join("")}</div>

    <section class="section-gap">
      <div class="panel-head">
        <div>
          <h4 class="panel-title">All 12 profiles</h4>
          <p class="panel-sub">Compare how each engine behaves across every edge case. Click a row to inspect that profile.</p>
        </div>
        <span class="eyebrow">Experiment matrix</span>
      </div>
      <div class="table-wrap">
        <table class="matrix">
          <thead>
            <tr>
              <th>Profile</th>
              <th>Classical · recommended</th>
              <th>Default · tentative</th>
              <th>Fuzzy · best track (score)</th>
              <th>Combined · ${policyName}</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </section>`;
}

function renderClassicalRule(rule) {
  const isSatisfied = rule.status === "true";
  const badge = isSatisfied
    ? '<span class="badge yes">Proven</span>'
    : rule.status === "unknown"
      ? '<span class="badge unknown">Unknown</span>'
      : '<span class="badge no">Not proven</span>';
  const conditions = rule.conditions.map((condition) => `
    <div class="cond ${esc(condition.status)}">
      <span class="cond-label">${esc(condition.label)}</span>
      <span class="cond-status ${esc(condition.status)}"><span class="st-dot"></span>${esc(condition.status)}</span>
    </div>`).join("");
  return `
    <article class="rule-card">
      <div class="rule-head">
        <h4 class="rule-title"><span class="head-kind">${esc(rule.head)}</span>(${esc(rule.track)})</h4>
        ${badge}
      </div>
      <div class="rule-conditions">${conditions}</div>
    </article>`;
}

function renderClassicalTab(analysis) {
  return `
    <div class="callout classical">
      <div class="callout-icon">∧</div>
      <div>
        <p class="callout-title">Closed-world Horn inference</p>
        <p class="callout-text">Every atom is true, false, or unknown. A rule fires only when all conditions are proven true; missing data blocks the rule just like false data, but the explanation preserves the distinction.</p>
      </div>
    </div>
    <div class="status-summary">
      <span class="eyebrow">Recommended</span>
      ${trackChips(analysis.classical.recommended, "No firm recommendation")}
    </div>
    <div class="rules-grid">${analysis.classical.rules.map(renderClassicalRule).join("")}</div>`;
}

function renderDefaultCard(ruleState) {
  const meta = defaultRuleMeta(ruleState.name);
  const statusClass = ruleState.status === "TENTATIVE"
    ? "tentative"
    : ruleState.status === "BLOCKED"
      ? "blocked"
      : "na";
  const badge = ruleState.status === "TENTATIVE"
    ? '<span class="badge tentative">Tentative</span>'
    : ruleState.status === "BLOCKED"
      ? '<span class="badge blocked">Blocked</span>'
      : '<span class="badge na">Not applicable</span>';
  const prereqs = (meta.prerequisites || []).map((atom) => `<span class="atom">${esc(atom)}</span>`).join("");
  const exceptions = (meta.exceptions || []).map((atom) => `<span class="atom exception">${esc(atom)}</span>`).join("");
  return `
    <article class="default-card ${statusClass}">
      <div class="default-head">
        <span class="default-name">${trackChip(ruleState.track)} ${esc(ruleState.name)}</span>
        ${badge}
      </div>
      <p class="default-desc">${esc(meta.description || "")}</p>
      <div class="default-meta">
        <div class="default-meta-row"><span class="default-meta-label">Requires</span><div class="atom-list">${prereqs || '<span class="muted">—</span>'}</div></div>
        <div class="default-meta-row"><span class="default-meta-label">Exceptions</span><div class="atom-list">${exceptions || '<span class="muted">—</span>'}</div></div>
      </div>
      <div class="default-reason">${esc(ruleState.reason)}</div>
    </article>`;
}

function formatDefaultAtom(atom) {
  if (!Array.isArray(atom)) return String(atom);
  if (atom[0] === "tentative" && atom.length === 2) return `tentative(${atom[1]})`;
  if (atom[0] === "not" && atom.length === 2) return `not ${formatDefaultAtom(atom[1])}`;
  if ((atom[0] === "ge" || atom[0] === "lt") && atom.length === 3) {
    return `${atom[1]} ${atom[0] === "ge" ? "≥" : "<"} ${atom[2]}`;
  }
  if (atom[0] === "passed" && atom.length === 2) return `passed(${atom[1]})`;
  return `${atom[0]}(${atom.slice(1).map(formatDefaultAtom).join(", ")})`;
}

function renderDefaultTab(analysis) {
  const d = analysis.default;
  const extensions = d.extensions || [];
  const conflicts = d.conflicts || [];
  const trace = (d.history || [])
    .filter((entry) => !["initial_facts", "recomputation"].includes(entry.event))
    .slice(-10)
    .map((entry) => {
      const target = entry.conclusion ? ` · ${formatDefaultAtom(entry.conclusion)}` : entry.rule ? ` · ${entry.rule}` : "";
      return `<div class="diff-item ${entry.event.includes("withdrawn") || entry.event === "fact_retracted" ? "removed" : entry.event.includes("derived") || entry.event === "fact_added" || entry.event === "fact_updated" ? "added" : "changed"}"><span class="mark">•</span><span><span class="mono">${esc(entry.event)}</span>${esc(target)}${entry.reason ? ` — ${esc(entry.reason)}` : ""}</span></div>`;
    }).join("");
  const conflictHtml = conflicts.length
    ? `<div class="diff-summary" style="margin-bottom:16px">
        <div class="diff-head" style="margin-bottom:4px">
          <h4 class="panel-title" style="font-size:13.5px">Inconsistent knowledge base — reasoning suspended</h4>
          <span class="eyebrow">${conflicts.length} conflict${conflicts.length === 1 ? "" : "s"}</span>
        </div>
        <div class="diff-list">${conflicts.map((conflict) => `<div class="diff-item removed"><span class="mark">!</span><span>${esc(conflict.message)}${conflict.sources?.length ? ` (sources: ${esc(conflict.sources.join(", "))})` : ""}</span></div>`).join("")}</div>
      </div>`
    : "";
  return `
    <div class="callout default">
      <div class="callout-icon">D</div>
      <div>
        <p class="callout-title">Revisable default reasoning</p>
        <p class="callout-text">A default concludes tentatively when its prerequisite is known true, its exceptions are not known true, and nothing known contradicts its conclusion. Missing data stays unknown; contradictory explicit facts suspend reasoning instead of silently choosing a side.</p>
      </div>
    </div>
    ${conflictHtml}
    <div class="status-summary">
      <span class="eyebrow">Classical firm</span>
      ${trackChips(analysis.classical.recommended, "None")}
      <span class="eyebrow" style="margin-left:8px">Default tentative</span>
      ${trackChips(d.tentative, "None")}
      <span class="eyebrow" style="margin-left:8px">Skeptical</span>
      ${trackChips(d.skeptical || [], "None")}
      <span class="badge neutral">${extensions.length} extension${extensions.length === 1 ? "" : "s"}</span>
    </div>
    <div class="default-grid">${d.rules.map(renderDefaultCard).join("")}</div>
    <div class="diff-summary" style="margin-top:16px">
      <div class="diff-head" style="margin-bottom:4px">
        <h4 class="panel-title" style="font-size:13.5px">Reasoning trace</h4>
        <span class="eyebrow">${(d.history || []).length} events</span>
      </div>
      <div class="diff-list">${trace || '<div class="diff-item none"><span class="mark">•</span><span>No revision events yet.</span></div>'}</div>
    </div>`;
}

function renderFuzzyCard(track, analysis) {
  const meta = state.data.trackMeta[track];
  const fuzzy = analysis.fuzzy.tracks[track];
  const isBest = analysis.fuzzy.best.includes(track) && analysis.fuzzy.top_score >= 40;
  const score = Math.min(100, Math.max(0, Number(fuzzy.score)));
  const inputs = fuzzy.inputs.map((input) => {
    const missing = input.value === null || input.value === undefined;
    const imputed = fuzzy.imputed.includes(input.attribute);
    const valueHtml = missing
      ? '<span class="badge imputed">missing → imputed</span>'
      : `<span>${esc(input.value)}</span>${imputed ? '<span class="badge imputed">imputed</span>' : ""}`;
    return `
      <div class="fuzzy-input-row">
        <span class="fuzzy-input-label">${esc(state.data.attributeLabels[input.attribute] || input.attribute)}</span>
        <span class="fuzzy-input-value">${valueHtml}</span>
      </div>`;
  }).join("");
  const fired = fuzzy.fired.length
    ? fuzzy.fired.map((firedRule) => `
        <div class="fired-row" title="Rule strength: ${esc(firedRule.strength)}">
          <span class="fired-rule">${esc(firedRule.rule)}</span>
          <div class="strength-track"><div class="strength-fill" style="width:${Math.max(0, Math.min(100, firedRule.strength * 100))}%"></div></div>
          <span class="fired-out">${esc(firedRule.output)}</span>
        </div>`).join("")
    : '<div class="fuzzy-empty">No rule fired for these inputs.</div>';

  return `
    <article class="fuzzy-card ${esc(track)} ${isBest ? "best" : ""}">
      <div class="fuzzy-top">
        <div class="track-title-wrap">
          <div class="track-badge">${esc(track)}</div>
          <div>
            <p class="track-name">${esc(meta?.name || track)}</p>
            <p class="track-full">${isBest ? "Best fuzzy fit" : "Mamdani score"}</p>
          </div>
        </div>
        <div class="score-ring" style="--score:${score}">
          <div class="score-ring-inner"><strong>${fmtScore(fuzzy.score)}</strong><span>${esc(fuzzy.label)}</span></div>
        </div>
      </div>
      <div class="fuzzy-inputs">${inputs}</div>
      <div>
        <p class="fired-title">Fired rules · strength</p>
        <div class="fired-list">${fired}</div>
      </div>
    </article>`;
}

function renderFuzzyTab(analysis) {
  const tracks = Object.keys(state.data.trackMeta);
  return `
    <div class="callout fuzzy">
      <div class="callout-icon">≈</div>
      <div>
        <p class="callout-title">Mamdani fuzzy inference</p>
        <p class="callout-text">Fuzzify inputs → evaluate ${state.data.fuzzyRuleCount} linguistic IF-THEN rules with min → clip and aggregate with max → defuzzify with the centroid. Missing values are imputed at the scale midpoint and flagged.</p>
      </div>
    </div>
    <div class="status-summary">
      <span class="eyebrow">Best fit</span>
      ${analysis.fuzzy.best.length
        ? `${trackChips(analysis.fuzzy.best)}<span class="badge neutral">${fmtScore(analysis.fuzzy.top_score)} · ${esc(analysis.fuzzy.tracks[analysis.fuzzy.best[0]].label)}</span>`
        : '<span class="badge na">All tracks low</span>'}
    </div>
    <div class="fuzzy-grid">${tracks.map((track) => renderFuzzyCard(track, analysis)).join("")}</div>`;
}

function defaultAttributeFor(student) {
  const missing = state.data.attributes.find((attr) => student[attr] === null || student[attr] === undefined);
  return missing || "programming";
}

function snapshotCard(analysis, title, label) {
  const combined = combinedFor(analysis);
  const defaultBadges = analysis.default.rules
    .filter((rule) => rule.status !== "n/a")
    .map((rule) => {
      const cls = rule.status === "TENTATIVE" ? "tentative" : rule.status === "BLOCKED" ? "blocked" : "na";
      const shortText = rule.status === "TENTATIVE" ? "tentative" : rule.status === "BLOCKED" ? "blocked" : "n/a";
      return `<span class="badge ${cls}" title="${esc(rule.name)} · ${esc(rule.reason)}">${esc(rule.name.split("_")[0])} ${shortText}</span>`;
    }).join("") || '<span class="muted">None</span>';
  const fuzzyScores = Object.entries(analysis.fuzzy.tracks)
    .map(([track, data]) => `<span class="badge neutral">${esc(track)} ${fmtScore(data.score)}</span>`)
    .join("");
  return `
    <div class="diff-card ${label === "After" ? "after" : ""}">
      <div class="diff-head">
        <span class="diff-title">${esc(title)}</span>
        <span class="eyebrow">${esc(label)}</span>
      </div>
      <div class="diff-method-row">
        <span class="diff-method-label">Classical</span>
        <div class="diff-method-val">${trackChips(analysis.classical.recommended, "None")}</div>
      </div>
      <div class="diff-method-row">
        <span class="diff-method-label">Default</span>
        <div class="diff-method-val">${defaultBadges}</div>
      </div>
      <div class="diff-method-row">
        <span class="diff-method-label">Fuzzy best</span>
        <div class="diff-method-val">${analysis.fuzzy.best.length ? trackChips(analysis.fuzzy.best) : '<span class="muted">None</span>'}${fuzzyScores ? `<span class="mono muted" style="font-size:10.5px">${fuzzyScores}</span>` : ""}</div>
      </div>
      <div class="diff-method-row">
        <span class="diff-method-label">Combined · ${state.combinedPolicy === "vote" ? "vote" : "gated"}</span>
        <div class="diff-method-val">${trackChips(combined?.recommended || [], "None")}${combined ? combinedBadge(combined.confidence) : ""}</div>
      </div>
    </div>`;
}

function diffConclusions(before, after) {
  const changes = [];
  const compareSets = (label, oldSet, newSet) => {
    oldSet.forEach((item) => {
      if (!newSet.includes(item)) changes.push({ kind: "removed", text: `${label}: ${item} removed` });
    });
    newSet.forEach((item) => {
      if (!oldSet.includes(item)) changes.push({ kind: "added", text: `${label}: ${item} added` });
    });
  };
  compareSets("Classical recommended", before.classical.recommended, after.classical.recommended);
  compareSets("Classical eligible", before.classical.eligible, after.classical.eligible);
  compareSets("Default tentative", before.default.tentative, after.default.tentative);
  compareSets("Fuzzy best", before.fuzzy.best, after.fuzzy.best);
  const beforeCombined = combinedFor(before);
  const afterCombined = combinedFor(after);
  const combinedName = state.combinedPolicy === "vote" ? "Combined equal vote" : "Combined gated";
  compareSets(
    combinedName,
    beforeCombined?.recommended || [],
    afterCombined?.recommended || []
  );
  if (beforeCombined?.confidence !== afterCombined?.confidence) {
    changes.push({
      kind: "changed",
      text: `${combinedName} confidence: ${beforeCombined?.confidence || "none"} → ${afterCombined?.confidence || "none"} (${afterCombined?.reason || ""})`,
    });
  }

  const beforeRules = Object.fromEntries(before.default.rules.map((r) => [r.name, r]));
  after.default.rules.forEach((rule) => {
    const oldRule = beforeRules[rule.name];
    if (!oldRule || oldRule.status === rule.status) return;
    changes.push({
      kind: rule.status === "BLOCKED" ? "removed" : oldRule.status === "BLOCKED" ? "added" : "changed",
      text: `${rule.name}: ${oldRule.status === "n/a" ? "not applicable" : oldRule.status.toLowerCase()} → ${rule.status === "n/a" ? "not applicable" : rule.status.toLowerCase()} (${rule.reason})`,
    });
  });

  Object.entries(after.fuzzy.tracks).forEach(([track, data]) => {
    const oldScore = before.fuzzy.tracks[track].score;
    if (Math.abs(oldScore - data.score) > 0.05) {
      changes.push({ kind: "changed", text: `Fuzzy ${track}: ${fmtScore(oldScore)} → ${fmtScore(data.score)} (${data.label})` });
    }
  });
  return changes;
}

function renderDiff(baseAnalysis, newAnalysis, overrideLabel) {
  const changes = diffConclusions(baseAnalysis, newAnalysis);
  const items = changes.length
    ? changes.map((change) => {
        const mark = change.kind === "added" ? "+" : change.kind === "removed" ? "−" : "→";
        return `<div class="diff-item ${change.kind}"><span class="mark">${mark}</span><span>${esc(change.text)}</span></div>`;
      }).join("")
    : '<div class="diff-item none"><span class="mark">•</span><span>No conclusions changed for this edit.</span></div>';
  return `
    <div class="diff-grid">
      ${snapshotCard(baseAnalysis, "Current profile", "Before")}
      ${snapshotCard(newAnalysis, overrideLabel || "Modified profile", "After")}
    </div>
    <div class="diff-summary">
      <div class="diff-head" style="margin-bottom:4px">
        <h4 class="panel-title" style="font-size:13.5px">What changed</h4>
        <span class="eyebrow">${changes.length} change${changes.length === 1 ? "" : "s"}</span>
      </div>
      <div class="diff-list">${items}</div>
    </div>`;
}

function renderWhatIfResult(student, analysis) {
  const wi = state.whatIf;
  if (wi && wi.error) {
    return `<div class="empty-state"><div class="emoji">!</div><strong>Evaluation failed</strong><p>${esc(wi.error)}</p></div>`;
  }
  if (wi && wi.loading) {
    return `<div class="empty-state"><span class="spinner"></span><strong>Running all three engines…</strong><p>Recomputing classical rules, defaults and fuzzy scores for the modified profile.</p></div>`;
  }
  if (wi && wi.result) {
    const changeText = wi.isNull ? `${state.data.attributeLabels[wi.attribute] || wi.attribute} → unknown` : `${state.data.attributeLabels[wi.attribute] || wi.attribute} → ${wi.value}`;
    return renderDiff(analysis, wi.result, changeText);
  }
  const revision = state.data.revision;
  const baseStudent = state.data.students.find((s) => s.id === revision.studentId);
  return `
    <div class="panel-head" style="margin-bottom:12px">
      <div>
        <h4 class="panel-title">Built-in demo · belief revision</h4>
        <p class="panel-sub">${esc(baseStudent?.id)} (${esc(baseStudent?.name)}) starts with unknown programming. Add <span class="mono">programming = 8</span> and watch the default conclusion get withdrawn.</p>
      </div>
    </div>
    ${renderDiff(revision.before, revision.after, "programming → 8")}`;
}

function renderWhatIfTab(student, analysis) {
  const wi = state.whatIf && state.whatIf.studentId === student.id ? state.whatIf : null;
  const attr = wi ? wi.attribute : defaultAttributeFor(student);
  const currentValue = student[attr];
  const isNull = wi ? !!wi.isNull : currentValue === null || currentValue === undefined;
  const value = wi && wi.value !== null && wi.value !== undefined ? wi.value : (currentValue ?? "");
  const options = state.data.attributes.map((attribute) =>
    `<option value="${esc(attribute)}" ${attribute === attr ? "selected" : ""}>${esc(state.data.attributeLabels[attribute] || attribute)}</option>`
  ).join("");
  return `
    <div class="callout whatif">
      <div class="callout-icon">↺</div>
      <div>
        <p class="callout-title">Belief revision &amp; what-if lab</p>
        <p class="callout-text">Change one fact for the current profile and re-evaluate all three engines live. This exposes non-monotonicity: a tentative default can appear or disappear when new information arrives.</p>
      </div>
    </div>
    <div class="whatif-layout">
      <form class="panel form-card" id="whatif-form">
        <div class="field">
          <label for="whatif-attribute">Attribute</label>
          <select class="input" id="whatif-attribute">${options}</select>
        </div>
        <div class="field">
          <label for="whatif-value">New value</label>
          <input class="input" id="whatif-value" type="number" step="0.1" value="${esc(value)}" ${isNull ? "disabled" : ""}>
        </div>
        <label class="check-row">
          <input type="checkbox" id="whatif-null" ${isNull ? "checked" : ""}>
          Mark as unknown (missing)
        </label>
        <div class="btn-row">
          <button class="btn primary" type="submit" ${wi?.loading ? "disabled" : ""}>
            ${wi?.loading ? '<span class="spinner"></span>Evaluating…' : "Apply new fact"}
          </button>
          <button class="btn" type="button" data-whatif-reset>Reset</button>
        </div>
        <div class="preset-box">
          <div class="preset-label">Classic belief-revision demo</div>
          <button class="btn preset-btn" type="button" data-preset-s10>Use S10 with programming = 8 →</button>
        </div>
      </form>
      <div class="whatif-result">${renderWhatIfResult(student, analysis)}</div>
    </div>`;
}

function renderTabContent(student, analysis) {
  switch (state.tab) {
    case "classical": return renderClassicalTab(analysis);
    case "default": return renderDefaultTab(analysis);
    case "fuzzy": return renderFuzzyTab(analysis);
    case "whatif": return renderWhatIfTab(student, analysis);
    default: return renderOverview(analysis);
  }
}

function renderMain() {
  const app = $("#app");
  if (!state.data) {
    app.innerHTML = '<div class="empty-state"><span class="spinner"></span><strong>Loading experiment…</strong></div>';
    return;
  }
  const student = currentStudent();
  const analysis = state.data.analyses[student.id];
  app.innerHTML = `
    ${renderHero(student)}
    ${renderCombinedBanner(analysis)}
    ${renderMethodCards(analysis)}
    ${renderTabs()}
    <div class="tab-panel" role="tabpanel">${renderTabContent(student, analysis)}</div>`;
}

function render() {
  if (!state.data) return;
  renderSidebar();
  renderTopbar();
  renderMain();
}

function closeSidebar() {
  $("#sidebar").classList.remove("open");
  $("#scrim").classList.remove("show");
}

function selectStudent(id, options = {}) {
  if (!state.data.students.some((s) => s.id === id)) return;
  if (state.selectedId !== id) {
    state.whatIf = null;
  }
  state.selectedId = id;
  closeSidebar();
  render();
  if (options.scrollTop !== false) {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" });
  }
}

async function evaluateWhatIf(studentId, attribute, value, isNull) {
  const baseStudent = state.data.students.find((s) => s.id === studentId);
  if (!baseStudent) return;
  const changed = { ...baseStudent, [attribute]: isNull ? null : value };
  const reqId = ++state.whatIfReq;
  state.whatIf = {
    studentId,
    attribute,
    value: isNull ? null : value,
    isNull,
    loading: true,
    result: null,
    error: null,
  };
  renderMain();
  try {
    const response = await fetch("/api/evaluate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ student: changed }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Evaluation failed");
    if (reqId !== state.whatIfReq || state.selectedId !== studentId) return;
    state.whatIf = {
      studentId,
      attribute,
      value: isNull ? null : value,
      isNull,
      loading: false,
      result: payload.analysis,
      error: null,
    };
  } catch (error) {
    if (reqId !== state.whatIfReq || state.selectedId !== studentId) return;
    state.whatIf = {
      studentId,
      attribute,
      value: isNull ? null : value,
      isNull,
      loading: false,
      result: null,
      error: error.message,
    };
  }
  renderMain();
}

function wireEvents() {
  $("#student-search").addEventListener("input", (event) => {
    state.search = event.target.value;
    renderSidebar();
  });

  $("#student-list").addEventListener("click", (event) => {
    const button = event.target.closest("[data-student-id]");
    if (button) selectStudent(button.dataset.studentId);
  });

  $("#menu-toggle").addEventListener("click", () => {
    $("#sidebar").classList.toggle("open");
    $("#scrim").classList.toggle("show");
  });
  $("#scrim").addEventListener("click", closeSidebar);
  $("#sidebar").addEventListener("click", (event) => {
    if (event.target.closest("[data-student-id]")) closeSidebar();
  });

  $("#theme-toggle").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("track-advisor-theme", next); } catch (_) {}
  });

  const app = $("#app");
  app.addEventListener("click", (event) => {
    const policyBtn = event.target.closest("[data-combined-policy]");
    if (policyBtn) {
      state.combinedPolicy = policyBtn.dataset.combinedPolicy === "vote" ? "vote" : "gated";
      render();
      return;
    }
    const preset = event.target.closest("[data-preset-s10]");
    if (preset) {
      if (state.selectedId !== "S10") state.whatIf = null;
      state.selectedId = "S10";
      state.tab = "whatif";
      state.whatIf = {
        studentId: "S10",
        attribute: "programming",
        value: 8,
        isNull: false,
        loading: false,
        result: state.data.revision.after,
        error: null,
      };
      closeSidebar();
      render();
      return;
    }
    if (event.target.closest("[data-whatif-reset]")) {
      state.whatIf = null;
      renderMain();
      return;
    }
    const row = event.target.closest("[data-select-student]");
    if (row) {
      selectStudent(row.dataset.selectStudent);
      return;
    }
    const tab = event.target.closest("[data-tab]");
    if (tab && !tab.disabled) {
      state.tab = tab.dataset.tab;
      renderMain();
    }
  });

  app.addEventListener("change", (event) => {
    if (event.target.id === "whatif-attribute") {
      const student = currentStudent();
      const attr = event.target.value;
      const input = $("#whatif-value");
      const nullBox = $("#whatif-null");
      const value = student[attr];
      const missing = value === null || value === undefined;
      input.value = missing ? "" : value;
      nullBox.checked = missing;
      input.disabled = missing;
    } else if (event.target.id === "whatif-null") {
      const input = $("#whatif-value");
      input.disabled = event.target.checked;
      if (event.target.checked) input.value = "";
    }
  });

  app.addEventListener("submit", (event) => {
    if (event.target.id !== "whatif-form") return;
    event.preventDefault();
    const student = currentStudent();
    const attribute = $("#whatif-attribute").value;
    const isNull = $("#whatif-null").checked;
    const raw = $("#whatif-value").value;
    let value = null;
    if (!isNull) {
      if (raw.trim() === "" || Number.isNaN(Number(raw))) {
        state.whatIf = {
          studentId: student.id,
          attribute,
          value: null,
          isNull: false,
          loading: false,
          result: null,
          error: "Enter a numeric value or mark the attribute as unknown.",
        };
        renderMain();
        return;
      }
      value = Number(raw);
    }
    evaluateWhatIf(student.id, attribute, value, isNull);
  });
}

async function init() {
  try {
    const savedTheme = localStorage.getItem("track-advisor-theme");
    if (savedTheme === "light" || savedTheme === "dark") {
      document.documentElement.dataset.theme = savedTheme;
    } else {
      document.documentElement.dataset.theme = "dark";
    }
  } catch (_) {}
  wireEvents();
  try {
    const response = await fetch("/api/data");
    if (!response.ok) throw new Error("Unable to load experiment data");
    state.data = await response.json();
    if (!state.data.students.some((s) => s.id === state.selectedId)) {
      state.selectedId = state.data.students[0]?.id;
    }
    render();
  } catch (error) {
    $("#app").innerHTML = `<div class="empty-state" style="margin-top:30px"><div class="emoji">!</div><strong>Could not load data</strong><p>${esc(error.message)}</p><p>Start the server with <span class="mono">python3 app.py</span> from the project root.</p></div>`;
  }
}

init();
