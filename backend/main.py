from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from logger import configure_logging
from routers import chat, documents
from routers.conversations import router as conversations_router
from routers.image import router as image_router
from routers.gpts import router as gpts_router
from routers.projects import router as projects_router
from routers.usage import router as usage_router
from services.db import close_pool, init_pool


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    await init_pool()
    yield
    await close_pool()


app = FastAPI(
    title="bind AI Platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:2026", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(documents.router)
app.include_router(conversations_router)
app.include_router(image_router)
app.include_router(gpts_router)
app.include_router(projects_router)
app.include_router(usage_router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
