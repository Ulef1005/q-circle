"""Authenticated API plus the self-hosted PWA shell."""
import hmac
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles

from . import __version__, store

ROOT = Path(__file__).resolve().parent.parent
bearer = HTTPBearer(auto_error=False)


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.migrate()
    yield


app = FastAPI(title="__APP_TITLE__", lifespan=lifespan)


def require_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
    supplied = credentials.credentials if credentials else ""
    # Compare bytes (also safe for non-ASCII tokens); never log caller names or secrets.
    valid = False
    for name, token in os.environ.items():
        if name.startswith("APP_TOKEN_") and name.removeprefix("APP_TOKEN_") and token:
            valid |= hmac.compare_digest(supplied.encode(), token.encode())
    if not valid:
        raise HTTPException(status_code=401, detail="Invalid bearer token", headers={"WWW-Authenticate": "Bearer"})


@app.get("/health", dependencies=[Depends(require_token)])
def health():
    return {"status": "ok", "version": __version__, "store": store.health()}


for part in ("tokens", "fonts", "app-icon"):   # only what the page loads: the rest of design/ is not for visitors
    app.mount(f"/design/{part}", StaticFiles(directory=ROOT / "design" / part), name=f"design-{part}")
app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
