const jobId = document.body.dataset.batchJobId;
const selectedBatchResultIndex = document.body.dataset.selectedBatchResultIndex;
const initialActiveTab = document.body.dataset.activeTab || "single";

function selectTab(tabName) {
  document.querySelectorAll("[data-tab]").forEach((button) => {
    const isActive = button.dataset.tab === tabName;
    button.classList.toggle("is-active", isActive);
    button.setAttribute("aria-selected", String(isActive));
    button.tabIndex = isActive ? 0 : -1;
  });

  document.querySelectorAll("[data-tab-panel]").forEach((panel) => {
    panel.hidden = panel.dataset.tabPanel !== tabName;
  });
}

document.querySelectorAll("[data-tab]").forEach((button) => {
  button.addEventListener("click", () => {
    selectTab(button.dataset.tab);
  });
});

selectTab(initialActiveTab);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function statusClass(value) {
  return String(value ?? "").toLowerCase().replaceAll(" ", "-");
}

async function refreshBatchStatus(activeJobId) {
  const response = await fetch(`/api/batch/${activeJobId}`);
  if (!response.ok) {
    return;
  }

  const job = await response.json();
  const metrics = document.getElementById("batch-metrics");
  const results = document.getElementById("batch-results");
  const errors = document.getElementById("batch-errors");
  const dashboard = document.getElementById("batch-dashboard");
  if (!metrics || !results || !errors || !dashboard) {
    return;
  }

  dashboard.querySelector(".status-pill").textContent = job.status[0].toUpperCase() + job.status.slice(1);
  dashboard.querySelector(".status-pill").className = `status-pill status-${job.status}`;

  metrics.innerHTML = `
    <div class="metric-card"><span class="metric-label">Processed</span><strong>${job.processed} / ${job.total}</strong></div>
    <div class="metric-card"><span class="metric-label">Passed</span><strong>${job.passed}</strong></div>
    <div class="metric-card"><span class="metric-label">Review Needed</span><strong>${job.review_needed}</strong></div>
    <div class="metric-card"><span class="metric-label">Failed</span><strong>${job.failed}</strong></div>
  `;

  errors.innerHTML = job.errors
    .map((errorItem) => `<div class="message error">${escapeHtml(errorItem.filename)}: ${escapeHtml(errorItem.message)}</div>`)
    .join("");

  results.innerHTML = job.results
    .map(
      (item, index) => `
        <a
          class="batch-card-link${String(index) === selectedBatchResultIndex ? " is-active" : ""}"
          href="/batch/${encodeURIComponent(activeJobId)}/results/${index}"
          aria-label="Open details for ${escapeHtml(item.filename)}"
        >
          <article class="batch-card">
            <div class="result-header compact">
              <h3>${escapeHtml(item.filename)}</h3>
              <span class="status-pill status-${statusClass(item.summary_status)}">${escapeHtml(item.summary_status)}</span>
            </div>
            <p>OCR confidence ${escapeHtml(item.ocr_confidence)}% in ${escapeHtml(item.processing_seconds)}s</p>
            <p>${escapeHtml(item.government_warning_result.reason)}</p>
          </article>
        </a>
      `
    )
    .join("");

  if (job.status !== "complete") {
    window.setTimeout(() => refreshBatchStatus(activeJobId), 1500);
  }
}

if (jobId) {
  refreshBatchStatus(jobId);
}
