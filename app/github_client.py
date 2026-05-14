import base64
import re
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from app.config import Settings
from app.models import RepoFile

SKIP_PARTS = {
    ".git",
    ".next",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "site-packages",
    "target",
    "venv",
    ".venv",
}

TEXT_EXTENSIONS = {
    ".c",
    ".cpp",
    ".cs",
    ".css",
    ".dockerfile",
    ".go",
    ".html",
    ".java",
    ".js",
    ".json",
    ".jsx",
    ".kt",
    ".md",
    ".php",
    ".py",
    ".rb",
    ".rs",
    ".sh",
    ".sql",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}


@dataclass(frozen=True)
class RepoRef:
    owner: str
    repo: str
    branch: str | None = None

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.repo}"


class GitHubClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.base_url = "https://api.github.com"

    def parse_repo_url(self, repo_url: str, branch: str | None = None) -> RepoRef:
        parsed = urlparse(repo_url)
        parts = [part for part in parsed.path.strip("/").split("/") if part]
        if parsed.netloc.lower() != "github.com" or len(parts) < 2:
            raise ValueError("Provide a GitHub URL like https://github.com/owner/repo")
        repo = re.sub(r"\.git$", "", parts[1])
        return RepoRef(owner=parts[0], repo=repo, branch=branch)

    async def get_default_branch(self, ref: RepoRef) -> str:
        async with self._client() as client:
            response = await client.get(f"/repos/{ref.owner}/{ref.repo}")
            response.raise_for_status()
            return response.json().get("default_branch", "main")

    async def get_tree(self, ref: RepoRef) -> list[RepoFile]:
        branch = ref.branch or await self.get_default_branch(ref)
        async with self._client() as client:
            response = await client.get(
                f"/repos/{ref.owner}/{ref.repo}/git/trees/{branch}", params={"recursive": "1"}
            )
            if response.status_code == 409:
                raise ValueError(
                    f"GitHub could not return a file tree for {ref.full_name} on branch "
                    f"'{branch}'. The repository may be empty, newly created, or the selected "
                    "branch may not have any commits yet."
                )
            if response.status_code == 404:
                raise ValueError(
                    f"GitHub could not find branch '{branch}' for {ref.full_name}. "
                    "Try leaving the branch field blank to use the default branch."
                )
            response.raise_for_status()
            tree = response.json().get("tree", [])

        files: list[RepoFile] = []
        for item in tree[: self.settings.max_tree_items]:
            path = item.get("path", "")
            if not path or self._should_skip(path):
                continue
            kind = "dir" if item.get("type") == "tree" else "file"
            files.append(
                RepoFile(
                    path=path,
                    name=path.rsplit("/", 1)[-1],
                    type=kind,
                    size=item.get("size") or 0,
                )
            )
        return files

    async def fetch_file_content(self, ref: RepoRef, file: RepoFile) -> RepoFile:
        branch = ref.branch or await self.get_default_branch(ref)
        if file.type != "file" or not self._looks_text(file.path):
            return file
        async with self._client() as client:
            response = await client.get(
                f"/repos/{ref.owner}/{ref.repo}/contents/{file.path}", params={"ref": branch}
            )
            response.raise_for_status()
            payload = response.json()
        if payload.get("encoding") != "base64" or not payload.get("content"):
            return file
        content = base64.b64decode(payload["content"]).decode("utf-8", errors="replace")
        return file.model_copy(update={"content": content, "lines": len(content.splitlines())})

    def _client(self) -> httpx.AsyncClient:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "github-repo-explorer",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.settings.github_token:
            headers["Authorization"] = f"Bearer {self.settings.github_token}"
        return httpx.AsyncClient(base_url=self.base_url, headers=headers, timeout=20)

    @staticmethod
    def _should_skip(path: str) -> bool:
        return any(part in SKIP_PARTS for part in path.split("/"))

    @staticmethod
    def _looks_text(path: str) -> bool:
        lower = path.lower()
        if lower in {"dockerfile", "makefile", "readme", "license"}:
            return True
        return any(lower.endswith(ext) for ext in TEXT_EXTENSIONS)
