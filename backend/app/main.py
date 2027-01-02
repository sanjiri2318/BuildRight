import re
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from .api import chat, export, projects, rules
from .auth import routes as auth
from .config import settings
from .models.db import Base, engine
from .schemas.plan import OpError

STATIC = Path(__file__).parent / "static"


@lru_cache
def page() -> tuple[str, str]:
    """The page of the web app, and the name of its script, which changes with every version."""
    file = STATIC / "index.html"
    html = file.read_text(encoding="utf-8") if file.is_file() else ""
    found = re.search(r"/assets/(index-[\w-]+\.js)", html)
    return html, found[1] if found else ""


@asynccontextmanager
async def lifespan(_: FastAPI):
    if engine.dialect.name == "sqlite":      # PostgreSQL uses the Alembic migrations
        Base.metadata.create_all(engine)
    yield


app = FastAPI(title="BuildRight", version="1.0", lifespan=lifespan)
if settings().cors:
    app.add_middleware(CORSMiddleware, allow_origins=settings().cors, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def version(request: Request, call_next):
    """Tells a page that is still open from before an update that there is a newer one."""
    answer = await call_next(request)
    if request.url.path.startswith("/api/") and page()[1]:
        answer.headers["X-App-Version"] = page()[1]
    return answer


@app.exception_handler(OpError)
def op_error(_, e: OpError):
    return JSONResponse({"error": "op_invalid", "message": str(e)}, status_code=422)


v1 = APIRouter(prefix="/api/v1")
for part in (auth, projects, chat, export, rules):
    v1.include_router(part.router)


@v1.get("/health")
def health():
    return {"ok": True}


app.include_router(v1)


@app.get("/{path:path}", include_in_schema=False)
def web(path: str):
    """The built web app. Unknown paths open the app itself."""
    if path.startswith("api/"):
        return JSONResponse({"detail": "Not found"}, status_code=404)
    file = (STATIC / path).resolve()
    if path and path != "index.html" and file.is_relative_to(STATIC.resolve()) and file.is_file():
        if path.startswith("assets/"):       # their names change with their contents, so browsers and hosts may keep them
            return FileResponse(file, headers={"Cache-Control": "public, max-age=31536000, s-maxage=31536000, immutable"})
        return FileResponse(file, headers={"Cache-Control": "public, max-age=3600, s-maxage=86400"})
    if page()[0]:                            # never from a cache: two versions have the same size, so a host can take the new page for the old one
        return HTMLResponse(page()[0], headers={"Cache-Control": "no-store"})
    return JSONResponse({"detail": "The web app is not built yet. See the README."}, status_code=404)
