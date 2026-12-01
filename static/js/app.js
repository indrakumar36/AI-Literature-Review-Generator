/* Frontend state hydration, interactive charts, and API actions for AI-PR-010 */

const AppState = {
    data: null,
    charts: {},
};

function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function showToast(message, type = "primary") {
    const container = document.getElementById("toastContainer");
    if (!container) return;
    const toastEl = document.createElement("div");
    toastEl.className = `toast align-items-center text-bg-${type} border-0 show mb-2`;
    toastEl.setAttribute("role", "alert");
    toastEl.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">${escapeHtml(message)}</div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>
    `;
    container.appendChild(toastEl);
    setTimeout(() => toastEl.remove(), 4500);
}

async function fetchWorkspaceState() {
    const res = await fetch("/api/state");
    if (!res.ok) throw new Error("Failed to load workspace state");
    const data = await res.json();
    AppState.data = data;
    updateTopbarBadges(data);
    return data;
}

function updateTopbarBadges(data) {
    const countBadge = document.getElementById("topbarPaperCount");
    const scoreBadge = document.getElementById("topbarQualityScore");
    if (countBadge) {
        const n = (data.papers || []).length;
        countBadge.textContent = `${n} Paper${n === 1 ? "" : "s"} Loaded`;
    }
    if (scoreBadge) {
        const score = data.review?.quality_score?.overall_score;
        scoreBadge.textContent = score ? `Quality: ${score}/100` : "No Review Yet";
    }
}

function destroyChart(id) {
    if (AppState.charts[id]) {
        AppState.charts[id].destroy();
        delete AppState.charts[id];
    }
}

function emptyStateHtml(title, subtitle) {
    return `
        <div class="saas-card p-5 text-center my-3">
            <div class="mb-3 text-primary fs-1"><i class="bi bi-journal-arrow-up"></i></div>
            <h5 class="fw-bold text-dark">${escapeHtml(title)}</h5>
            <p class="text-muted mb-3">${escapeHtml(subtitle)}</p>
            <a href="/upload" class="btn btn-primary px-4"><i class="bi bi-cloud-upload me-2"></i>Upload Research PDFs</a>
        </div>
    `;
}

// -------------------- Global Actions --------------------

async function clearWorkspace() {
    if (!confirm("Clear all uploaded papers, analyses, and generated reports from this workspace?")) return;
    const res = await fetch("/api/clear", { method: "POST" });
    if (res.ok) {
        showToast("Workspace cleared successfully.", "info");
        await initCurrentPage();
    } else {
        showToast("Could not clear workspace.", "danger");
    }
}

async function deletePaper(paperId) {
    if (!confirm("Remove this paper and recompute themes, citations, and literature review?")) return;
    const res = await fetch(`/api/papers/${encodeURIComponent(paperId)}`, { method: "DELETE" });
    if (res.ok) {
        showToast("Paper removed and analytics updated.", "success");
        await initCurrentPage();
    } else {
        showToast("Failed to remove paper.", "danger");
    }
}

async function triggerExportBundle(buttonEl) {
    if (buttonEl) {
        buttonEl.disabled = true;
        buttonEl.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Generating PDF & DOCX...`;
    }
    try {
        const res = await fetch("/api/export", { method: "POST" });
        const payload = await res.json();
        if (!res.ok) {
            showToast(payload.message || payload.error || "Export failed", "danger");
            return null;
        }
        showToast("Export bundle generated (PDF, DOCX, MD, JSON)!", "success");
        await fetchWorkspaceState();
        return payload.bundle;
    } finally {
        if (buttonEl) {
            buttonEl.disabled = false;
            buttonEl.innerHTML = `<i class="bi bi-file-earmark-arrow-down me-2"></i>Generate & Save Export Bundle`;
        }
    }
}

// -------------------- Page 1: Dashboard --------------------

function renderDashboard(data) {
    const papers = data.papers || [];
    const themes = data.themes_data?.themes || [];
    const gaps = data.gaps_data?.gaps || [];
    const citMetrics = data.citations_data?.summary_metrics || {};
    const qualityScore = data.review?.quality_score?.overall_score || 0;

    document.getElementById("kpiPapers").textContent = papers.length;
    document.getElementById("kpiThemes").textContent = themes.length;
    document.getElementById("kpiGaps").textContent = gaps.length;
    document.getElementById("kpiScore").textContent = qualityScore ? `${qualityScore}/100` : "—";
    document.getElementById("kpiRefs").textContent = citMetrics.total_references_extracted ?? 0;
    document.getElementById("kpiYearSpan").textContent = citMetrics.year_span || "Not detected";

    const listEl = document.getElementById("dashboardPaperList");
    if (!papers.length) {
        listEl.innerHTML = emptyStateHtml("No Research Papers Analyzed Yet", "Upload 2 or more academic PDFs to unlock automated summaries, theme clusters, citation trends, research gaps, and a full 12-section review.");
    } else {
        listEl.innerHTML = papers.map(p => `
            <div class="d-flex justify-content-between align-items-start border-bottom py-3">
                <div class="pe-3">
                    <div class="fw-semibold text-dark">${escapeHtml(p.title)}</div>
                    <div class="small text-muted mt-1">
                        <span><i class="bi bi-people me-1"></i>${escapeHtml((p.authors || []).slice(0, 3).join(", ") || "Authors not detected")}</span>
                        <span class="mx-2">•</span>
                        <span><i class="bi bi-calendar3 me-1"></i>${p.year || "Year n.d."}</span>
                        <span class="mx-2">•</span>
                        <span>${p.stats?.word_count || 0} words</span>
                    </div>
                </div>
                <span class="badge bg-primary-subtle text-primary">${p.page_count} pg</span>
            </div>
        `).join("");
    }

    // Chart 1: Theme Prevalence
    destroyChart("dashThemeChart");
    const themeCanvas = document.getElementById("dashThemeChart");
    if (themeCanvas && themes.length) {
        AppState.charts.dashThemeChart = new Chart(themeCanvas, {
            type: "bar",
            data: {
                labels: themes.map(t => t.label.slice(0, 26)),
                datasets: [{
                    label: "Prevalence (%)",
                    data: themes.map(t => t.prevalence_pct),
                    backgroundColor: ["#1d4ed8", "#0ea5e9", "#0f294a", "#3b82f6", "#6366f1"],
                    borderRadius: 6,
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true, max: 100 } }
            }
        });
    }

    // Chart 2: Publication Year Trend
    destroyChart("dashTrendChart");
    const trendCanvas = document.getElementById("dashTrendChart");
    const yearDist = data.citations_data?.year_distribution || [];
    if (trendCanvas && yearDist.length) {
        AppState.charts.dashTrendChart = new Chart(trendCanvas, {
            type: "line",
            data: {
                labels: yearDist.map(y => y.year),
                datasets: [{
                    label: "Papers Published",
                    data: yearDist.map(y => y.count),
                    borderColor: "#1d4ed8",
                    backgroundColor: "rgba(37, 99, 235, 0.14)",
                    fill: true,
                    tension: 0.3,
                    pointRadius: 5,
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } }
            }
        });
    }
}

// -------------------- Page 2: Upload Research Papers --------------------

function initUploadPage(data) {
    const dropzone = document.getElementById("pdfDropzone");
    const fileInput = document.getElementById("pdfFileInput");
    const queueList = document.getElementById("selectedQueueList");
    const uploadBtn = document.getElementById("startAnalysisBtn");
    let selectedFiles = [];

    function renderSelectedQueue() {
        if (!selectedFiles.length) {
            queueList.innerHTML = `<div class="text-muted small">No new files queued. Drag and drop PDFs above or click to browse.</div>`;
            uploadBtn.disabled = true;
            return;
        }
        uploadBtn.disabled = false;
        queueList.innerHTML = selectedFiles.map((f, idx) => `
            <div class="d-flex justify-content-between align-items-center py-2 border-bottom">
                <div>
                    <i class="bi bi-file-earmark-pdf text-danger me-2"></i>
                    <span class="fw-medium">${escapeHtml(f.name)}</span>
                    <span class="text-muted small ms-2">(${(f.size / 1024).toFixed(1)} KB)</span>
                </div>
                <button class="btn btn-sm btn-outline-secondary remove-q-btn" data-idx="${idx}"><i class="bi bi-x"></i></button>
            </div>
        `).join("");
        queueList.querySelectorAll(".remove-q-btn").forEach(btn => {
            btn.addEventListener("click", () => {
                selectedFiles.splice(Number(btn.dataset.idx), 1);
                renderSelectedQueue();
            });
        });
    }

    function addFiles(fileList) {
        for (const f of fileList) {
            if (!selectedFiles.some(x => x.name === f.name && x.size === f.size)) {
                selectedFiles.push(f);
            }
        }
        renderSelectedQueue();
    }

    dropzone.addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", (e) => addFiles(e.target.files));
    dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
        addFiles(e.dataTransfer.files);
    });

    uploadBtn.addEventListener("click", async () => {
        if (!selectedFiles.length) return;
        const formData = new FormData();
        selectedFiles.forEach(f => formData.append("files", f));
        formData.append("custom_title", document.getElementById("uploadCustomTitle").value || "");
        formData.append("research_focus", document.getElementById("uploadFocus").value || "");
        formData.append("citation_style", document.getElementById("uploadCitationStyle").value || "APA");
        formData.append("use_external_llm", document.getElementById("uploadUseLlm").checked ? "true" : "false");

        const progressBox = document.getElementById("analysisProgressBox");
        const progressBar = document.getElementById("analysisProgressBar");
        const progressText = document.getElementById("analysisProgressText");
        progressBox.classList.remove("d-none");
        uploadBtn.disabled = true;

        const poller = setInterval(async () => {
            try {
                const pRes = await fetch("/api/progress");
                const prog = await pRes.json();
                const pct = Math.min(95, Math.max(10, Math.round((prog.step / prog.total_steps) * 100)));
                progressBar.style.width = `${pct}%`;
                progressText.textContent = prog.message || "Processing...";
            } catch (_) {}
        }, 500);

        try {
            const res = await fetch("/api/upload", { method: "POST", body: formData });
            const result = await res.json();
            clearInterval(poller);

            if (!res.ok) {
                progressBar.classList.replace("bg-primary", "bg-danger");
                progressText.textContent = result.error || "Upload failed.";
                showToast(result.error || "Upload failed.", "danger");
                uploadBtn.disabled = false;
                return;
            }

            progressBar.style.width = "100%";
            progressBar.classList.remove("progress-bar-animated");
            progressText.textContent = `Completed! Added ${result.added_count} paper(s).`;
            selectedFiles = [];
            renderSelectedQueue();
            showToast(`Successfully processed ${result.added_count} research paper(s)!`, "success");
            const fresh = await fetchWorkspaceState();
            renderUploadedPapersTable(fresh);
        } catch (err) {
            clearInterval(poller);
            showToast("Network error during upload.", "danger");
            uploadBtn.disabled = false;
        }
    });

    renderSelectedQueue();
    renderUploadedPapersTable(data);
}

function renderUploadedPapersTable(data) {
    const target = document.getElementById("uploadedPapersContainer");
    if (!target) return;
    const papers = data.papers || [];
    const failed = data.failed_uploads || [];

    let failedHtml = "";
    if (failed.length) {
        failedHtml = `
            <div class="alert alert-warning mb-3">
                <strong>Skipped / Invalid Files:</strong>
                <ul class="mb-0 mt-1">
                    ${failed.map(f => `<li><code>${escapeHtml(f.filename)}</code>: ${escapeHtml(f.error)}</li>`).join("")}
                </ul>
            </div>
        `;
    }

    if (!papers.length) {
        target.innerHTML = failedHtml + `<div class="text-muted small">No papers currently stored in workspace.</div>`;
        return;
    }

    target.innerHTML = failedHtml + `
        <div class="table-responsive">
            <table class="table table-hover align-middle mb-0">
                <thead class="table-light">
                    <tr>
                        <th>Title & File</th>
                        <th>Authors</th>
                        <th>Year</th>
                        <th>Pages / Words</th>
                        <th>Metadata Status</th>
                        <th class="text-end">Action</th>
                    </tr>
                </thead>
                <tbody>
                    ${papers.map(p => `
                        <tr>
                            <td>
                                <div class="fw-semibold text-dark">${escapeHtml(p.title)}</div>
                                <div class="small text-muted">${escapeHtml(p.filename)} (${p.file_size_kb} KB)</div>
                            </td>
                            <td class="small">${escapeHtml((p.authors || []).slice(0, 3).join(", ") || "Not detected")}</td>
                            <td>${p.year || '<span class="missing-badge">Missing</span>'}</td>
                            <td class="small">${p.page_count} pg / ${p.stats?.word_count || 0} w</td>
                            <td>
                                ${p.missing_metadata?.length
                                    ? `<span class="missing-badge">${p.missing_metadata.length} field(s) missing</span>`
                                    : `<span class="badge bg-success-subtle text-success">Complete</span>`}
                            </td>
                            <td class="text-end">
                                <button class="btn btn-sm btn-outline-danger" onclick="deletePaper('${escapeHtml(p.paper_id)}')">
                                    <i class="bi bi-trash"></i>
                                </button>
                            </td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>
        </div>
    `;
}

// -------------------- Page 3: Paper Analysis --------------------

function renderPaperAnalysis(data) {
    const container = document.getElementById("paperAnalysisContainer");
    const papers = data.papers || [];
    if (!papers.length) {
        container.innerHTML = emptyStateHtml("No Papers Available for Inspection", "Upload research PDFs first to inspect individual summaries, extracted metadata, keywords, and semantic similarity.");
        return;
    }

    const sim = data.similarity_data || { labels: [], matrix: [], pairs: [] };
    let simHtml = "";
    if (sim.matrix && sim.matrix.length > 1) {
        simHtml = `
            <div class="saas-card p-4 mt-4">
                <h5 class="fw-bold text-dark mb-1"><i class="bi bi-grid-3x3-gap me-2 text-primary"></i>Semantic Similarity Matrix (TF-IDF + LSA Cosine)</h5>
                <p class="small text-muted mb-3">Measures conceptual overlap across uploaded papers (0.00 = distinct, 1.00 = identical).</p>
                <div class="table-responsive">
                    <table class="table table-bordered align-middle mb-0">
                        <thead class="table-light">
                            <tr>
                                <th>Paper</th>
                                ${sim.labels.map(l => `<th class="small text-center">${escapeHtml(l.slice(0, 22))}</th>`).join("")}
                            </tr>
                        </thead>
                        <tbody>
                            ${sim.matrix.map((row, rIdx) => `
                                <tr>
                                    <td class="small fw-semibold">${escapeHtml(sim.labels[rIdx].slice(0, 32))}</td>
                                    ${row.map(val => {
                                        const alpha = Math.max(0.08, val * 0.75);
                                        const textCol = val > 0.55 ? "#fff" : "#0f172a";
                                        return `<td class="sim-cell" style="background: rgba(29, 78, 216, ${alpha}); color: ${textCol};">${val.toFixed(2)}</td>`;
                                    }).join("")}
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>
            </div>
        `;
    }

    container.innerHTML = papers.map((p, idx) => `
        <div class="saas-card p-4 mb-3">
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
                <div>
                    <span class="badge bg-primary-subtle text-primary mb-1">Paper ${idx + 1} • ${escapeHtml(p.summary_method || "Local NLP")}</span>
                    <h5 class="fw-bold text-dark mb-1">${escapeHtml(p.title)}</h5>
                    <div class="small text-muted">
                        <strong>Authors:</strong> ${escapeHtml((p.authors || []).join(", ") || "Not detected in PDF")} |
                        <strong>Year:</strong> ${p.year || "Not detected"} |
                        <strong>Venue:</strong> ${escapeHtml(p.journal || "Not detected")}
                        ${p.doi ? ` | <strong>DOI:</strong> ${escapeHtml(p.doi)}` : ""}
                    </div>
                </div>
                <button class="btn btn-sm btn-outline-danger" onclick="deletePaper('${escapeHtml(p.paper_id)}')">
                    <i class="bi bi-trash me-1"></i>Remove
                </button>
            </div>
            ${p.missing_metadata?.length ? `
                <div class="mb-2">
                    <span class="missing-badge"><i class="bi bi-exclamation-triangle me-1"></i>Missing in PDF: ${escapeHtml(p.missing_metadata.join(", "))}</span>
                </div>
            ` : ""}
            <div class="row g-3 mt-1">
                <div class="col-lg-8">
                    <div class="evidence-box mb-3">
                        <div class="fw-bold text-primary small text-uppercase mb-1">Generated Paper Summary</div>
                        <div>${escapeHtml(p.summary)}</div>
                    </div>
                    ${p.key_findings?.length ? `
                        <div class="mb-2">
                            <div class="fw-semibold small text-dark mb-1">Key Empirical Findings (Verbatim Cues):</div>
                            <ul class="small mb-0">
                                ${p.key_findings.map(kf => `<li>${escapeHtml(kf)}</li>`).join("")}
                            </ul>
                        </div>
                    ` : ""}
                    ${p.methodology_highlights?.length ? `
                        <div>
                            <div class="fw-semibold small text-dark mb-1">Methodology Highlights:</div>
                            <ul class="small text-muted mb-0">
                                ${p.methodology_highlights.map(mh => `<li>${escapeHtml(mh)}</li>`).join("")}
                            </ul>
                        </div>
                    ` : ""}
                </div>
                <div class="col-lg-4">
                    <div class="p-3 bg-light rounded-3 h-100">
                        <div class="fw-semibold small text-dark mb-2">Extracted Keywords (TF-IDF)</div>
                        <div>
                            ${(p.keywords || []).map(k => `<span class="kw-pill">${escapeHtml(k.keyword)}</span>`).join("") || '<span class="text-muted small">None extracted</span>'}
                        </div>
                        <hr class="my-2">
                        <div class="small text-muted">
                            Words: <strong>${p.stats?.word_count || 0}</strong> |
                            Sentences: <strong>${p.stats?.sentence_count || 0}</strong> |
                            Lexical Diversity: <strong>${p.stats?.lexical_diversity || 0}</strong>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    `).join("") + simHtml;
}

// -------------------- Page 4: Theme Extraction --------------------

function renderThemesPage(data) {
    const container = document.getElementById("themesContainer");
    const themes = data.themes_data?.themes || [];
    const globalKw = data.global_keywords || [];

    if (!data.papers?.length) {
        container.innerHTML = emptyStateHtml("No Themes Extracted Yet", "Upload research papers to automatically uncover common research themes using TF-IDF & NMF topic modeling.");
        return;
    }

    container.innerHTML = `
        <div class="row g-4 mb-4">
            <div class="col-lg-6">
                <div class="saas-card p-4 h-100">
                    <h6 class="fw-bold text-dark mb-3">Theme Prevalence Distribution (%)</h6>
                    <div class="chart-wrapper"><canvas id="themesPrevalenceChart"></canvas></div>
                </div>
            </div>
            <div class="col-lg-6">
                <div class="saas-card p-4 h-100">
                    <h6 class="fw-bold text-dark mb-3">Top Corpus Keywords (TF-IDF Weight)</h6>
                    <div class="chart-wrapper"><canvas id="globalKeywordsChart"></canvas></div>
                </div>
            </div>
        </div>
        <div class="row g-3">
            ${themes.map(t => `
                <div class="col-lg-6">
                    <div class="saas-card p-4 h-100">
                        <div class="d-flex justify-content-between align-items-center mb-2">
                            <span class="badge bg-primary">${escapeHtml(t.theme_id)}</span>
                            <span class="small fw-semibold text-primary">${t.prevalence_pct}% Corpus Weight • ${t.paper_count} Paper(s)</span>
                        </div>
                        <h5 class="fw-bold text-dark mb-2">${escapeHtml(t.label)}</h5>
                        <div class="mb-3">
                            ${(t.top_terms || []).map(term => `<span class="kw-pill">${escapeHtml(term)}</span>`).join("")}
                        </div>
                        <div class="small text-muted mb-2"><strong>Contributing Papers:</strong> ${escapeHtml((t.papers || []).map(p => `${p.title} (${Math.round(p.weight * 100)}%)`).join("; ") || "Corpus-wide")}</div>
                        ${(t.evidence_snippets || []).map(s => `
                            <div class="evidence-box mt-2">
                                <div class="fw-semibold small text-dark">${escapeHtml(s.paper_title)}</div>
                                <div class="small">"${escapeHtml(s.snippet)}"</div>
                            </div>
                        `).join("")}
                    </div>
                </div>
            `).join("")}
        </div>
    `;

    destroyChart("themesPrevalenceChart");
    AppState.charts.themesPrevalenceChart = new Chart(document.getElementById("themesPrevalenceChart"), {
        type: "doughnut",
        data: {
            labels: themes.map(t => t.label),
            datasets: [{
                data: themes.map(t => t.prevalence_pct),
                backgroundColor: ["#0f294a", "#1d4ed8", "#0ea5e9", "#6366f1", "#38bdf8"]
            }]
        },
        options: { responsive: true, maintainAspectRatio: false }
    });

    destroyChart("globalKeywordsChart");
    const top10 = globalKw.slice(0, 10);
    AppState.charts.globalKeywordsChart = new Chart(document.getElementById("globalKeywordsChart"), {
        type: "bar",
        data: {
            labels: top10.map(k => k.keyword),
            datasets: [{
                label: "TF-IDF Score",
                data: top10.map(k => k.score),
                backgroundColor: "#2563eb",
                borderRadius: 5
            }]
        },
        options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } }
        }
    });
}

// -------------------- Page 5: Citation Analytics --------------------

function renderCitationsPage(data) {
    const container = document.getElementById("citationsContainer");
    const cit = data.citations_data || {};
    if (!data.papers?.length) {
        container.innerHTML = emptyStateHtml("No Citation Analytics Available", "Upload research PDFs to inspect publication timelines, author productivity, venues, and reference counts.");
        return;
    }

    const sm = cit.summary_metrics || {};
    const comp = cit.metadata_completeness || {};

    container.innerHTML = `
        <div class="row g-3 mb-4">
            <div class="col-md-3"><div class="saas-card kpi-card"><div class="kpi-label">Total References</div><div class="kpi-value">${sm.total_references_extracted || 0}</div></div></div>
            <div class="col-md-3"><div class="saas-card kpi-card"><div class="kpi-label">Avg Refs / Paper</div><div class="kpi-value">${sm.avg_references_per_paper || 0}</div></div></div>
            <div class="col-md-3"><div class="saas-card kpi-card"><div class="kpi-label">Unique Authors</div><div class="kpi-value">${sm.unique_authors || 0}</div></div></div>
            <div class="col-md-3"><div class="saas-card kpi-card"><div class="kpi-label">Median Cited Year</div><div class="kpi-value">${sm.median_reference_year || "N/A"}</div></div></div>
        </div>
        <div class="row g-4 mb-4">
            <div class="col-lg-6">
                <div class="saas-card p-4 h-100">
                    <h6 class="fw-bold mb-3">Publication Years Distribution</h6>
                    <div class="chart-wrapper"><canvas id="citYearChart"></canvas></div>
                </div>
            </div>
            <div class="col-lg-6">
                <div class="saas-card p-4 h-100">
                    <h6 class="fw-bold mb-3">Extracted Authors Frequency</h6>
                    <div class="chart-wrapper"><canvas id="citAuthorChart"></canvas></div>
                </div>
            </div>
        </div>
        <div class="saas-card p-4 mb-4">
            <h6 class="fw-bold mb-3">Per-Paper Citation & Bibliographic Audit</h6>
            <div class="table-responsive">
                <table class="table table-hover align-middle mb-0">
                    <thead class="table-light">
                        <tr>
                            <th>Paper Title</th>
                            <th>Year</th>
                            <th>Journal / Venue</th>
                            <th>Parsed Refs</th>
                            <th>In-Text Markers</th>
                            <th>Avg Ref Year</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${(cit.per_paper_citations || []).map(r => `
                            <tr>
                                <td class="fw-medium">${escapeHtml(r.title)}</td>
                                <td>${r.year || '<span class="missing-badge">Missing</span>'}</td>
                                <td class="small">${escapeHtml(r.journal)}</td>
                                <td><span class="badge bg-primary-subtle text-primary">${r.reference_count}</span></td>
                                <td>${r.intext_citation_markers}</td>
                                <td>${r.avg_reference_year || "—"}</td>
                            </tr>
                        `).join("")}
                    </tbody>
                </table>
            </div>
        </div>
        <div class="saas-card p-4">
            <h6 class="fw-bold mb-2">Metadata Completeness Audit (Transparency Check)</h6>
            <div class="row g-3 mt-1">
                ${Object.entries(comp).map(([k, v]) => `
                    <div class="col-md-4 col-lg-2">
                        <div class="p-3 bg-light rounded-3 text-center">
                            <div class="small text-muted text-capitalize">${escapeHtml(k.replace("has_", "").replace("_", " "))}</div>
                            <div class="fw-bold fs-5 text-dark">${v.pct}%</div>
                        </div>
                    </div>
                `).join("")}
            </div>
        </div>
    `;

    destroyChart("citYearChart");
    const yd = cit.year_distribution || [];
    AppState.charts.citYearChart = new Chart(document.getElementById("citYearChart"), {
        type: "bar",
        data: {
            labels: yd.map(x => x.year),
            datasets: [{ label: "Papers", data: yd.map(x => x.count), backgroundColor: "#0f294a", borderRadius: 6 }]
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } } }
    });

    destroyChart("citAuthorChart");
    const ta = (cit.top_authors || []).slice(0, 8);
    AppState.charts.citAuthorChart = new Chart(document.getElementById("citAuthorChart"), {
        type: "bar",
        data: {
            labels: ta.length ? ta.map(a => a.author) : ["No Authors Extracted"],
            datasets: [{ label: "Papers", data: ta.length ? ta.map(a => a.papers) : [0], backgroundColor: "#0ea5e9", borderRadius: 6 }]
        },
        options: { indexAxis: "y", responsive: true, maintainAspectRatio: false, scales: { x: { beginAtZero: true, ticks: { stepSize: 1 } } } }
    });
}

// -------------------- Page 6: Research Gap Analysis --------------------

function renderGapsPage(data) {
    const container = document.getElementById("gapsContainer");
    const gaps = data.gaps_data?.gaps || [];
    const summary = data.gaps_data?.summary || {};
    if (!data.papers?.length) {
        container.innerHTML = emptyStateHtml("No Research Gaps Analyzed Yet", "Upload research PDFs to extract author-stated limitations, future work cues, and cross-corpus methodological gaps.");
        return;
    }

    const sevCounts = {
        High: gaps.filter(g => g.severity === "High").length,
        Medium: gaps.filter(g => g.severity === "Medium").length,
        Low: gaps.filter(g => g.severity === "Low").length,
    };

    container.innerHTML = `
        <div class="row g-3 mb-4">
            <div class="col-md-4"><div class="saas-card kpi-card"><div class="kpi-label">Total Identified Gaps</div><div class="kpi-value">${summary.total_gaps || 0}</div></div></div>
            <div class="col-md-4"><div class="saas-card kpi-card"><div class="kpi-label">High Severity Gaps</div><div class="kpi-value text-danger">${summary.high_severity || 0}</div></div></div>
            <div class="col-md-4"><div class="saas-card kpi-card"><div class="kpi-label">Directly Quote-Backed</div><div class="kpi-value text-primary">${summary.evidence_backed || 0}</div></div></div>
        </div>
        <div class="saas-card p-4 mb-4">
            <h6 class="fw-bold mb-3">Research Gap Severity Breakdown</h6>
            <div style="height:220px;"><canvas id="gapSeverityChart"></canvas></div>
        </div>
        <div class="row g-3">
            ${gaps.map(g => {
                const badgeCol = g.severity === "High" ? "danger" : g.severity === "Medium" ? "warning" : "secondary";
                return `
                    <div class="col-12">
                        <div class="saas-card p-4">
                            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
                                <div>
                                    <span class="badge bg-${badgeCol} me-2">${escapeHtml(g.severity)} Severity</span>
                                    <span class="badge bg-primary-subtle text-primary">${escapeHtml(g.category)}</span>
                                </div>
                                <span class="small fw-semibold text-muted">Confidence: ${g.confidence}%</span>
                            </div>
                            <h5 class="fw-bold text-dark">${escapeHtml(g.title)}</h5>
                            <p class="mb-2">${escapeHtml(g.description)}</p>
                            <div class="small text-primary mb-2"><i class="bi bi-shield-check me-1"></i>${escapeHtml(g.interpretation_note)}</div>
                            ${(g.evidence_quotes || []).map(q => `
                                <div class="evidence-box mt-2">
                                    <div class="fw-semibold small">${escapeHtml(q.paper_title)}</div>
                                    <div class="small fst-italic">"${escapeHtml(q.quote)}"</div>
                                </div>
                            `).join("")}
                        </div>
                    </div>
                `;
            }).join("")}
        </div>
    `;

    destroyChart("gapSeverityChart");
    AppState.charts.gapSeverityChart = new Chart(document.getElementById("gapSeverityChart"), {
        type: "bar",
        data: {
            labels: ["High Severity", "Medium Severity", "Low Severity"],
            datasets: [{
                label: "Gap Count",
                data: [sevCounts.High, sevCounts.Medium, sevCounts.Low],
                backgroundColor: ["#dc2626", "#f59e0b", "#64748b"],
                borderRadius: 6
            }]
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } } }
    });
}

// -------------------- Page 7: Literature Review Generator --------------------

function renderReviewPage(data) {
    const container = document.getElementById("reviewPreviewContainer");
    const review = data.review || {};
    if (!data.papers?.length || review.status !== "success") {
        container.innerHTML = emptyStateHtml("No Literature Review Generated Yet", "Upload research PDFs first, then customize and export your structured 12-section review.");
        return;
    }

    const s = review.sections || {};
    const q = review.quality_score || {};

    container.innerHTML = `
        <div class="saas-card p-4 mb-4">
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
                <div>
                    <div class="small text-uppercase fw-bold text-primary">Review Quality Assessment</div>
                    <div class="fs-2 fw-bold text-dark">${q.overall_score || 0} / 100 <span class="badge bg-success ms-2">${escapeHtml(q.grade || "")}</span></div>
                    <div class="small text-muted">Engine: ${escapeHtml(review.synthesis_engine || "")}</div>
                </div>
                <div class="d-flex gap-2">
                    <button id="reviewExportBtn" class="btn btn-primary" onclick="handleReviewExport(this)">
                        <i class="bi bi-file-earmark-arrow-down me-2"></i>Generate & Save Export Bundle
                    </button>
                </div>
            </div>
            <div class="row g-2 mt-3">
                ${(q.breakdown || []).map(b => `
                    <div class="col-md-4">
                        <div class="p-2 bg-light rounded-3">
                            <div class="d-flex justify-content-between small fw-semibold">
                                <span>${escapeHtml(b.criterion)}</span>
                                <span>${b.score}/${b.max}</span>
                            </div>
                            <div class="progress mt-1" style="height:6px;">
                                <div class="progress-bar bg-primary" style="width:${Math.round((b.score / b.max) * 100)}%"></div>
                            </div>
                        </div>
                    </div>
                `).join("")}
            </div>
            <div id="latestDownloadLinks" class="mt-3"></div>
        </div>

        <div class="review-document">
            <h2 class="fw-bold text-dark mb-1">${escapeHtml(s.title)}</h2>
            <div class="small text-muted mb-4">Generated ${escapeHtml((review.generated_at || "").slice(0, 19).replace("T", " "))} UTC • Citation Style: ${escapeHtml(review.citation_style || "APA")}</div>

            <div class="review-section-title">1. Abstract</div>
            <p>${escapeHtml(s.abstract)}</p>

            <div class="review-section-title">2. Introduction</div>
            <p style="white-space: pre-line;">${escapeHtml(s.introduction)}</p>

            <div class="review-section-title">3. Research Background</div>
            <p style="white-space: pre-line;">${escapeHtml(s.research_background)}</p>

            <div class="review-section-title">4. Summary of Reviewed Papers</div>
            <p style="white-space: pre-line;">${escapeHtml(s.summary_of_reviewed_papers)}</p>

            <div class="review-section-title">5. Comparative Analysis</div>
            <p>${escapeHtml(s.comparative_analysis)}</p>
            <div class="table-responsive my-3">
                <table class="table table-bordered table-sm align-middle">
                    <thead class="table-light">
                        <tr><th>Title</th><th>Authors & Year</th><th>Top Keywords</th><th>Methodology Cue</th><th>Primary Finding</th></tr>
                    </thead>
                    <tbody>
                        ${(s.comparative_table || []).map(row => `
                            <tr>
                                <td class="fw-semibold small">${escapeHtml(row.title)}</td>
                                <td class="small">${escapeHtml(row.authors)} (${escapeHtml(String(row.year))})</td>
                                <td class="small">${escapeHtml(row.top_keywords)}</td>
                                <td class="small">${escapeHtml(row.methodology_cue)}</td>
                                <td class="small">${escapeHtml(row.primary_finding)}</td>
                            </tr>
                        `).join("")}
                    </tbody>
                </table>
            </div>

            <div class="review-section-title">6. Key Research Themes</div>
            <p style="white-space: pre-line;">${escapeHtml(s.key_research_themes)}</p>

            <div class="review-section-title">7. Citation Analysis</div>
            <p style="white-space: pre-line;">${escapeHtml(s.citation_analysis)}</p>

            <div class="review-section-title">8. Research Gaps</div>
            <p style="white-space: pre-line;">${escapeHtml(s.research_gaps)}</p>

            <div class="review-section-title">9. Future Research Directions</div>
            <p style="white-space: pre-line;">${escapeHtml(s.future_research_directions)}</p>

            <div class="review-section-title">10. Conclusion</div>
            <p style="white-space: pre-line;">${escapeHtml(s.conclusion)}</p>

            <div class="review-section-title">11. References</div>
            <ol class="small">
                ${(s.references || []).map(r => `<li class="mb-1">${escapeHtml(r)}</li>`).join("")}
            </ol>
        </div>
    `;
}

async function handleReviewRegenerate(e) {
    e.preventDefault();
    const res = await fetch("/api/review/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            custom_title: document.getElementById("revCustomTitle").value || "",
            research_focus: document.getElementById("revFocus").value || "",
            citation_style: document.getElementById("revCitationStyle").value || "APA",
            use_external_llm: document.getElementById("revUseLlm").checked,
        })
    });
    const payload = await res.json();
    if (!res.ok) {
        showToast(payload.message || "Could not regenerate review.", "danger");
        return;
    }
    showToast("Literature review regenerated!", "success");
    const fresh = await fetchWorkspaceState();
    renderReviewPage(fresh);
}

async function handleReviewExport(btn) {
    const bundle = await triggerExportBundle(btn);
    if (!bundle) return;
    const linksBox = document.getElementById("latestDownloadLinks");
    if (linksBox) {
        linksBox.innerHTML = `
            <div class="alert alert-success d-flex flex-wrap align-items-center justify-content-between gap-2 mb-0">
                <span><i class="bi bi-check-circle-fill me-2"></i>Export bundle ready!</span>
                <div class="d-flex gap-2">
                    <a class="btn btn-sm btn-danger" href="/api/download/${encodeURIComponent(bundle.files.pdf.filename)}"><i class="bi bi-file-earmark-pdf me-1"></i>Download PDF</a>
                    <a class="btn btn-sm btn-primary" href="/api/download/${encodeURIComponent(bundle.files.docx.filename)}"><i class="bi bi-file-earmark-word me-1"></i>Download Word (.docx)</a>
                    <a class="btn btn-sm btn-outline-dark" href="/api/download/${encodeURIComponent(bundle.files.markdown.filename)}">Markdown</a>
                </div>
            </div>
        `;
    }
}

// -------------------- Page 8: Reports and Downloads --------------------

function renderReportsPage(data) {
    const container = document.getElementById("reportsContainer");
    const exportsList = data.exports || [];
    const hasReview = data.review?.status === "success";

    const headerAction = hasReview
        ? `<button class="btn btn-primary mb-3" onclick="handleReportsPageExport(this)"><i class="bi bi-plus-circle me-2"></i>Create New PDF & DOCX Export Now</button>`
        : `<div class="alert alert-info mb-3">Upload and analyze papers first to enable PDF and Word document exports.</div>`;

    if (!exportsList.length) {
        container.innerHTML = headerAction + `
            <div class="saas-card p-5 text-center text-muted">
                <i class="bi bi-folder2-open fs-1 d-block mb-2"></i>
                No exported reports saved yet. Click "Create New PDF & DOCX Export Now" once a review is generated.
            </div>
        `;
        return;
    }

    container.innerHTML = headerAction + `
        <div class="saas-card p-4">
            <div class="table-responsive">
                <table class="table table-hover align-middle mb-0">
                    <thead class="table-light">
                        <tr>
                            <th>Report Title</th>
                            <th>Created</th>
                            <th>Quality</th>
                            <th class="text-end">Downloads</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${exportsList.map(ex => `
                            <tr>
                                <td class="fw-semibold">${escapeHtml(ex.title)}</td>
                                <td class="small text-muted">${escapeHtml(ex.created_at)}</td>
                                <td><span class="badge bg-primary-subtle text-primary">${ex.quality_score}/100</span></td>
                                <td class="text-end">
                                    <a class="btn btn-sm btn-danger me-1" href="/api/download/${encodeURIComponent(ex.files.pdf.filename)}">
                                        <i class="bi bi-file-earmark-pdf me-1"></i>PDF (${ex.files.pdf.size_kb} KB)
                                    </a>
                                    <a class="btn btn-sm btn-primary me-1" href="/api/download/${encodeURIComponent(ex.files.docx.filename)}">
                                        <i class="bi bi-file-earmark-word me-1"></i>DOCX (${ex.files.docx.size_kb} KB)
                                    </a>
                                    <a class="btn btn-sm btn-outline-secondary me-1" href="/api/download/${encodeURIComponent(ex.files.markdown.filename)}">MD</a>
                                    <a class="btn btn-sm btn-outline-dark" href="/api/download/${encodeURIComponent(ex.files.json.filename)}">JSON</a>
                                </td>
                            </tr>
                        `).join("")}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

async function handleReportsPageExport(btn) {
    await triggerExportBundle(btn);
    const fresh = await fetchWorkspaceState();
    renderReportsPage(fresh);
}

// -------------------- Bootstrap Current Page --------------------

async function initCurrentPage() {
    const page = document.body.dataset.page;
    try {
        const data = await fetchWorkspaceState();
        if (page === "dashboard") renderDashboard(data);
        else if (page === "upload") initUploadPage(data);
        else if (page === "papers") renderPaperAnalysis(data);
        else if (page === "themes") renderThemesPage(data);
        else if (page === "citations") renderCitationsPage(data);
        else if (page === "gaps") renderGapsPage(data);
        else if (page === "review") renderReviewPage(data);
        else if (page === "reports") renderReportsPage(data);
    } catch (err) {
        console.error(err);
        showToast("Error loading workspace data.", "danger");
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const toggleBtn = document.getElementById("sidebarToggleBtn");
    const sidebar = document.getElementById("appSidebar");
    if (toggleBtn && sidebar) {
        toggleBtn.addEventListener("click", () => sidebar.classList.toggle("open"));
    }
    initCurrentPage();
});
