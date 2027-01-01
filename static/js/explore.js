/**
 * Explore page: search, field filtering, detail modal, and 2-3 career comparison.
 */
document.addEventListener("DOMContentLoaded", () => {
  const dataEl = document.getElementById("careers-data");
  if (!dataEl) return;

  const careers = JSON.parse(dataEl.textContent || "[]");
  const traitLabels = JSON.parse(
    (document.getElementById("trait-labels-data")?.textContent) || "{}"
  );
  const careersById = Object.fromEntries(careers.map((c) => [c.id, c]));

  const grid = document.getElementById("careers-grid");
  const emptyState = document.getElementById("explore-empty");
  const countEl = document.getElementById("explore-count");
  const searchInput = document.getElementById("career-search");
  const filterTabs = Array.from(document.querySelectorAll(".filter-tab"));
  const resetBtn = document.getElementById("reset-explore-btn");

  const compareTray = document.getElementById("compare-tray");
  const compareTrayLabel = document.getElementById("compare-tray-label");
  const comparePills = document.getElementById("compare-pills");
  const clearCompareBtn = document.getElementById("clear-compare-btn");
  const openCompareBtn = document.getElementById("open-compare-btn");

  const detailModal = document.getElementById("detail-modal");
  const detailModalBody = document.getElementById("detail-modal-body");
  const detailModalClose = document.getElementById("detail-modal-close");

  const compareModal = document.getElementById("compare-modal");
  const compareModalBody = document.getElementById("compare-modal-body");
  const compareModalClose = document.getElementById("compare-modal-close");

  const params = new URLSearchParams(window.location.search);
  let activeField = params.get("field") || "All";
  let searchQuery = "";
  let selectedIds = [];

  const escapeHtml = (str) =>
    String(str ?? "").replace(/[&<>"']/g, (ch) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch])
    );

  const topTraitsFor = (career) => {
    const entries = Object.entries(career.ratings || {});
    entries.sort((a, b) => b[1] - a[1]);
    return entries.slice(0, 3).map(([key, score]) => `${traitLabels[key] || key} (${score}/5)`);
  };

  const renderCompareTray = () => {
    if (selectedIds.length === 0) {
      compareTray.hidden = true;
      return;
    }
    compareTray.hidden = false;
    compareTrayLabel.textContent = `${selectedIds.length} of 3 selected`;
    openCompareBtn.disabled = selectedIds.length < 2;

    comparePills.innerHTML = selectedIds
      .map((id) => {
        const c = careersById[id];
        return `<span class="compare-pill">${escapeHtml(c.title)} <button type="button" data-remove-id="${escapeHtml(id)}" aria-label="Remove ${escapeHtml(c.title)}">&times;</button></span>`;
      })
      .join("");
  };

  const toggleSelect = (id) => {
    if (selectedIds.includes(id)) {
      selectedIds = selectedIds.filter((item) => item !== id);
    } else if (selectedIds.length < 3) {
      selectedIds.push(id);
    } else {
      window.alert("You can compare up to 3 careers at a time. Remove one to add another.");
    }
    renderCompareTray();
    renderGrid();
  };

  const openDetail = (id) => {
    const c = careersById[id];
    if (!c) return;
    detailModalBody.innerHTML = `
      <span class="field-tag">${escapeHtml(c.field)}</span>
      <h2 id="detail-modal-title" class="modal-title" style="margin-top:10px">${escapeHtml(c.title)}</h2>
      <p style="color:var(--muted);margin-top:8px">${escapeHtml(c.summary)}</p>

      <div class="detail-section">
        <h3>Work style &amp; day-to-day</h3>
        <p>${escapeHtml(c.work_style)}</p>
        <p style="margin-top:6px;color:var(--muted)">${escapeHtml(c.day_to_day)}</p>
      </div>

      <div class="detail-section">
        <h3>Path &amp; typical environments</h3>
        <p>${escapeHtml(c.education_path)}</p>
        <p style="margin-top:6px;color:var(--muted)"><strong>Environments:</strong> ${escapeHtml((c.environments || []).join(", "))}</p>
      </div>

      <div class="detail-section">
        <h3>Key skills</h3>
        <div class="tag-cloud">
          ${(c.skills || []).map((s) => `<span class="skill-chip">${escapeHtml(s)}</span>`).join("")}
        </div>
      </div>

      <div class="detail-section">
        <h3>Step-by-step roadmap</h3>
        <ol class="roadmap-list">
          ${(c.roadmap || []).map((step, i) => `<li><span class="roadmap-step-num">${i + 1}</span><span>${escapeHtml(step)}</span></li>`).join("")}
        </ol>
      </div>

      <div class="detail-section">
        <h3>Helpful to keep in mind</h3>
        <p style="color:var(--muted)">${escapeHtml(c.challenges)}</p>
      </div>
    `;
    detailModal.hidden = false;
    document.body.style.overflow = "hidden";
  };

  const openCompare = () => {
    if (selectedIds.length < 2) return;
    const chosen = selectedIds.map((id) => careersById[id]).filter(Boolean);

    const row = (label, renderer) => `
      <tr>
        <th class="row-label" scope="row">${escapeHtml(label)}</th>
        ${chosen.map((c) => `<td>${renderer(c)}</td>`).join("")}
      </tr>
    `;

    compareModalBody.innerHTML = `
      <table class="compare-table">
        <thead>
          <tr>
            <th class="row-label">Attribute</th>
            ${chosen.map((c) => `<th><span class="field-tag">${escapeHtml(c.field)}</span><div style="margin-top:6px">${escapeHtml(c.title)}</div></th>`).join("")}
          </tr>
        </thead>
        <tbody>
          ${row("Overview", (c) => escapeHtml(c.summary))}
          ${row("Work style", (c) => escapeHtml(c.work_style))}
          ${row("Strongest traits", (c) => escapeHtml(topTraitsFor(c).join(" · ")))}
          ${row("Helpful subjects", (c) => escapeHtml((c.subjects || []).join(", ")))}
          ${row("Key skills", (c) => `<div class="tag-cloud">${(c.skills || []).map((s) => `<span class="skill-chip">${escapeHtml(s)}</span>`).join("")}</div>`)}
          ${row("Education path", (c) => escapeHtml(c.education_path))}
          ${row("First roadmap step", (c) => escapeHtml((c.roadmap || [])[0] || ""))}
          ${row("Challenges", (c) => escapeHtml(c.challenges))}
        </tbody>
      </table>
      <p style="margin-top:14px;font-size:0.84rem;color:var(--muted)">
        Comparison focuses on strengths, skills, work style, and pathways—no invented salaries or unverified statistics are included.
      </p>
    `;
    compareModal.hidden = false;
    document.body.style.overflow = "hidden";
  };

  const closeModals = () => {
    detailModal.hidden = true;
    compareModal.hidden = true;
    document.body.style.overflow = "";
  };

  const renderGrid = () => {
    const q = searchQuery.trim().toLowerCase();
    const filtered = careers.filter((c) => {
      if (activeField !== "All" && c.field !== activeField) return false;
      if (!q) return true;
      const haystack = [
        c.title,
        c.field,
        c.summary,
        c.work_style,
        ...(c.skills || []),
        ...(c.subjects || []),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(q);
    });

    countEl.textContent = `Showing ${filtered.length} of ${careers.length} careers`;
    emptyState.hidden = filtered.length > 0;

    grid.innerHTML = filtered
      .map((c) => {
        const isSelected = selectedIds.includes(c.id);
        return `
          <article class="career-card ${isSelected ? "is-selected" : ""}">
            <div class="career-card-head">
              <span class="field-tag">${escapeHtml(c.field)}</span>
              <label class="compare-check">
                <input type="checkbox" data-compare-id="${escapeHtml(c.id)}" ${isSelected ? "checked" : ""} />
                <span>Compare</span>
              </label>
            </div>
            <h2 class="career-card-title">${escapeHtml(c.title)}</h2>
            <p class="career-card-summary">${escapeHtml(c.summary)}</p>
            <p class="career-card-subjects"><strong>Subjects:</strong> ${escapeHtml((c.subjects || []).slice(0, 3).join(", "))}</p>
            <div class="career-card-actions">
              <button type="button" class="text-link-btn" data-detail-id="${escapeHtml(c.id)}">View roadmap &rarr;</button>
            </div>
          </article>
        `;
      })
      .join("");
  };

  // Sync active tab UI
  const setActiveField = (field) => {
    activeField = field;
    filterTabs.forEach((tab) => {
      const match = tab.dataset.field === field;
      tab.classList.toggle("active", match);
      tab.setAttribute("aria-selected", String(match));
    });
    renderGrid();
  };

  filterTabs.forEach((tab) => {
    tab.addEventListener("click", () => setActiveField(tab.dataset.field));
  });

  searchInput.addEventListener("input", () => {
    searchQuery = searchInput.value;
    renderGrid();
  });

  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      searchQuery = "";
      searchInput.value = "";
      setActiveField("All");
    });
  }

  grid.addEventListener("change", (event) => {
    if (event.target.matches("[data-compare-id]")) {
      toggleSelect(event.target.dataset.compareId);
    }
  });

  grid.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-detail-id]");
    if (btn) openDetail(btn.dataset.detailId);
  });

  comparePills.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-remove-id]");
    if (btn) toggleSelect(btn.dataset.removeId);
  });

  clearCompareBtn.addEventListener("click", () => {
    selectedIds = [];
    renderCompareTray();
    renderGrid();
  });

  openCompareBtn.addEventListener("click", openCompare);
  detailModalClose.addEventListener("click", closeModals);
  compareModalClose.addEventListener("click", closeModals);

  [detailModal, compareModal].forEach((modal) => {
    modal.addEventListener("click", (event) => {
      if (event.target === modal) closeModals();
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeModals();
  });

  setActiveField(["All", "Science", "Commerce", "Arts", "Vocational"].includes(activeField) ? activeField : "All");
});
