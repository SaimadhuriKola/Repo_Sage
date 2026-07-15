"""
Repository ingestion router for RepoSage API.

Handles GitHub repository cloning, parsing, embedding, and storage
with real-time SSE progress streaming.
"""

import asyncio
import json
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from ..core.auth import get_current_user
from ..services.ingestion.ast_chunker import extract_imports, parse_file
from ..services.ingestion.embedder import embed_chunks, EmbeddingConfig
from ..services.ingestion.repo_walker import (
    IngestionError,
    cleanup_repo,
    clone_and_walk,
)
from ..services.ingestion.storage import StorageManager

logger = logging.getLogger(__name__)


# Request/Response models
class RepoCreateRequest(BaseModel):
    """Request body for creating a new repo ingestion."""

    github_url: str


class RepoResponse(BaseModel):
    """Response for repository operations."""

    repo_id: str
    status: str
    github_url: Optional[str] = None
    file_count: Optional[int] = None
    chunk_count: Optional[int] = None
    error_message: Optional[str] = None


class ProgressEvent(BaseModel):
    """Progress event for SSE streaming."""

    stage: str  # cloning|parsing|embedding|storing|ready|error
    progress: int  # 0-100
    message: str


# In-memory progress tracking (upgrade to Redis for production)
ingestion_status: dict[str, dict] = {}
ingestion_status_lock = asyncio.Lock()


async def _update_progress(repo_id: str, event: ProgressEvent):
    """Update ingestion progress."""
    async with ingestion_status_lock:
        if repo_id not in ingestion_status:
            ingestion_status[repo_id] = {"events": []}
        ingestion_status[repo_id]["events"].append(event.dict())
        ingestion_status[repo_id]["latest"] = event.dict()


async def _stream_progress(repo_id: str):
    """Stream progress events for a repository."""
    while True:
        async with ingestion_status_lock:
            if repo_id in ingestion_status:
                events = ingestion_status[repo_id].get("events", [])
                if events:
                    latest = events[-1]
                    yield json.dumps(latest)

                    # Stop streaming if terminal state reached
                    if latest.get("stage") in ("ready", "error"):
                        break

        await asyncio.sleep(0.5)


async def run_ingestion(
    repo_id: str,
    user_id: str,
    github_url: str,
    storage: StorageManager,
    embedding_config: Optional[EmbeddingConfig] = None,
):
    """
    Background task for repository ingestion pipeline.

    Stages:
    1. Clone repository (0-10%)
    2. Parse files and extract chunks (10-40%)
    3. Generate embeddings (40-90%)
    4. Store in database (90-100%)

    Args:
        repo_id: Repository identifier
        user_id: User identifier
        github_url: GitHub repository URL
        storage: Storage manager instance
        embedding_config: Optional embedding configuration
    """
    try:
        # Stage 1: Clone and walk repository (0-10%)
        await _update_progress(
            repo_id,
            ProgressEvent(stage="cloning", progress=0, message="Starting repository clone..."),
        )

        try:
            files = await clone_and_walk(github_url, repo_id)
        except Exception as e:
            logger.exception("Clone failed for repo %s", repo_id)
            await _update_progress(
                repo_id,
                ProgressEvent(
                    stage="error",
                    progress=0,
                    message=f"Clone failed: {str(e)}",
                ),
            )
            await storage.update_repo_status(
                repo_id,
                "error",
                error_message=f"Clone failed: {str(e)}",
            )
            return

        await _update_progress(
            repo_id,
            ProgressEvent(
                stage="cloning",
                progress=10,
                message=f"Cloned {len(files)} files",
            ),
        )

        # Stage 2: Parse files and extract chunks (10-40%)
        await _update_progress(
            repo_id,
            ProgressEvent(
                stage="parsing",
                progress=10,
                message="Parsing files and extracting chunks...",
            ),
        )

        all_chunks = []
        all_edges = []
        total_files = len(files)

        for i, file_info in enumerate(files):
            # Parse chunks
            chunks = parse_file(file_info)
            all_chunks.extend(chunks)

            # Extract imports
            edges = extract_imports(file_info)
            all_edges.extend(edges)

            # Update progress (10-40%)
            progress = 10 + int((i / total_files) * 30)
            if i % 10 == 0:  # Update every 10 files to avoid spam
                await _update_progress(
                    repo_id,
                    ProgressEvent(
                        stage="parsing",
                        progress=progress,
                        message=f"Parsed {i+1}/{total_files} files, {len(all_chunks)} chunks",
                    ),
                )

        await _update_progress(
            repo_id,
            ProgressEvent(
                stage="parsing",
                progress=40,
                message=f"Extracted {len(all_chunks)} chunks from {total_files} files",
            ),
        )

        # Stage 3: Generate embeddings (40-90%)
        await _update_progress(
            repo_id,
            ProgressEvent(
                stage="embedding",
                progress=40,
                message="Generating embeddings...",
            ),
        )

        try:
            chunk_embeddings = await embed_chunks(all_chunks, embedding_config)
        except Exception as e:
            logger.exception("Embedding failed for repo %s", repo_id)
            await _update_progress(
                repo_id,
                ProgressEvent(
                    stage="error",
                    progress=40,
                    message=f"Embedding failed: {str(e)}",
                ),
            )
            await storage.update_repo_status(
                repo_id,
                "error",
                file_count=len(files),
                chunk_count=len(all_chunks),
                error_message=f"Embedding failed: {str(e)}",
            )
            return

        # Update progress during embedding (40-90%)
        batch_size = 100
        for i in range(0, len(chunk_embeddings), batch_size):
            progress = 40 + int((i / len(chunk_embeddings)) * 50)
            await _update_progress(
                repo_id,
                ProgressEvent(
                    stage="embedding",
                    progress=min(progress, 89),
                    message=f"Embedded {min(i + batch_size, len(chunk_embeddings))}/{len(chunk_embeddings)} chunks",
                ),
            )
            await asyncio.sleep(0.1)  # Yield to event loop

        await _update_progress(
            repo_id,
            ProgressEvent(
                stage="embedding",
                progress=90,
                message=f"Completed {len(chunk_embeddings)} embeddings",
            ),
        )

        # Stage 4: Store in database (90-100%)
        await _update_progress(
            repo_id,
            ProgressEvent(
                stage="storing",
                progress=90,
                message="Storing chunks and graph edges...",
            ),
        )

        try:
            stored_chunks = await storage.store_chunks(
                repo_id,
                user_id,
                chunk_embeddings,
            )

            stored_edges = await storage.store_graph_edges(
                repo_id,
                user_id,
                all_edges,
            )

            await storage.update_repo_status(
                repo_id,
                "ready",
                file_count=len(files),
                chunk_count=stored_chunks,
            )

        except Exception as e:
            logger.exception("Storage failed for repo %s", repo_id)
            await _update_progress(
                repo_id,
                ProgressEvent(
                    stage="error",
                    progress=90,
                    message=f"Storage failed: {str(e)}",
                ),
            )
            await storage.update_repo_status(
                repo_id,
                "error",
                file_count=len(files),
                chunk_count=len(all_chunks),
                error_message=f"Storage failed: {str(e)}",
            )
            return

        await _update_progress(
            repo_id,
            ProgressEvent(
                stage="ready",
                progress=100,
                message=f"Ingestion complete: {len(files)} files, {stored_chunks} chunks, {stored_edges} edges",
            ),
        )

    except Exception as e:
        logger.exception("Unexpected error during ingestion for repo %s", repo_id)
        await _update_progress(
            repo_id,
            ProgressEvent(
                stage="error",
                progress=0,
                message=f"Unexpected error: {str(e)}",
            ),
        )
        await storage.update_repo_status(
            repo_id,
            "error",
            error_message=f"Unexpected error: {str(e)}",
        )

    finally:
        # Clean up cloned repository
        cleanup_repo(repo_id)


# FastAPI Router
router = APIRouter(prefix="/repos", tags=["repositories"])


@router.post("")
async def create_repo(
    request_body: RepoCreateRequest,
    background_tasks: BackgroundTasks,
    user_id: str = Depends(get_current_user),
) -> RepoResponse:
    """
    Create a new repository ingestion job.

    Validates GitHub URL, creates database entry, and launches background
    ingestion task with SSE progress streaming.

    Args:
        request_body: RepoCreateRequest with github_url
        background_tasks: FastAPI BackgroundTasks
        user_id: Authenticated user ID

    Returns:
        RepoResponse with repo_id and status='queued'

    Raises:
        HTTPException: 400 if URL is invalid, 409 if repo already exists
    """
    # Validate GitHub URL
    try:
        from ..services.ingestion.repo_walker import _parse_github_url

        _parse_github_url(request_body.github_url)
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid GitHub URL: {str(e)}",
        ) from e

    # Generate repo_id
    repo_id = str(uuid.uuid4())

    # Get storage manager
    from ..services.ingestion.storage import get_storage_manager

    storage = get_storage_manager()

    # Initialize progress tracking
    async with ingestion_status_lock:
        ingestion_status[repo_id] = {
            "events": [
                ProgressEvent(
                    stage="queued",
                    progress=0,
                    message="Repository ingestion queued",
                ).dict()
            ],
            "latest": {
                "stage": "queued",
                "progress": 0,
                "message": "Repository ingestion queued",
            },
        }

    # Launch background task
    background_tasks.add_task(
        run_ingestion,
        repo_id,
        user_id,
        request_body.github_url,
        storage,
    )

    return RepoResponse(
        repo_id=repo_id,
        status="queued",
        github_url=request_body.github_url,
    )


@router.get("/{repo_id}/progress")
async def get_repo_progress(
    repo_id: str,
    user_id: str = Depends(get_current_user),
):
    """
    Stream repository ingestion progress via Server-Sent Events.

    Opens an SSE stream that emits progress events as the repository
    is ingested. Closes when ingestion completes (ready or error).

    Args:
        repo_id: Repository identifier
        user_id: Authenticated user ID

    Returns:
        EventSourceResponse with SSE stream
    """
    async def event_generator():
        """Generate SSE events."""
        while True:
            async with ingestion_status_lock:
                if repo_id not in ingestion_status:
                    yield f"data: {json.dumps({'error': 'Repository not found'})}\n\n"
                    break

                latest = ingestion_status[repo_id].get("latest", {})

            if latest:
                yield f"data: {json.dumps(latest)}\n\n"

                if latest.get("stage") in ("ready", "error"):
                    break

            await asyncio.sleep(0.5)

    return EventSourceResponse(event_generator())


@router.get("")
async def list_repos(
    limit: int = 50,
    offset: int = 0,
    user_id: str = Depends(get_current_user),
) -> list[RepoResponse]:
    """
    List all repositories for the authenticated user.

    Args:
        limit: Maximum number of repos to return
        offset: Pagination offset
        user_id: Authenticated user ID

    Returns:
        List of RepoResponse objects
    """
    from ..services.ingestion.storage import get_storage_manager

    storage = get_storage_manager()

    try:
        repos = await storage.list_repos(user_id, limit, offset)
        return [
            RepoResponse(
                repo_id=repo["repo_id"],
                status=repo["status"],
                github_url=repo["github_url"],
                file_count=repo["file_count"],
                chunk_count=repo["chunk_count"],
                error_message=repo["error_message"],
            )
            for repo in repos
        ]
    except Exception as e:
        logger.exception("Failed to list repositories")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list repositories: {str(e)}",
        ) from e


@router.delete("/{repo_id}")
async def delete_repo(
    repo_id: str,
    user_id: str = Depends(get_current_user),
) -> dict:
    """
    Delete a repository and all associated data.

    Args:
        repo_id: Repository identifier
        user_id: Authenticated user ID

    Returns:
        Success confirmation

    Raises:
        HTTPException: 404 if repo not found or user not authorized
    """
    from ..services.ingestion.storage import get_storage_manager

    storage = get_storage_manager()

    try:
        # Verify user owns this repo
        repo = await storage.get_repo(repo_id, user_id)
        if not repo:
            raise HTTPException(
                status_code=404,
                detail="Repository not found",
            )

        # Delete repo
        success = await storage.delete_repo(repo_id, user_id)

        if not success:
            raise HTTPException(
                status_code=404,
                detail="Repository not found",
            )

        return {"message": "Repository deleted successfully", "repo_id": repo_id}

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to delete repository %s", repo_id)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to delete repository: {str(e)}",
        ) from e


@router.get("/{repo_id}")
async def get_repo(
    repo_id: str,
    user_id: str = Depends(get_current_user),
) -> RepoResponse:
    """
    Get repository details.

    Args:
        repo_id: Repository identifier
        user_id: Authenticated user ID

    Returns:
        RepoResponse with repository metadata

    Raises:
        HTTPException: 404 if repo not found
    """
    from ..services.ingestion.storage import get_storage_manager

    storage = get_storage_manager()

    try:
        repo = await storage.get_repo(repo_id, user_id)
        if not repo:
            raise HTTPException(
                status_code=404,
                detail="Repository not found",
            )

        return RepoResponse(
            repo_id=repo["repo_id"],
            status=repo["status"],
            github_url=repo["github_url"],
            file_count=repo["file_count"],
            chunk_count=repo["chunk_count"],
            error_message=repo["error_message"],
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to retrieve repository %s", repo_id)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve repository: {str(e)}",
        ) from e
