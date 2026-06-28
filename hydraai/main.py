"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from hydraai.database import init_db
from hydraai.dashboard.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB on startup."""
    init_db()
    yield


app = FastAPI(title="HydraAI", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="hydraai/static"), name="static")
app.include_router(router)


@app.get("/")
def root():
    return {"status": "ok", "message": "HydraAI is running"}
