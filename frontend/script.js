// ---------------------------------------------------------------------
// Config
// ---------------------------------------------------------------------
const API_URL = "http://localhost:8000/analyze";

// ---------------------------------------------------------------------
// Animated background
// ---------------------------------------------------------------------
VANTA.WAVES({
  el: "#vanta-bg",
  mouseControls: true,
  touchControls: true,
  minHeight: 200.0,
  minWidth: 200.0,
  scale: 1.0,
  scaleMobile: 1.0,
  color: 0x0a1930,
  shininess: 35,
  waveHeight: 18,
  waveSpeed: 0.85,
  zoom: 0.9,
});

// ---------------------------------------------------------------------
// Elements
// ---------------------------------------------------------------------
const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("fileInput");
const dropText = document.getElementById("dropText");
const fileNameEl = document.getElementById("fileName");
const jobDescription = document.getElementById("jobDescription");
const analyzeBtn = document.getElementById("analyzeBtn");
const btnText = document.getElementById("btnText");
const btnSpinner = document.getElementById("btnSpinner");
const errorMsg = document.getElementById("errorMsg");
const results = document.getElementById("results");

let selectedFile = null;

// ---------------------------------------------------------------------
// Upload interactions
// ---------------------------------------------------------------------
dropzone.addEventListener("click", () => fileInput.click());

dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropzone.classList.add("dragover");
});

dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));

dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
});

fileInput.addEventListener("change", (e) => {
  if (e.target.files.length) handleFile(e.target.files[0]);
});

function handleFile(file) {
  if (file.type !== "application/pdf") {
    showError("Please upload a PDF file.");
    return;
  }
  selectedFile = file;
  fileNameEl.textContent = `✓ ${file.name}`;
  dropText.textContent = "Drag & drop another file, or ";
  const link = document.createElement("span");
  link.className = "link";
  link.textContent = "browse";
  dropText.appendChild(link);
  analyzeBtn.disabled = false;
  hideError();
}

// ---------------------------------------------------------------------
// Analyze
// ---------------------------------------------------------------------
analyzeBtn.addEventListener("click", async () => {
  if (!selectedFile) return;
  setLoading(true);
  hideError();

  const formData = new FormData();
  formData.append("resume", selectedFile);
  if (jobDescription.value.trim()) {
    formData.append("job_description", jobDescription.value.trim());
  }

  try {
    const res = await fetch(API_URL, { method: "POST", body: formData });
    if (!res.ok) throw new Error(`Server responded with ${res.status}`);
    const data = await res.json();
    renderResults(data);
  } catch (err) {
    showError(
      `Couldn't reach the analyzer backend. Make sure it's running (uvicorn main:app --reload). Details: ${err.message}`
    );
  } finally {
    setLoading(false);
  }
});

function setLoading(isLoading) {
  analyzeBtn.disabled = isLoading;
  btnText.textContent = isLoading ? "Analyzing..." : "Analyze Resume";
  btnSpinner.classList.toggle("hidden", !isLoading);
}

function showError(msg) {
  errorMsg.textContent = msg;
  errorMsg.classList.remove("hidden");
}

function hideError() {
  errorMsg.classList.add("hidden");
}

// ---------------------------------------------------------------------
// Render
// ---------------------------------------------------------------------
function renderResults(data) {
  results.classList.remove("hidden");

  // Resume score
  document.getElementById("resumeScore").textContent = data.resume_score;
  requestAnimationFrame(() => {
    document.getElementById("resumeScoreBar").style.width = `${data.resume_score}%`;
  });

  // Skills count + chips
  document.getElementById("skillsCount").textContent = data.skills_found.length;
  const chipsEl = document.getElementById("skillsChips");
  chipsEl.innerHTML = "";
  if (data.skills_found.length === 0) {
    chipsEl.innerHTML = `<p class="muted">No known skills detected — try adding a technical skills section.</p>`;
  } else {
    data.skills_found.forEach((skill) => {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = titleCase(skill);
      chipsEl.appendChild(chip);
    });
  }

  // Job match
  const matchCard = document.getElementById("matchCard");
  const matchBreakdown = document.getElementById("matchBreakdown");
  if (data.job_match_score !== undefined) {
    document.getElementById("matchScore").textContent = `${data.job_match_score}%`;
    requestAnimationFrame(() => {
      document.getElementById("matchScoreBar").style.width = `${data.job_match_score}%`;
    });
    matchCard.classList.remove("hidden");

    matchBreakdown.innerHTML = "";
    const matchingWrap = document.createElement("div");
    matchingWrap.innerHTML = `<h4>Matching</h4>`;
    const matchingChips = document.createElement("div");
    matchingChips.className = "chips";
    if (data.matching_skills.length) {
      data.matching_skills.forEach((s) => {
        const chip = document.createElement("span");
        chip.className = "chip";
        chip.textContent = titleCase(s);
        matchingChips.appendChild(chip);
      });
    } else {
      matchingChips.innerHTML = `<p class="muted">No overlapping skills found.</p>`;
    }
    matchingWrap.appendChild(matchingChips);

    const missingWrap = document.createElement("div");
    missingWrap.style.marginTop = "16px";
    missingWrap.innerHTML = `<h4>Missing</h4>`;
    const missingChips = document.createElement("div");
    missingChips.className = "chips";
    if (data.missing_skills.length) {
      data.missing_skills.forEach((s) => {
        const chip = document.createElement("span");
        chip.className = "chip missing";
        chip.textContent = titleCase(s);
        missingChips.appendChild(chip);
      });
    } else {
      missingChips.innerHTML = `<p class="muted">Nothing missing — great alignment!</p>`;
    }
    missingWrap.appendChild(missingChips);

    matchBreakdown.appendChild(matchingWrap);
    matchBreakdown.appendChild(missingWrap);
  } else {
    document.getElementById("matchScore").textContent = "—";
    document.getElementById("matchScoreBar").style.width = "0%";
    matchBreakdown.innerHTML = `<p class="muted">Paste a job description above to see matching and missing skills.</p>`;
  }

  // AI feedback
  const ai = data.ai || {};
  document.getElementById("aiSummary").textContent =
    ai.summary || "No AI feedback available.";

  const errorEl = document.getElementById("aiError");
  if (ai.error) {
    errorEl.textContent = `Technical detail: ${ai.error}`;
    errorEl.classList.remove("hidden");
  } else {
    errorEl.classList.add("hidden");
  }

  const strengthsEl = document.getElementById("aiStrengths");
  strengthsEl.innerHTML = "";
  (ai.strengths || []).forEach((s) => {
    const li = document.createElement("li");
    li.textContent = s;
    strengthsEl.appendChild(li);
  });

  const improvementsEl = document.getElementById("aiImprovements");
  improvementsEl.innerHTML = "";
  (ai.improvements || []).forEach((s) => {
    const li = document.createElement("li");
    li.textContent = s;
    improvementsEl.appendChild(li);
  });

  // Raw text
  document.getElementById("resumeText").textContent = data.resume_text;

  results.scrollIntoView({ behavior: "smooth", block: "start" });
}

function titleCase(str) {
  return str.replace(/\w\S*/g, (t) => t.charAt(0).toUpperCase() + t.substr(1));
}
