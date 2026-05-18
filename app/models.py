from pydantic import BaseModel, Field, HttpUrl


class AnalyzeRequest(BaseModel):
    repo_url: HttpUrl
    branch: str | None = None
    force_refresh: bool = False


class KeyFileSummary(BaseModel):
    name: str
    path: str
    summary: str
    language: str | None = None
    lines: int = 0
    priority: int = 0


class FolderSummary(BaseModel):
    name: str
    path: str
    summary: str
    key_files: list[KeyFileSummary] = Field(default_factory=list)


class AnalyzeResponse(BaseModel):
    repo: str
    branch: str
    summary: str
    diagram_mermaid: str
    architecture_mermaid: str | None = None
    folders: list[FolderSummary]
    tech_stack: list[str]
    complexity_score: float
    cache_hit: bool = False
    warnings: list[str] = Field(default_factory=list)
    total_files: int = 0
    total_folders: int = 0
    language_stats: dict[str, int] = Field(default_factory=dict)


class RepoFile(BaseModel):
    path: str
    name: str
    type: str
    size: int = 0
    download_url: str | None = None
    content: str | None = None
    lines: int = 0
