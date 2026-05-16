/* main.js – TrustScan frontend logic */

// Sauvegarder le template original de #results au chargement
// → permet de restaurer les éléments DOM après un showNotFound()
const RESULTS_TEMPLATE = document.getElementById("results").innerHTML;

function quickTest(url) {
  document.getElementById("urlInput").value = url;
  analyze();
}

async function analyze() {
  const input = document.getElementById("urlInput");
  const url   = input.value.trim();
  if (!url) { input.focus(); return; }

  // UI: loading state
  setLoading(true);
  hideError();
  document.getElementById("results").classList.add("hidden");

  try {
    const res  = await fetch("/analyze", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ url }),
    });
    const data = await res.json();

    if (data.error)          { showError("⚠️  " + data.error); return; }
    if (data.site_not_found) { showNotFound(data.url, data.reason); return; }
    renderResults(data);
  } catch (e) {
    showError("Network error – is the server running? " + e.message);
  } finally {
    setLoading(false);
  }
}

// ─── Allow Enter key ────────────────────────
document.getElementById("urlInput").addEventListener("keydown", e => {
  if (e.key === "Enter") analyze();
});

// ─── Render ──────────────────────────────────
function renderResults(d) {
  const section = document.getElementById("results");

  // Restaurer le template si showNotFound() a remplacé le DOM
  if (!document.getElementById("scoreNum")) {
    section.innerHTML = RESULTS_TEMPLATE;
  }

  section.classList.remove("hidden");
  section.classList.add("fade-in");

  // Score circle
  const prob  = d.probability;
  const offset = 314 - (314 * prob / 100);
  const ring   = document.getElementById("ringFill");
  const color  = prob >= 80 ? "#2ed573" : prob >= 60 ? "#ffa502" : prob >= 40 ? "#ffb84d" : "#ff4757";
  ring.style.stroke           = color;
  ring.style.strokeDashoffset = offset;
  animateCount("scoreNum", prob);

  // URL + badge
  document.getElementById("urlAnalysed").textContent = "🔗 " + d.url;
  const badge = document.getElementById("riskBadge");
  badge.textContent = d.risk_level;
  badge.className   = "risk-badge badge-" + d.level_key;

  document.getElementById("conclusionText").textContent = d.conclusion;
  document.getElementById("confidenceText").textContent =
    `Confiance : ${d.confidence}  |  IC 95% : [${d.ci_low}% ; ${d.ci_high}%]  |  Log-odds : ${d.log_odds_prior} → ${d.log_odds_posterior}`;

  // Top concerns
  const cGrid = document.getElementById("concernsGrid");
  cGrid.innerHTML = "";
  d.top_concerns.forEach((c, i) => {
    const col = document.createElement("div");
    col.className = "concern-card fade-in";
    col.style.animationDelay = (i * 0.1) + "s";
    col.innerHTML = `
      <div class="cn-label">⚠ Préoccupation #${i + 1}</div>
      <div class="score-pill">log(LR) = ${c.log_lr}</div>
      <div class="cn-name">${esc(c.name)}</div>
      <div class="cn-note">${esc(c.note)}</div>
    `;
    cGrid.appendChild(col);
  });

  renderStatisticalSummary(d.statistical_summary);

  // Signal table — Naive Bayes columns
  const tbody = document.getElementById("signalBody");
  tbody.innerHTML = "";
  d.signals.forEach((s, i) => {
    const pos  = s.log_lr >= 0;
    const cls  = s.log_lr >= 0.3 ? "hi" : s.log_lr >= -0.3 ? "mid" : "low";
    const icon = s.observed ? "✔" : "✘";
    const iconColor = s.observed ? "var(--ok)" : "var(--danger)";
    // bar width: map log_lr ∈ [-3,3] → [0,100]
    const barW = Math.round(((s.log_lr + 3) / 6) * 100);
    const tr   = document.createElement("tr");
    tr.innerHTML = `
      <td class="signal-name">${esc(s.name)}</td>
      <td style="color:${iconColor};font-weight:700">${icon}</td>
      <td class="signal-score score-${cls}">${s.log_lr > 0 ? "+" : ""}${s.log_lr}</td>
      <td style="color:var(--muted)">${s.lr}</td>
      <td>
        <div class="sig-bar-wrap">
          <div class="sig-bar bar-${cls}" style="width:${barW}%"></div>
        </div>
      </td>
      <td class="sig-note">${esc(s.note)}</td>
    `;
    tbody.appendChild(tr);
  });

  section.scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderStatisticalSummary(summary) {
  if (!summary) return;

  // Les valeurs ci-dessous relient directement l'analyse du site aux notions
  // du cours : variable aleatoire discrete X, loi binomiale, esperance,
  // variance, ecart-type et probabilites de Bayes.
  document.getElementById("statTotal").textContent = summary.total_signals;
  document.getElementById("statPositive").textContent = summary.positive_signals;
  document.getElementById("statPHat").textContent = pct(summary.p_hat);
  document.getElementById("statEsperance").textContent = fmt(summary.esperance);
  document.getElementById("statVariance").textContent = fmt(summary.variance);
  document.getElementById("statEcartType").textContent = fmt(summary.ecart_type);
  document.getElementById("statPrior").textContent = pct(summary.bayes_prior);
  document.getElementById("statPosterior").textContent = pct(summary.bayes_posterior);
  document.getElementById("statConfidence").textContent =
    `[${pct(summary.confidence_interval.low)} ; ${pct(summary.confidence_interval.high)}]`;
  document.getElementById("statsInterpretation").textContent = summary.interpretation;

  const tbody = document.getElementById("contingencyBody");
  tbody.innerHTML = "";
  summary.contingency_table.forEach(item => {
    Object.entries(item.rows).forEach(([rowName, columns], index) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td class="signal-name">${index === 0 ? esc(item.signal) : ""}</td>
        <td>${esc(rowName)}</td>
        <td>${pct(columns["Site fiable"])}</td>
        <td>${pct(columns["Site non fiable"])}</td>
      `;
      tbody.appendChild(tr);
    });
  });
}

// ─── Helpers ─────────────────────────────────
function animateCount(id, target) {
  const el  = document.getElementById(id);
  const dur = 1200;
  const start = performance.now();
  function step(now) {
    const t = Math.min((now - start) / dur, 1);
    const ease = 1 - Math.pow(1 - t, 3);
    el.textContent = Math.round(ease * target);
    if (t < 1) requestAnimationFrame(step);
  }
  requestAnimationFrame(step);
}

function esc(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function pct(value) {
  return `${(Number(value) * 100).toFixed(1)}%`;
}

function fmt(value) {
  return Number(value).toFixed(3).replace(/\.?0+$/, "");
}

function setLoading(on) {
  document.getElementById("btnText").classList.toggle("hidden", on);
  document.getElementById("btnSpinner").classList.toggle("hidden", !on);
  document.getElementById("analyzeBtn").disabled = on;
}

function showNotFound(url, reason) {
  const section = document.getElementById("results");
  // Restaurer d'abord le template au cas où il aurait déjà été remplacé
  section.innerHTML = RESULTS_TEMPLATE;
  // Puis remplacer par la carte d'erreur
  section.innerHTML = `
    <div class="not-found-card glass fade-in">
      <div class="nf-icon">🚫</div>
      <h2>Site introuvable</h2>
      <p class="nf-url">${esc(url)}</p>
      <p class="nf-reason">${esc(reason)}</p>
      <ul class="nf-tips">
        <li>Vérifiez l'orthographe du nom de domaine</li>
        <li>Le site n'est peut-être pas encore enregistré</li>
        <li>Il peut s'agir d'une URL de phishing mal construite</li>
      </ul>
      <div class="nf-verdict">⚠️ Ce site n'existe pas — ne partagez pas d'informations personnelles.</div>
    </div>
  `;
  section.classList.remove("hidden");
  section.scrollIntoView({ behavior: "smooth" });
}

function showError(msg) {
  const b = document.getElementById("errorBanner");
  b.textContent = msg;
  b.classList.remove("hidden");
}

function hideError() {
  document.getElementById("errorBanner").classList.add("hidden");
}
