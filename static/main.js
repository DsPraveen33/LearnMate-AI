/* LearnMate – main.js */
"use strict";

/* ═══════════════════════════════════════════════════════════════════════════
   INDEX PAGE  (profile intake form)
══════════════════════════════════════════════════════════════════════════════ */
(function initIndexPage() {
  const form = document.getElementById("profileForm");
  if (!form) return;   // not on this page

  /* Hours slider sync */
  const slider    = document.getElementById("hoursRange");
  const hoursVal  = document.getElementById("hoursVal");
  const hoursHidden = document.getElementById("hours");

  slider.addEventListener("input", () => {
    hoursVal.textContent   = slider.value;
    hoursHidden.value      = slider.value;
  });

  /* Highlight radio cards on selection */
  document.querySelectorAll('.radio-card input[type="radio"]').forEach(radio => {
    radio.addEventListener("change", () => {
      document.querySelectorAll('.radio-card input[type="radio"]').forEach(r => {
        r.closest(".radio-card").classList.toggle("selected", r.checked);
      });
    });
  });

  /* Validation */
  function validate() {
    let ok = true;

    function err(id, msg) {
      const el = document.getElementById("error-" + id);
      if (el) el.textContent = msg;
      const input = document.getElementById(id) || document.querySelector(`[name="${id}"]`);
      if (input) input.classList.toggle("error", !!msg);
      if (msg) ok = false;
    }

    const name     = document.getElementById("name").value.trim();
    const interest = document.getElementById("interest").value;
    const level    = document.querySelector('[name="level"]:checked');
    const goal     = document.getElementById("goal").value.trim();

    err("name",     name     ? "" : "Please enter your name.");
    err("interest", interest ? "" : "Please select an area of interest.");
    err("level",    level    ? "" : "Please select your skill level.");
    err("goal",     goal     ? "" : "Please describe your learning goal.");

    return ok;
  }

  /* Submit */
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!validate()) return;

    const submitBtn  = document.getElementById("submitBtn");
    const btnText    = document.getElementById("spinner").previousElementSibling;
    const spinner    = document.getElementById("spinner");

    /* Swap to loading state */
    btnText.classList.add("hidden");
    spinner.classList.remove("hidden");
    submitBtn.disabled = true;

    const profile = {
      name:     document.getElementById("name").value.trim(),
      interest: document.getElementById("interest").value,
      level:    document.querySelector('[name="level"]:checked').value,
      goal:     document.getElementById("goal").value.trim(),
      hours:    document.getElementById("hours").value,
    };

    try {
      const res = await fetch("/api/generate", {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify(profile),
      });

      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.error || `Server error ${res.status}`);
      }

      /* Store roadmap in sessionStorage so roadmap page can read it */
      const roadmap = await res.json();
      sessionStorage.setItem("learnmate_roadmap",  JSON.stringify(roadmap));
      sessionStorage.setItem("learnmate_profile",  JSON.stringify(profile));

      window.location.href = "/roadmap";

    } catch (err) {
      alert("Could not generate roadmap: " + err.message);
      btnText.classList.remove("hidden");
      spinner.classList.add("hidden");
      submitBtn.disabled = false;
    }
  });
})();


/* ═══════════════════════════════════════════════════════════════════════════
   ROADMAP PAGE
══════════════════════════════════════════════════════════════════════════════ */
(function initRoadmapPage() {
  const container = document.getElementById("stagesContainer");
  if (!container) return;   // not on this page

  /* ── Load data ── */
  let roadmap = null;
  let profile = null;
  let progress = {};   // { "1": true, "2": false, … }

  try {
    roadmap = JSON.parse(sessionStorage.getItem("learnmate_roadmap") || "null");
    profile = JSON.parse(sessionStorage.getItem("learnmate_profile") || "null");
  } catch (_) { /* ignore parse errors */ }

  if (!roadmap || !profile) {
    /* Nothing in session – redirect back to form */
    window.location.href = "/";
    return;
  }

  /* ── Populate profile bar ── */
  function setEl(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val || "—";
  }
  setEl("pb-name",     profile.name);
  setEl("pb-interest", profile.interest);
  setEl("pb-level",    profile.level);
  setEl("pb-goal",     profile.goal);
  setEl("pb-hours",    profile.hours + " hrs/week");

  /* ── Populate summary & stats ── */
  setEl("roadmapSummary", roadmap.summary || "");
  setEl("statStages",     (roadmap.stages || []).length);
  setEl("statDuration",   roadmap.total_duration || "—");

  /* ── Tips ── */
  const tipsCard = document.getElementById("tipsCard");
  const tipsList = document.getElementById("tipsList");
  if (roadmap.tips && roadmap.tips.length) {
    roadmap.tips.forEach(tip => {
      const li = document.createElement("li");
      li.textContent = tip;
      tipsList.appendChild(li);
    });
    tipsCard.style.display = "";
  }

  /* ── Progress helpers ── */
  function updateProgressUI() {
    const total     = (roadmap.stages || []).length;
    const done      = Object.values(progress).filter(Boolean).length;
    const pct       = total ? Math.round((done / total) * 100) : 0;
    setEl("statProgress",  pct + "%");
    setEl("progressLabel", `${done} of ${total} stages completed`);
    const fill = document.getElementById("progressFill");
    if (fill) fill.style.width = pct + "%";
  }

  /* ── Persist progress to server ── */
  async function saveProgress(stageId, completed) {
    try {
      await fetch("/api/progress", {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify({ stage_id: stageId, completed }),
      });
    } catch (_) { /* best-effort */ }
  }

  /* ── Build stage cards ── */
  function buildStages(stages) {
    container.innerHTML = "";
    stages.forEach(stage => {
      const id     = String(stage.id);
      const isDone = !!progress[id];

      const card   = document.createElement("div");
      card.className  = "stage-card" + (isDone ? " completed" : "");
      card.dataset.id = id;

      /* Header */
      const header = document.createElement("div");
      header.className = "stage-header";
      header.innerHTML = `
        <div class="stage-check" data-check="${id}" title="Mark as complete" role="checkbox" aria-checked="${isDone}">
          ${isDone ? "✓" : ""}
        </div>
        <span class="stage-num">Stage ${stage.id}</span>
        <span class="stage-title-text">${escHtml(stage.title)}</span>
        <span class="stage-duration">⏱ ${escHtml(stage.duration)}</span>
        <span class="stage-chevron">▾</span>
      `;

      /* Body */
      const body = document.createElement("div");
      body.className = "stage-body";
      body.innerHTML = `
        ${buildTagSection("📚 Topics", stage.topics || [], "")}
        ${buildTagSection("🛠 Projects & Practice", stage.projects || [], "tag-project")}
        ${buildTagSection("🔗 Resources", stage.resources || [], "tag-resource")}
        <button class="btn ${isDone ? "complete-btn done" : "btn-primary complete-btn"}" data-action="toggle" data-id="${id}">
          ${isDone ? "✓ Completed" : "Mark as Completed"}
        </button>
      `;

      card.appendChild(header);
      card.appendChild(body);
      container.appendChild(card);

      /* Toggle open/close */
      header.addEventListener("click", (e) => {
        if (e.target.dataset.check || e.target.closest("[data-check]")) return;
        card.classList.toggle("open");
      });

      /* Check mark click */
      const checkEl = header.querySelector("[data-check]");
      checkEl.addEventListener("click", (e) => {
        e.stopPropagation();
        toggleStage(id);
      });

      /* Button click */
      body.querySelector("[data-action='toggle']").addEventListener("click", () => toggleStage(id));
    });

    updateProgressUI();
  }

  function buildTagSection(title, items, tagClass) {
    if (!items.length) return "";
    const tags = items.map(i => `<span class="tag ${tagClass}">${escHtml(i)}</span>`).join("");
    return `<p class="stage-section-title">${title}</p><div class="tag-list">${tags}</div>`;
  }

  function toggleStage(id) {
    progress[id] = !progress[id];
    sessionStorage.setItem("learnmate_progress", JSON.stringify(progress));
    saveProgress(id, progress[id]);

    const card    = container.querySelector(`[data-id="${id}"]`);
    const check   = card.querySelector("[data-check]");
    const btn     = card.querySelector("[data-action='toggle']");
    const isDone  = progress[id];

    card.classList.toggle("completed", isDone);
    check.innerHTML  = isDone ? "✓" : "";
    check.setAttribute("aria-checked", isDone);
    btn.textContent  = isDone ? "✓ Completed" : "Mark as Completed";
    btn.className    = isDone ? "btn complete-btn done" : "btn btn-primary complete-btn";

    updateProgressUI();
  }

  function escHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /* Restore saved progress from sessionStorage */
  try {
    const saved = sessionStorage.getItem("learnmate_progress");
    if (saved) progress = JSON.parse(saved);
  } catch (_) {}

  buildStages(roadmap.stages || []);

  /* ── Adapt modal ── */
  const adaptBtn    = document.getElementById("adaptBtn");
  const adaptModal  = document.getElementById("adaptModal");
  const adaptClose  = document.getElementById("adaptClose");
  const adaptCancel = document.getElementById("adaptCancel");
  const adaptForm   = document.getElementById("adaptForm");
  const adaptHoursRange = document.getElementById("adapt-hours-range");
  const adaptHoursVal   = document.getElementById("adapt-hours-val");
  const adaptHoursHidden = document.getElementById("adapt-hours");

  /* Pre-fill adapt modal with current profile */
  function openAdaptModal() {
    const interestSel = document.getElementById("adapt-interest");
    if (interestSel && profile.interest) {
      [...interestSel.options].forEach(o => {
        o.selected = o.value === profile.interest;
      });
    }
    const levelRadio = adaptModal.querySelector(`[name="level"][value="${profile.level}"]`);
    if (levelRadio) levelRadio.checked = true;
    const hrs = parseInt(profile.hours) || 10;
    adaptHoursRange.value    = hrs;
    adaptHoursHidden.value   = hrs;
    adaptHoursVal.textContent = hrs;
    adaptModal.classList.remove("hidden");
  }

  adaptBtn   && adaptBtn.addEventListener("click", openAdaptModal);
  adaptClose && adaptClose.addEventListener("click", () => adaptModal.classList.add("hidden"));
  adaptCancel && adaptCancel.addEventListener("click", () => adaptModal.classList.add("hidden"));

  adaptHoursRange.addEventListener("input", () => {
    adaptHoursVal.textContent  = adaptHoursRange.value;
    adaptHoursHidden.value     = adaptHoursRange.value;
  });

  /* Close on backdrop click */
  adaptModal && adaptModal.addEventListener("click", (e) => {
    if (e.target === adaptModal) adaptModal.classList.add("hidden");
  });

  adaptForm && adaptForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    adaptModal.classList.add("hidden");

    const overlay = document.getElementById("loadingOverlay");
    overlay && overlay.classList.remove("hidden");

    const levelRadio = adaptForm.querySelector('[name="level"]:checked');
    const updates = {
      interest: document.getElementById("adapt-interest").value || undefined,
      level:    levelRadio ? levelRadio.value : undefined,
      goal:     document.getElementById("adapt-goal").value.trim() || undefined,
      hours:    document.getElementById("adapt-hours").value || undefined,
    };
    /* Remove undefined keys */
    Object.keys(updates).forEach(k => updates[k] === undefined && delete updates[k]);

    try {
      const res = await fetch("/api/adapt", {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify(updates),
      });
      if (!res.ok) throw new Error(`Server error ${res.status}`);

      roadmap  = await res.json();
      profile  = { ...profile, ...updates };
      progress = {};
      sessionStorage.setItem("learnmate_roadmap",  JSON.stringify(roadmap));
      sessionStorage.setItem("learnmate_profile",  JSON.stringify(profile));
      sessionStorage.removeItem("learnmate_progress");

      /* Refresh profile bar */
      setEl("pb-interest", profile.interest);
      setEl("pb-level",    profile.level);
      setEl("pb-goal",     profile.goal);
      setEl("pb-hours",    profile.hours + " hrs/week");

      /* Re-render */
      setEl("roadmapSummary", roadmap.summary || "");
      setEl("statStages",     (roadmap.stages || []).length);
      setEl("statDuration",   roadmap.total_duration || "—");

      /* Tips */
      tipsList.innerHTML = "";
      (roadmap.tips || []).forEach(tip => {
        const li = document.createElement("li");
        li.textContent = tip;
        tipsList.appendChild(li);
      });
      tipsCard.style.display = roadmap.tips && roadmap.tips.length ? "" : "none";

      buildStages(roadmap.stages || []);

    } catch (err) {
      alert("Could not adapt roadmap: " + err.message);
    } finally {
      overlay && overlay.classList.add("hidden");
    }
  });

})();
