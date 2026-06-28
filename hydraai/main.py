"""FastAPI application entry point."""

import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from hydraai.dashboard.routes import router

# Ensure data directory exists
os.makedirs("data", exist_ok=True)

app = FastAPI(title="HydraAI")
app.mount("/static", StaticFiles(directory="hydraai/static"), name="static")
app.include_router(router)


@app.get("/api/status")
def status():
    return {"status": "ok", "message": "HydraAI is running"}
