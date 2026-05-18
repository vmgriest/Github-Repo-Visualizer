import hashlib
import json
import re
import xml.etree.ElementTree as ET

from app.models import RepoFile

IMPORTANT_DEPENDENCIES = {
    "fastapi": ("FastAPI", "web framework"),
    "uvicorn": ("Uvicorn", "ASGI server"),
    "httpx": ("HTTPX", "HTTP client"),
    "requests": ("Requests", "HTTP client"),
    "redis": ("Redis", "cache"),
    "pydantic": ("Pydantic", "validation"),
    "pydantic-settings": ("Pydantic Settings", "configuration"),
    "sqlalchemy": ("SQLAlchemy", "database ORM"),
    "psycopg": ("PostgreSQL", "database driver"),
    "psycopg2": ("PostgreSQL", "database driver"),
    "pgvector": ("pgvector", "vector search"),
    "sentence-transformers": ("sentence-transformers", "embeddings"),
    "openai": ("OpenAI API", "LLM provider"),
    "langchain": ("LangChain", "LLM orchestration"),
    "llama-index": ("LlamaIndex", "RAG framework"),
    "pytest": ("pytest", "test runner"),
    "react": ("React", "UI framework"),
    "next": ("Next.js", "web framework"),
    "vue": ("Vue", "UI framework"),
    "express": ("Express", "web framework"),
    "vite": ("Vite", "frontend tooling"),
    "typescript": ("TypeScript", "typed JavaScript"),
    "axios": ("Axios", "HTTP client"),
    "mermaid": ("Mermaid", "diagram rendering"),
    "prometheus-client": ("Prometheus", "metrics"),
}

ENTRYPOINT_NAMES = {
    "main.py",
    "app.py",
    "server.py",
    "index.js",
    "index.ts",
    "index.tsx",
    "main.js",
    "main.ts",
    "main.go",
    "lib.rs",
    "main.rs",
}


def build_dependency_mermaid(repo_name: str, files: list[RepoFile]) -> str:
    manifests = [file for file in files if _is_manifest(file)]
    entrypoints = [file for file in files if file.name.lower() in ENTRYPOINT_NAMES][:4]

    # Collect deps per manifest to keep edges clear (no cross-product fan-out)
    manifest_deps: dict[str, list[tuple[str, str, str]]] = {}
    for file in manifests[:4]:
        manifest_deps[file.path] = _collect_dependencies([file])[:10]

    lines = [
        "%%{init: {'flowchart': {'nodeSpacing': 45, 'rankSpacing': 120}} }%%",
        "graph LR",
        f"  repo[{_safe_label(repo_name)}]",
    ]

    for file in entrypoints:
        node_id = _node_id(file.path)
        lines.append(f"  {node_id}({_safe_label(file.name)})")
        lines.append(f"  repo -->|entrypoint| {node_id}")

    if manifests:
        for file in manifests[:4]:
            node_id = _node_id(file.path)
            lines.append(f"  {node_id}[{_safe_label(file.name)}]")
            lines.append(f"  repo -->|declares| {node_id}")
            for name, label, role in manifest_deps.get(file.path, [])[:10]:
                dep_id = _node_id(name)
                lines.append(f"  {dep_id}[{_safe_label(label)}]")
                lines.append(f"  {node_id} -->|{_safe_label(role)}| {dep_id}")
    else:
        lines.append("  source[Source files]")
        lines.append("  repo --> source")

    if not manifests and not entrypoints:
        lines.append("  repo --> inferred[No supported dependency manifests fetched]")

    return "\n".join(dict.fromkeys(lines))


def _collect_dependencies(files: list[RepoFile]) -> list[tuple[str, str, str]]:
    found: dict[str, tuple[str, str, str]] = {}
    for file in files:
        for raw_name in _parse_manifest_dependencies(file):
            normalized = _normalize_dependency_name(raw_name)
            if not normalized:
                continue
            label, role = IMPORTANT_DEPENDENCIES.get(normalized, (raw_name, "depends on"))
            found[normalized] = (normalized, label, role)
    important = [item for item in found.values() if item[0] in IMPORTANT_DEPENDENCIES]
    other = [item for item in found.values() if item[0] not in IMPORTANT_DEPENDENCIES]
    return sorted(important, key=lambda item: item[1].lower()) + sorted(other, key=lambda item: item[1].lower())


def _parse_manifest_dependencies(file: RepoFile) -> list[str]:
    content = file.content or ""
    name = file.name.lower()
    if not content:
        return []
    if name == "requirements.txt":
        return _parse_requirements(content)
    if name == "package.json":
        return _parse_package_json(content)
    if name == "pyproject.toml":
        return _parse_pyproject(content)
    if name == "go.mod":
        return re.findall(r"^\s*(?:require\s+)?([A-Za-z0-9_.\-/]+)\s+v\d", content, re.MULTILINE)
    if name == "cargo.toml":
        return _parse_toml_section_keys(content, "dependencies")
    if name == "pom.xml":
        return _parse_pom(content)
    if name in {"build.gradle", "build.gradle.kts"}:
        return re.findall(r"['\"]([A-Za-z0-9_.-]+):([A-Za-z0-9_.-]+):[^'\"]+['\"]", content)
    return []


def _parse_requirements(content: str) -> list[str]:
    deps = []
    for line in content.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith(("-", "git+", "http://", "https://")):
            continue
        deps.append(re.split(r"[<>=~!\[]", line, maxsplit=1)[0].strip())
    return deps


def _parse_package_json(content: str) -> list[str]:
    try:
        payload = json.loads(content)
    except json.JSONDecodeError:
        return []
    deps = []
    for section in ("dependencies", "devDependencies", "peerDependencies"):
        value = payload.get(section, {})
        if isinstance(value, dict):
            deps.extend(value)
    return deps


def _parse_pyproject(content: str) -> list[str]:
    deps = re.findall(r'^\s*["\']?([A-Za-z0-9_.-]+)[<>=~!\[]', content, re.MULTILINE)
    deps.extend(_parse_toml_array(content, "dependencies"))
    return deps


def _parse_toml_array(content: str, key: str) -> list[str]:
    match = re.search(rf"^\s*{re.escape(key)}\s*=\s*\[(.*?)\]", content, re.MULTILINE | re.DOTALL)
    if not match:
        return []
    return [re.split(r"[<>=~!\[]", item, maxsplit=1)[0] for item in re.findall(r'["\']([^"\']+)["\']', match.group(1))]


def _parse_toml_section_keys(content: str, section: str) -> list[str]:
    match = re.search(rf"^\[{re.escape(section)}\]\s*(.*?)(?:^\[|\Z)", content, re.MULTILINE | re.DOTALL)
    if not match:
        return []
    return re.findall(r"^\s*([A-Za-z0-9_.-]+)\s*=", match.group(1), re.MULTILINE)


def _parse_pom(content: str) -> list[str]:
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        return []
    deps = []
    for dependency in root.findall(".//{*}dependency"):
        artifact = dependency.find("{*}artifactId")
        if artifact is not None and artifact.text:
            deps.append(artifact.text)
    return deps


def _is_manifest(file: RepoFile) -> bool:
    return file.name.lower() in {
        "requirements.txt",
        "package.json",
        "pyproject.toml",
        "go.mod",
        "cargo.toml",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
    }


def _normalize_dependency_name(name: object) -> str:
    if isinstance(name, tuple):
        name = name[-1]
    return str(name).strip().lower().replace("_", "-")


def _node_id(value: str) -> str:
    return "d" + hashlib.md5(value.encode(), usedforsecurity=False).hexdigest()[:10]


def _safe_label(text: str) -> str:
    return text.replace("[", "(").replace("]", ")").replace('"', "'").replace("|", "/")
