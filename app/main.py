from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.analyzer import RepoAnalyzer
from app.cache import Cache
from app.config import get_settings
from app.models import AnalyzeRequest, AnalyzeResponse

settings = get_settings()
cache = Cache(settings)
analyzer = RepoAnalyzer(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await cache.connect()
    yield
    await cache.close()


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse("static/index.html")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_repo(request: AnalyzeRequest) -> AnalyzeResponse:
    repo_url = str(request.repo_url)
    cache_key = analyzer.cache_key(repo_url, request.branch)
    if not request.force_refresh:
        cached = await cache.get(cache_key)
        if cached:
            cached["cache_hit"] = True
            return AnalyzeResponse.model_validate(cached)

    try:
        result = await analyzer.analyze(repo_url, request.branch)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Repository analysis failed: {exc}") from exc

    await cache.set(cache_key, result.model_dump())
    return result

