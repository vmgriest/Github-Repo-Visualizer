const form = document.querySelector("#repo-form");
const statusEl = document.querySelector("#status");
const resultsEl = document.querySelector("#results");
const submitButton = form.querySelector("button");
let diagramZoom = 1;

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const repoUrl = document.querySelector("#repo-url").value.trim();
  const branch = document.querySelector("#branch").value.trim();

  setLoading(true, "Fetching repository tree...");
  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ repo_url: repoUrl, branch: branch || null }),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Analysis failed");
    }
    setLoading(true, "Rendering visual summary...");
    const data = await response.json();
    renderResults(data);
    statusEl.textContent = data.warnings?.length ? data.warnings.join(" ") : "Analysis complete.";
  } catch (error) {
    statusEl.textContent = error.message;
  } finally {
    setLoading(false);
  }
});

function setLoading(isLoading, message) {
  submitButton.disabled = isLoading;
  if (message) statusEl.textContent = message;
}

async function renderResults(data) {
  resultsEl.classList.remove("hidden");
  document.querySelector("#repo-name").textContent = `${data.repo} - ${data.branch}`;
  document.querySelector("#summary").textContent = data.summary;
  document.querySelector("#complexity").textContent = `Complexity ${data.complexity_score}/10`;
  document.querySelector("#cache").textContent = data.cache_hit ? "Cache hit" : "Fresh analysis";

  const stack = document.querySelector("#tech-stack");
  stack.innerHTML = "";
  data.tech_stack.forEach((item) => {
    const chip = document.createElement("span");
    chip.textContent = item;
    stack.appendChild(chip);
  });

  await window.renderMermaid(data.diagram_mermaid);
  resetDiagramZoom();

  const folders = document.querySelector("#folders");
  folders.innerHTML = "";
  data.folders.forEach((folder) => {
    const item = document.createElement("article");
    item.className = "folder";
    item.innerHTML = `
      <h3>${escapeHtml(folder.path)}</h3>
      <p>${escapeHtml(folder.summary)}</p>
      <div class="file-list">
        ${folder.key_files
          .map(
            (file) => `
              <div class="file">
                <strong>${escapeHtml(file.path)}${file.lines ? ` - ${file.lines} lines` : ""}</strong>
                <p>${escapeHtml(file.summary)}</p>
              </div>
            `,
          )
          .join("")}
      </div>
    `;
    folders.appendChild(item);
  });
}

document.querySelector("#zoom-in").addEventListener("click", () => setDiagramZoom(diagramZoom + 0.15));
document.querySelector("#zoom-out").addEventListener("click", () => setDiagramZoom(diagramZoom - 0.15));
document.querySelector("#zoom-reset").addEventListener("click", resetDiagramZoom);

function resetDiagramZoom() {
  setDiagramZoom(1);
}

function setDiagramZoom(nextZoom) {
  diagramZoom = Math.min(1.8, Math.max(0.45, nextZoom));
  const svg = document.querySelector("#diagram svg");
  if (!svg) return;
  svg.style.transform = `scale(${diagramZoom})`;
  svg.style.marginBottom = `${Math.max(0, svg.getBoundingClientRect().height * (diagramZoom - 1))}px`;
  svg.style.marginRight = `${Math.max(0, svg.getBoundingClientRect().width * (diagramZoom - 1))}px`;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
