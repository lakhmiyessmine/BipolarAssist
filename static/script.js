// =========================================================================
// BipolarAssist — Frontend Logic
// =========================================================================

// MDQ Questions (Hirschfeld et al., 2000)
const MDQ_QUESTIONS = [
  "…you felt so good or so hyper that other people thought you were not your normal self, or you were so hyper that you got into trouble?",
  "…you were so irritable that you shouted at people or started fights or arguments?",
  "…you felt much more self-confident than usual?",
  "…you got much less sleep than usual and found you didn't really miss it?",
  "…you were much more talkative or spoke much faster than usual?",
  "…thoughts raced through your head or you couldn't slow your mind down?",
  "…you were so easily distracted by things around you that you had trouble concentrating or staying on track?",
  "…you had much more energy than usual?",
  "…you were much more active or did many more things than usual?",
  "…you were much more social or outgoing than usual; for example, you telephoned friends in the middle of the night?",
  "…you were much more interested in sex than usual?",
  "…you did things that were unusual for you or that other people might have thought were excessive, foolish, or risky?",
  "…spending money got you or your family into trouble?"
];

let currentStep = 1;

// ---- Initialisation -------------------------------------------------------
document.addEventListener("DOMContentLoaded", () => {
  buildMDQList();
  document.getElementById("assessmentDate").valueAsDate = new Date();
  document.getElementById("socialImpact").addEventListener("input", (e) => {
    document.getElementById("socialImpactValue").textContent = e.target.value;
  });
});

function buildMDQList() {
  const list = document.getElementById("mdqList");
  MDQ_QUESTIONS.forEach((q, i) => {
    const li = document.createElement("li");
    li.className = "mdq-item";
    li.innerHTML = `
      <span class="q-num">${i + 1}.</span>
      <span class="q-text">Has there ever been a period of time when ${q}</span>
      <div class="mdq-radio">
        <label class="radio-option"><input type="radio" name="mdq${i}" value="1" onchange="updateMDQScore()"><span class="radio-label">Yes</span></label>
        <label class="radio-option"><input type="radio" name="mdq${i}" value="0" onchange="updateMDQScore()"><span class="radio-label">No</span></label>
      </div>`;
    list.appendChild(li);
  });
}

function updateMDQScore() {
  let score = 0;
  for (let i = 0; i < 13; i++) {
    const checked = document.querySelector(`input[name="mdq${i}"]:checked`);
    if (checked && checked.value === "1") score++;
  }
  document.getElementById("mdqScoreDisplay").textContent = score;
}

// ---- Navigation -----------------------------------------------------------
function goToStep(step) {
  if (step > currentStep && !validateStep(currentStep)) return;
  document.getElementById(`step${currentStep}`).classList.remove("active");
  currentStep = step;
  document.getElementById(`step${currentStep}`).classList.add("active");
  updateProgress();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function updateProgress() {
  const indicators = document.querySelectorAll(".step-indicator");
  indicators.forEach((el) => {
    const s = parseInt(el.dataset.step);
    el.classList.remove("active", "completed");
    if (s === currentStep) el.classList.add("active");
    else if (s < currentStep) el.classList.add("completed");
  });
  const pct = ((currentStep - 1) / 4) * 100;
  document.getElementById("progressFill").style.width = `calc(${pct}% - ${pct === 100 ? 0 : 0}px)`;
}

// ---- Validation -----------------------------------------------------------
function validateStep(step) {
  if (step === 1) {
    if (!val("patientAge") || !val("gender") || !val("familyHistory")) {
      alert("Please complete all required fields."); return false;
    }
  }
  if (step === 2) {
    for (let i = 0; i < 13; i++) {
      if (!document.querySelector(`input[name="mdq${i}"]:checked`)) {
        alert("Please answer all 13 MDQ questions."); return false;
      }
    }
    if (!radio("mdqSamePeriod")) { alert("Please indicate if symptoms occurred in the same period."); return false; }
    if (!radio("mdqProblem")) { alert("Please rate the problem level."); return false; }
  }
  if (step === 3) {
    if (!radio("moodSwing") || !radio("sadness") || !radio("suicidal") || !radio("concentration")) {
      alert("Please complete all fields in this step."); return false;
    }
  }
  if (step === 4) {
    if (!radio("fatigue") || !radio("euphoria") || !radio("racingThoughts") ||
        !radio("impulsive") || !radio("aggressive") || !radio("overthinking")) {
      alert("Please complete all fields in this step."); return false;
    }
  }
  return true;
}

function val(id) { return document.getElementById(id).value; }
function radio(name) { const c = document.querySelector(`input[name="${name}"]:checked`); return c ? c.value : null; }

// ---- Submission -----------------------------------------------------------
async function submitAssessment() {
  if (!validateStep(4)) return;

  let mdqScore = 0;
  for (let i = 0; i < 13; i++) {
    if (document.querySelector(`input[name="mdq${i}"]:checked`).value === "1") mdqScore++;
  }

  const payload = {
    mdq_score: mdqScore,
    mdq_same_period: radio("mdqSamePeriod") === "true",
    mdq_problem_level: parseInt(radio("mdqProblem")),
    mood_swing: radio("moodSwing"),
    sadness: radio("sadness"),
    social_impact: parseInt(val("socialImpact")),
    suicidal: radio("suicidal"),
    concentration: radio("concentration"),
    fatigue: radio("fatigue"),
    euphoria: radio("euphoria"),
    racing_thoughts: radio("racingThoughts"),
    impulsive: parseInt(radio("impulsive")),
    aggressive: radio("aggressive"),
    overthinking: radio("overthinking"),
    family_history: val("familyHistory"),
    age: val("patientAge"),
    gender: val("gender")
  };

  showLoading(true);
  try {
    const res = await fetch("/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.error) throw new Error(data.error);
    goToStep(5);
    renderResults(data, payload);
  } catch (err) {
    alert("Prediction error: " + err.message);
  } finally {
    showLoading(false);
  }
}

function showLoading(on) {
  document.getElementById("loadingOverlay").classList.toggle("show", on);
}

// ---- Results Rendering ----------------------------------------------------
function renderResults(data, payload) {
  // Risk badge
  const badge = document.getElementById("riskBadge");
  badge.textContent = data.risk_level.toUpperCase();
  badge.className = "risk-badge " + data.risk_level;

  // Gauge
  animateGauge(data.probability);

  // Feature chart
  renderFeatureChart(payload);

  // Recommendations
  renderRecommendations(data.risk_level);

  // Suicide alert
  const alertEl = document.getElementById("suicideAlert");
  if (payload.suicidal !== "no") alertEl.classList.add("show");
  else alertEl.classList.remove("show");
}

function animateGauge(probability) {
  const pct = Math.round(probability * 100);
  const fill = document.getElementById("gaugeFill");
  const label = document.getElementById("gaugePercent");
  // Arc length: semicircle with r=90 from (20,120) to (200,120) ≈ π * 90
  const totalLen = Math.PI * 90;
  fill.style.strokeDasharray = totalLen;
  fill.style.strokeDashoffset = totalLen;
  // colour
  let color = "#27AE60";
  if (probability >= 0.7) color = "#C0392B";
  else if (probability >= 0.4) color = "#E67E22";
  fill.style.stroke = color;

  requestAnimationFrame(() => {
    fill.style.strokeDashoffset = totalLen * (1 - probability);
  });

  // Animate number
  let cur = 0;
  const step = Math.max(1, Math.floor(pct / 40));
  const iv = setInterval(() => {
    cur += step;
    if (cur >= pct) { cur = pct; clearInterval(iv); }
    label.textContent = cur + "%";
  }, 30);
}

function renderFeatureChart(payload) {
  const features = [
    { label: "MDQ Score", value: payload.mdq_score, max: 13 },
    { label: "Mood Swing", value: { no:0, mild:1, moderate:2, yes:3 }[payload.mood_swing], max: 3 },
    { label: "Social Impact", value: payload.social_impact, max: 10 },
    { label: "Suicidal Risk", value: { no:0, passive:1, yes:2, attempt:3 }[payload.suicidal], max: 3 },
    { label: "Euphoria", value: { no:0, low:1, high:2 }[payload.euphoria], max: 2 },
    { label: "Family History", value: { no:0, unknown:0, yes_second:1, yes_first:2 }[payload.family_history], max: 2 }
  ];

  const container = document.getElementById("featureChart");
  container.innerHTML = "";
  features.forEach((f, i) => {
    const pct = Math.round((f.value / f.max) * 100);
    const row = document.createElement("div");
    row.className = "chart-bar-row";
    row.innerHTML = `
      <div class="chart-bar-label">${f.label}</div>
      <div class="chart-bar-track"><div class="chart-bar-fill" id="bar${i}"></div></div>
      <div class="chart-bar-value">${f.value}/${f.max}</div>`;
    container.appendChild(row);
    setTimeout(() => { document.getElementById(`bar${i}`).style.width = pct + "%"; }, 100 + i * 80);
  });
}

function renderRecommendations(risk) {
  const recs = {
    high: {
      title: "⚠ High Risk — Immediate Clinical Action Recommended",
      items: [
        "Comprehensive psychiatric evaluation with structured clinical interview (SCID/MINI)",
        "Consider mood stabilizer initiation (e.g., lithium, valproate) per clinical guidelines",
        "Safety risk assessment — evaluate for suicidal/homicidal ideation",
        "Refer to specialist if patient is not already under psychiatric care",
        "Schedule follow-up within 1 week; consider inpatient evaluation if clinically indicated",
        "Psychoeducation on bipolar disorder for patient and family"
      ]
    },
    moderate: {
      title: "⚡ Moderate Risk — Further Assessment Needed",
      items: [
        "Extended clinical interview to differentiate bipolar from unipolar depression",
        "Longitudinal mood charting for 2–4 weeks (e.g., daily mood diary)",
        "Consider collateral history from close contacts",
        "Screen for comorbid conditions (anxiety, substance use, ADHD)",
        "Schedule follow-up within 2–3 weeks for reassessment",
        "Monitor for emergence of hypomanic/manic symptoms"
      ]
    },
    low: {
      title: "✓ Low Risk — Routine Monitoring",
      items: [
        "Current screening does not suggest bipolar disorder",
        "Continue standard clinical monitoring at routine intervals",
        "Re-screen if new mood episodes or family history emerges",
        "Address any depressive or anxiety symptoms as appropriate",
        "Document screening results in patient record"
      ]
    }
  };

  const r = recs[risk];
  const section = document.getElementById("recoSection");
  section.innerHTML = `
    <div class="reco-title">${r.title}</div>
    <ul class="reco-list">${r.items.map(i => `<li>${i}</li>`).join("")}</ul>`;
}

// ---- Reset ----------------------------------------------------------------
function resetAssessment() {
  document.querySelectorAll("input[type=radio]").forEach(r => r.checked = false);
  document.querySelectorAll("select").forEach(s => s.selectedIndex = 0);
  document.getElementById("patientId").value = "";
  document.getElementById("assessmentDate").valueAsDate = new Date();
  document.getElementById("socialImpact").value = 5;
  document.getElementById("socialImpactValue").textContent = "5";
  document.getElementById("mdqScoreDisplay").textContent = "0";
  document.getElementById("suicideAlert").classList.remove("show");
  goToStep(1);
}
