import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core.settings import get_settings
from .middleware import (
    ErrorHandlerMiddleware,
    RateLimitMiddleware,
    RequestLoggingMiddleware,
    init_rate_limiter,
)
from .routers import chat, repos

# Configure application-wide logging so module loggers actually emit records.
# Without this, logger.info/warning calls are dropped by the default root
# logger (which is set to WARNING) and errors are effectively swallowed.
logging.basicConfig(
    level=logging.DEBUG if get_settings().debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

# Initialize rate limiter
init_rate_limiter()

app = FastAPI(
    title="RepoSage API",
    description="Multi-tenant backend for indexing and querying GitHub repositories",
    version="0.1.0",
)

# Add middleware (order matters: inner middleware runs last)
# Error handler should be outermost
app.add_middleware(ErrorHandlerMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RateLimitMiddleware)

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
