from app.dependency_diagram import build_dependency_mermaid
from app.models import RepoFile


def test_dependency_diagram_extracts_python_manifest_relationships():
    files = [
        RepoFile(path="app/main.py", name="main.py", type="file"),
        RepoFile(
            path="requirements.txt",
            name="requirements.txt",
            type="file",
            content="fastapi==0.111.0\nredis>=5\nhttpx\n",
        ),
    ]

    diagram = build_dependency_mermaid("owner/repo", files)

    assert diagram.startswith("graph TD")
    assert "app/main.py" in diagram
    assert "requirements.txt" in diagram
    assert "FastAPI" in diagram
    assert "Redis" in diagram


def test_dependency_diagram_extracts_package_json_dependencies():
    files = [
        RepoFile(
            path="package.json",
            name="package.json",
            type="file",
            content='{"dependencies":{"react":"latest","vite":"latest"}}',
        )
    ]

    diagram = build_dependency_mermaid("owner/ui", files)

    assert "React" in diagram
    assert "Vite" in diagram
