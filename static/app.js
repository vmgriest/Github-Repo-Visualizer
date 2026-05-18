const form = document.querySelector("#repo-form");
const statusEl = document.querySelector("#status");
const resultsEl = document.querySelector("#results");
const submitButton = form.querySelector("button");
let diagramZoom = 1;
let currentDiagrams = { architecture: "", tree: "" };

const LANG_COLORS = {
  Python: "#3776ab",
  JavaScript: "#e8c12a",
  TypeScript: "#3178c6",
  React: "#00b4d8",
  Go: "#00acd7",
  Rust: "#ce422b",
  Java: "#f89820",
  CSS: "#264de4",
  HTML: "#e34c26",
  YAML: "#718096",
  SQL: "#336791",
  Docker: "#2496ed",
  Ruby: "#cc342d",
  PHP: "#4f5b93",
  "C#": "#68217a",
};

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
    await renderResults(data);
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

  const statFiles = document.querySelector("#stat-files");
  const statFolders = document.querySelector("#stat-folders");
  if (statFiles) statFiles.textContent = `${data.total_files ?? "?"} files`;
  if (statFolders) statFolders.textContent = `${data.total_folders ?? "?"} folders`;

  const stack = document.querySelector("#tech-stack");
  stack.innerHTML = "";
  data.tech_stack.forEach((item) => {
    const chip = document.createElement("span");
    chip.textContent = item;
    stack.appendChild(chip);
  });

  renderLanguageStats(data.language_stats || {});

  currentDiagrams = {
    architecture: data.architecture_mermaid || data.diagram_mermaid,
    tree: data.diagram_mermaid,
  };
  await renderSelectedDiagram("architecture");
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
                <strong>${escapeHtml(file.name)}${file.lines ? ` <span style="font-weight:400;color:var(--muted)">${file.lines} lines</span>` : ""}</strong>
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

function renderLanguageStats(stats) {
  const container = document.querySelector("#lang-breakdown");
  if (!container) return;
  container.innerHTML = "";
  const entries = Object.entries(stats);
  if (!entries.length) {
    container.innerHTML = '<span style="color:var(--muted);font-size:0.82rem">No data</span>';
    return;
  }
  const total = entries.reduce((sum, [, n]) => sum + n, 0);
  entries.slice(0, 8).forEach(([lang, count]) => {
    const pct = ((count / total) * 100).toFixed(1);
    const color = LANG_COLORS[lang] || "var(--accent)";
    const row = document.createElement("div");
    row.className = "lang-bar-item";
    row.innerHTML = `
      <span class="lang-name" title="${escapeHtml(lang)}">${escapeHtml(lang)}</span>
      <div class="lang-bar-track">
        <div class="lang-bar-fill" style="width:${pct}%;background:${color}"></div>
      </div>
      <span class="lang-count">${count}</span>
    `;
    container.appendChild(row);
  });
}

document.querySelector("#zoom-in").addEventListener("click", () => setDiagramZoom(diagramZoom + 0.15));
document.querySelector("#zoom-out").addEventListener("click", () => setDiagramZoom(diagramZoom - 0.15));
document.querySelector("#zoom-reset").addEventListener("click", resetDiagramZoom);
document
  .querySelector("#show-architecture")
  .addEventListener("click", () => renderSelectedDiagram("architecture"));
document.querySelector("#show-tree").addEventListener("click", () => renderSelectedDiagram("tree"));

async function renderSelectedDiagram(kind) {
  await window.renderMermaid(currentDiagrams[kind]);
  document.querySelector("#show-architecture").classList.toggle("active", kind === "architecture");
  document.querySelector("#show-tree").classList.toggle("active", kind === "tree");
  resetDiagramZoom();
}

function resetDiagramZoom() {
  setDiagramZoom(1);
}

function setDiagramZoom(nextZoom) {
  diagramZoom = Math.min(2.0, Math.max(0.3, nextZoom));
  const svg = document.querySelector("#diagram svg");
  if (!svg) return;
  svg.style.zoom = diagramZoom;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
