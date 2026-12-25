import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.database import engine
from app.core.queue import redis_connection
from app.core.vector_db import client as vector_client
from app.db.models.image_embedding import COLLECTION_NAME
from app.routers.asset import assetRouter
from app.routers.auth import authRouter
from app.utils.init_vector_db import init_vector

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Schema changes are applied by the migration job before starting the API.
    init_vector()
    yield


app = FastAPI(title="LensOS API", lifespan=lifespan)
origins = [origin.strip() for origin in os.getenv(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(authRouter, tags=["auth"], prefix="/auth")
app.include_router(assetRouter, tags=["asset"], prefix="/asset")


@app.get("/health/live", include_in_schema=False)
def liveness():
    return {"status": "ok"}


@app.get("/health/ready", include_in_schema=False)
def readiness():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        redis_connection.ping()
        vector_client.get_collection(COLLECTION_NAME)
    except Exception:
        logger.exception("Readiness check failed")
        raise HTTPException(status_code=503, detail="Dependencies unavailable")
    return {"status": "ready"}
