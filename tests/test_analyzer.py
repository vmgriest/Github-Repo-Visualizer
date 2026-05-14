from app.analyzer import RepoAnalyzer
from app.config import Settings
from app.models import RepoFile


def analyzer() -> RepoAnalyzer:
    return RepoAnalyzer(Settings())


def test_prioritize_files_prefers_readme_and_entrypoints():
    files = [
        RepoFile(path="src/deep/feature.py", name="feature.py", type="file", size=100),
        RepoFile(path="README.md", name="README.md", type="file", size=100),
        RepoFile(path="app/main.py", name="main.py", type="file", size=100),
    ]

    ordered = analyzer().prioritize_files(files)

    assert ordered[0].name == "README.md"
    assert ordered[1].name == "main.py"


def test_detect_stack_from_dependency_files_and_extensions():
    files = [
        RepoFile(path="pyproject.toml", name="pyproject.toml", type="file"),
        RepoFile(path="static/app.js", name="app.js", type="file"),
        RepoFile(path="Dockerfile", name="Dockerfile", type="file"),
    ]

    stack = analyzer().detect_stack(files)

    assert "Python" in stack
    assert "JavaScript" in stack
    assert "Docker" in stack


def test_mermaid_contains_repo_root_and_paths():
    files = [
        RepoFile(path="app/main.py", name="main.py", type="file"),
        RepoFile(path="README.md", name="README.md", type="file"),
    ]

    diagram = analyzer().build_mermaid("owner/repo", files)

    assert diagram.startswith("graph TD")
    assert "owner/repo" in diagram
    assert "README.md" in diagram

