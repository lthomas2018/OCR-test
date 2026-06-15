const jobId = document.body.dataset.batchJobId;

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
    .map((errorItem) => `<div class="message error">${errorItem.filename}: ${errorItem.message}</div>`)
    .join("");

  results.innerHTML = job.results
    .map(
      (item) => `
        <article class="batch-card">
          <div class="result-header compact">
            <h3>${item.filename}</h3>
            <span class="status-pill status-${item.summary_status.toLowerCase().replaceAll(" ", "-")}">${item.summary_status}</span>
          </div>
          <p>OCR confidence ${item.ocr_confidence}% in ${item.processing_seconds}s</p>
          <p>${item.government_warning_result.reason}</p>
        </article>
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
