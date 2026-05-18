import asyncio
import hashlib
from collections import defaultdict

from app.config import Settings
from app.dependency_diagram import build_dependency_mermaid
from app.github_client import GitHubClient, RepoRef
from app.models import AnalyzeResponse, FolderSummary, KeyFileSummary, RepoFile
from app.summarizer import Summarizer

DEPENDENCY_FILES = {
    "package.json": ["JavaScript", "Node.js"],
    "requirements.txt": ["Python"],
    "pyproject.toml": ["Python"],
    "poetry.lock": ["Python"],
    "go.mod": ["Go"],
    "Cargo.toml": ["Rust"],
    "pom.xml": ["Java"],
    "build.gradle": ["Java", "Gradle"],
    "dockerfile": ["Docker"],
    "docker-compose.yml": ["Docker Compose"],
    "docker-compose.yaml": ["Docker Compose"],
}

EXTENSION_STACK = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "React",
    ".ts": "TypeScript",
    ".tsx": "React",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".cs": "C#",
    ".rb": "Ruby",
    ".php": "PHP",
    ".html": "HTML",
    ".css": "CSS",
    ".sql": "SQL",
    ".yml": "YAML",
    ".yaml": "YAML",
}


class RepoAnalyzer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.github = GitHubClient(settings)
        self.summarizer = Summarizer(settings)

    async def analyze(self, repo_url: str, branch: str | None = None) -> AnalyzeResponse:
        ref = self.github.parse_repo_url(repo_url, branch)
        if not ref.branch:
            ref = RepoRef(ref.owner, ref.repo, await self.github.get_default_branch(ref))

        tree = await self.github.get_tree(ref)
        file_tree = [item for item in tree if item.type == "file"]
        prioritized = self.prioritize_files(file_tree)[: self.settings.max_files_to_fetch]
        fetched = await asyncio.gather(
            *(self.github.fetch_file_content(ref, file) for file in prioritized)
        )

        tech_stack = self.detect_stack(file_tree)
        readme = next((file.content for file in fetched if file.name.lower().startswith("readme")), None)
        key_summaries = await asyncio.gather(*(self.summarizer.summarize_file(file) for file in fetched))
        files_with_summaries = list(zip(fetched, key_summaries, strict=False))
        folders = self.build_folder_summaries(tree, files_with_summaries)
        summary = await self.summarizer.summarize_repo(ref.full_name, readme, tech_stack, fetched)
        warnings = self.build_warnings(file_tree, fetched)

        language_stats = self.compute_language_stats(file_tree)
        total_folders = len({file.path.rsplit("/", 1)[0] for file in file_tree if "/" in file.path})

        return AnalyzeResponse(
            repo=ref.full_name,
            branch=ref.branch or "main",
            summary=summary,
            diagram_mermaid=self.build_mermaid(ref.full_name, tree),
            architecture_mermaid=build_dependency_mermaid(ref.full_name, fetched),
            folders=folders,
            tech_stack=tech_stack,
            complexity_score=self.complexity_score(file_tree),
            cache_hit=False,
            warnings=warnings,
            total_files=len(file_tree),
            total_folders=total_folders,
            language_stats=language_stats,
        )

    def cache_key(self, repo_url: str, branch: str | None) -> str:
        raw = f"{repo_url}|{branch or ''}|v1"
        return "repo-analysis:" + hashlib.sha256(raw.encode()).hexdigest()

    @staticmethod
    def prioritize_files(files: list[RepoFile]) -> list[RepoFile]:
        def priority(file: RepoFile) -> int:
            lower = file.name.lower()
            path = file.path.lower()
            score = 0
            if lower.startswith("readme"):
                score += 140
            if lower in DEPENDENCY_FILES:
                score += 90
            if lower in {"dockerfile", "docker-compose.yml", "docker-compose.yaml"}:
                score += 85
            if lower.startswith(("main.", "app.", "server.", "index.")):
                score += 80
            if any(part in path for part in ["src/", "app/", "api/", "lib/"]):
                score += 25
            if file.size > 0:
                score += max(0, 20 - file.size // 20_000)
            return score

        return sorted(files, key=lambda file: (priority(file), -len(file.path)), reverse=True)

    @staticmethod
    def detect_stack(files: list[RepoFile]) -> list[str]:
        stack: set[str] = set()
        for file in files:
            lower = file.name.lower()
            stack.update(DEPENDENCY_FILES.get(lower, []))
            for ext, label in EXTENSION_STACK.items():
                if lower.endswith(ext):
                    stack.add(label)
        preferred_order = [
            "Python",
            "FastAPI",
            "JavaScript",
            "TypeScript",
            "React",
            "Node.js",
            "Go",
            "Rust",
            "Java",
            "Docker",
            "Docker Compose",
            "SQL",
            "YAML",
            "HTML",
            "CSS",
        ]
        return [item for item in preferred_order if item in stack] + sorted(stack - set(preferred_order))

    @staticmethod
    def build_folder_summaries(
        tree: list[RepoFile], files_with_summaries: list[tuple[RepoFile, str]]
    ) -> list[FolderSummary]:
        folder_files: dict[str, list[KeyFileSummary]] = defaultdict(list)
        for file, summary in files_with_summaries:
            folder = file.path.rsplit("/", 1)[0] if "/" in file.path else "."
            folder_files[folder].append(
                KeyFileSummary(
                    name=file.name,
                    path=file.path,
                    summary=summary,
                    language=_language_for(file.path),
                    lines=file.lines,
                )
            )

        folders = sorted({file.path.rsplit("/", 1)[0] for file in tree if "/" in file.path})
        if "." not in folder_files:
            folders.insert(0, ".")

        result: list[FolderSummary] = []
        for folder in folders[:30]:
            key_files = folder_files.get(folder, [])[:5]
            direct_count = sum(
                1
                for file in tree
                if file.path.rsplit("/", 1)[0] == folder and file.type == "file"
            )
            langs = sorted({kf.language for kf in key_files if kf.language})
            lang_str = f" ({', '.join(langs)})" if langs else ""
            file_word = "file" if direct_count == 1 else "files"
            if folder == ".":
                summary = f"Root directory with {direct_count} top-level {file_word}{lang_str}."
            else:
                summary = f"{direct_count} {file_word}{lang_str}."
            if key_files:
                names = ", ".join(kf.name for kf in key_files[:3])
                summary += f" Key: {names}."
            result.append(FolderSummary(name=folder.rsplit("/", 1)[-1], path=folder, summary=summary, key_files=key_files))
        return result

    @staticmethod
    def build_mermaid(repo_name: str, tree: list[RepoFile]) -> str:
        lines = [
            "%%{init: {'flowchart': {'nodeSpacing': 50, 'rankSpacing': 100}} }%%",
            "graph LR",
            f"  root[{_safe_label(repo_name)}]",
        ]
        seen: set[str] = set()
        for item in tree[:80]:
            parts = item.path.split("/")
            parent = "root"
            current_path = ""
            for idx, part in enumerate(parts[:3]):
                current_path = f"{current_path}/{part}" if current_path else part
                node_id = _node_id(current_path)
                if node_id not in seen:
                    label = f"{part}/" if idx < len(parts) - 1 or item.type == "dir" else part
                    lines.append(f"  {node_id}[{_safe_label(label)}]")
                    seen.add(node_id)
                lines.append(f"  {parent} --> {node_id}")
                parent = node_id
                if len(lines) > 120:
                    return "\n".join(dict.fromkeys(lines))
        return "\n".join(dict.fromkeys(lines))

    @staticmethod
    def compute_language_stats(files: list[RepoFile]) -> dict[str, int]:
        stats: dict[str, int] = {}
        for file in files:
            lang = _language_for(file.path)
            if lang:
                stats[lang] = stats.get(lang, 0) + 1
        return dict(sorted(stats.items(), key=lambda x: -x[1]))

    @staticmethod
    def complexity_score(files: list[RepoFile]) -> float:
        file_count = len(files)
        total_size = sum(file.size for file in files)
        folder_count = len({file.path.rsplit("/", 1)[0] for file in files if "/" in file.path})
        score = 1 + min(4, file_count / 80) + min(3, total_size / 1_500_000) + min(2, folder_count / 25)
        return round(min(score, 10), 1)

    @staticmethod
    def build_warnings(files: list[RepoFile], fetched: list[RepoFile]) -> list[str]:
        warnings = []
        large = [file.path for file in fetched if file.lines > 500]
        if large:
            warnings.append(f"Large files may need manual review: {', '.join(large[:5])}")
        if len(files) > 450:
            warnings.append("Repository tree was truncated to keep analysis responsive.")
        return warnings


def _language_for(path: str) -> str | None:
    lower = path.lower()
    for ext, label in EXTENSION_STACK.items():
        if lower.endswith(ext):
            return label
    return None


def _node_id(path: str) -> str:
    return "n" + hashlib.md5(path.encode(), usedforsecurity=False).hexdigest()[:10]


def _safe_label(text: str) -> str:
    return text.replace("[", "(").replace("]", ")").replace('"', "'")
