import asyncio
import logging

from fastapi import FastAPI

from .api import build_router
from .config import load_settings
from .worker import ScoringService

logging.basicConfig(level=logging.INFO)

settings = load_settings()
service = ScoringService(settings)
app = FastAPI(title="Carrier Scoring Worker", version="0.1.0")
app.include_router(build_router(service, settings))


@app.on_event("startup")
async def startup_event() -> None:
    await service.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    await service.stop()
