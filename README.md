# GitHub Repo Explorer

AI-powered codebase visualizer: paste a GitHub repository URL and get a file-tree summary, technology stack hints, complexity score, Mermaid.js architecture diagram, and folder/file explanations.

## Features

- FastAPI API with a small static dashboard
- GitHub Contents API integration, no local clone required
- Ollama-compatible LLM summarization with heuristic fallback
- Redis cache with 24 hour TTL
- Mermaid.js diagrams for repo structure
- Smart file prioritization for README, app entrypoints, config, Docker, and dependency files
- Docker Compose for API, Redis, Ollama, Prometheus, and Grafana
- k6 load-test script

## Quick Start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

Analyze a repo:

```bash
curl -X POST http://127.0.0.1:8000/api/analyze ^
  -H "Content-Type: application/json" ^
  -d "{\"repo_url\":\"https://github.com/tiangolo/fastapi\"}"
```

## Docker Compose

```bash
docker compose up --build
```

The API runs at `http://127.0.0.1:8000`. Redis, Ollama, Prometheus, and Grafana are included for a production-style local stack.

## Environment

Copy `.env.example` to `.env` if you want to customize settings.

- `GITHUB_TOKEN`: optional, raises GitHub API rate limits
- `REDIS_URL`: defaults to `redis://localhost:6379/0`
- `OLLAMA_BASE_URL`: defaults to `http://localhost:11434`
- `OLLAMA_MODEL`: defaults to `gemma2:2b`
- `CACHE_TTL_SECONDS`: defaults to 86400

## API

### `POST /api/analyze`

```json
{
  "repo_url": "https://github.com/owner/repo",
  "branch": "main",
  "force_refresh": false
}
```

### Response

```json
{
  "repo": "owner/repo",
  "branch": "main",
  "summary": "Two-paragraph repository overview...",
  "diagram_mermaid": "graph TD\n  root[owner/repo] --> src[src/]",
  "folders": [],
  "tech_stack": ["Python", "FastAPI"],
  "complexity_score": 6.4,
  "cache_hit": false
}
```

## Load Test

```bash
k6 run load-tests/analyze.js
```

## Resume Bullets

**GitHub Repo Explorer — AI Codebase Visualizer** | FastAPI, Ollama, Redis, Mermaid.js
- Built a repo analysis pipeline that retrieves, prioritizes, and summarizes GitHub codebases using local LLM inference with deterministic fallbacks.
- Generated Mermaid architecture diagrams and folder/file summaries to reduce manual codebase triage time.
- Added Redis caching, async GitHub API calls, Docker Compose deployment, and k6 load testing for production-minded observability.

