import logging
import textwrap

import httpx

from app.config import Settings
from app.models import RepoFile

logger = logging.getLogger(__name__)


class Summarizer:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def summarize_file(self, file: RepoFile) -> str:
        if not file.content:
            return self.heuristic_file_summary(file)
        prompt = (
            "Summarize this repository file for a developer skimming an unfamiliar codebase. "
            "Use one concise sentence. Mention purpose, not line-by-line details.\n\n"
            f"Path: {file.path}\n\n{textwrap.shorten(file.content, width=6000, placeholder='...')}"
        )
        return await self._ask_ollama(prompt) or self.heuristic_file_summary(file)

    async def summarize_repo(
        self, repo_name: str, readme: str | None, tech_stack: list[str], key_files: list[RepoFile]
    ) -> str:
        snippets = "\n".join(f"- {file.path}: {file.lines} lines" for file in key_files[:12])
        prompt = (
            "Write a two-paragraph technical overview of this GitHub repository for a developer. "
            "Be specific, practical, and avoid hype.\n\n"
            f"Repo: {repo_name}\nTech stack hints: {', '.join(tech_stack) or 'unknown'}\n"
            f"Important files:\n{snippets}\n\nREADME excerpt:\n{(readme or '')[:5000]}"
        )
        fallback = self.heuristic_repo_summary(repo_name, readme, tech_stack, key_files)
        return await self._ask_ollama(prompt) or fallback

    async def _ask_ollama(self, prompt: str) -> str | None:
        try:
            async with httpx.AsyncClient(timeout=45) as client:
                response = await client.post(
                    f"{self.settings.ollama_base_url.rstrip('/')}/api/generate",
                    json={
                        "model": self.settings.ollama_model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {"temperature": 0.2},
                    },
                )
            response.raise_for_status()
            text = response.json().get("response", "").strip()
            return text or None
        except Exception as exc:  # pragma: no cover - depends on local Ollama
            logger.info("Ollama unavailable, using heuristic summary: %s", exc)
            return None

    @staticmethod
    def heuristic_file_summary(file: RepoFile) -> str:
        name = file.name.lower()
        if name.startswith("readme"):
            return "Project documentation that likely explains setup, usage, and the repository purpose."
        if name in {"dockerfile", "docker-compose.yml", "docker-compose.yaml"}:
            return "Container and service configuration used to run the project consistently."
        if name in {"pyproject.toml", "package.json", "requirements.txt", "go.mod", "pom.xml"}:
            return "Dependency and tooling manifest that reveals the project runtime and build system."
        if name.startswith(("main.", "app.", "server.", "index.")):
            return "Likely application entrypoint that wires together startup, routing, or primary execution."
        if file.lines > 500:
            return "Large source file with significant logic; review manually for architecture-critical details."
        return "Source or configuration file selected as relevant to understanding the repository structure."

    @staticmethod
    def heuristic_repo_summary(
        repo_name: str, readme: str | None, tech_stack: list[str], key_files: list[RepoFile]
    ) -> str:
        stack = ", ".join(tech_stack) if tech_stack else "an inferred stack from its source files"
        entrypoints = ", ".join(file.path for file in key_files[:5]) or "the top-level files"
        readme_hint = ""
        if readme:
            first_line = next((line.strip() for line in readme.splitlines() if line.strip()), "")
            readme_hint = f" The README begins with: {first_line[:180]}"
        return (
            f"{repo_name} appears to be a software project built with {stack}. "
            f"The most useful starting points are {entrypoints}.{readme_hint}\n\n"
            "This overview was generated with deterministic heuristics because the local LLM was not "
            "available. The file tree, technology hints, complexity score, and diagram are still based "
            "on live repository metadata."
        )

