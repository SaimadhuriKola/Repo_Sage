from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import chat, repos

app = FastAPI(
    title="RepoSage API",
    description="Multi-tenant backend for indexing and querying GitHub repositories",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(repos.router)
app.include_router(chat.router)


@app.get("/health")
async def health_check() -> dict:
    return {"status": "ok", "version": "0.1.0"}


@app.get("/")
async def root() -> dict:
    return {
        "service": "RepoSage API",
        "version": "0.1.0",
        "endpoints": {
            "health": "/health",
            "docs": "/docs",
            "openapi": "/openapi.json",
            "repos": "/repos",
        },
    }
