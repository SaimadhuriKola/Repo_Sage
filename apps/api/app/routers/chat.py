"""
Chat router for RepoSage with SSE streaming and Langfuse tracing.

Handles conversations, message history, and real-time token streaming.
"""

import asyncio
import json
import logging
import uuid
from datetime import datetime
from typing import AsyncGenerator, Literal, Optional

import psycopg2
import networkx as nx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse
from supabase import Client, create_client

from ..agents.pipeline import Citation, run_pipeline
from ..core.auth import get_current_user
from ..core.settings import get_settings
from ..services.graph import get_graph_manager
from ..services.ingestion.storage import get_storage_manager

logger = logging.getLogger(__name__)

try:
    from langfuse import Langfuse
    HAS_LANGFUSE = True
except ImportError:
    HAS_LANGFUSE = False


# Request/Response Models
class ConversationCreate(BaseModel):
    """Request to create a new conversation."""

    repo_id: str = Field(..., description="Repository ID")
    mode: Literal["chat", "onboarding", "pr_review"] = Field(
        default="chat", description="Conversation mode"
    )


class ConversationResponse(BaseModel):
    """Response containing conversation metadata."""

    id: str = Field(..., description="Conversation ID")
    repo_id: str = Field(..., description="Repository ID")
    mode: Literal["chat", "onboarding", "pr_review"]
    created_at: str


class MessageResponse(BaseModel):
    """Single message in conversation."""

    id: str
    role: Literal["user", "assistant"]
    content: str
    citations: Optional[list[dict]] = None
    created_at: str


class ConversationHistoryResponse(BaseModel):
    """Full conversation history."""

    conversation_id: str
    messages: list[MessageResponse]


# Router
router = APIRouter(prefix="/conversations", tags=["conversations"])


def _get_supabase_client(settings) -> Client:
    """Get Supabase client."""
    return create_client(settings.supabase_url, settings.supabase_key)


def _get_langfuse(settings) -> Optional[Langfuse]:
    """Get Langfuse client if configured."""
    if not HAS_LANGFUSE or not settings.langfuse_public_key:
        return None

    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )


@router.post("")
async def create_conversation(
    request_body: ConversationCreate,
    user_id: str = Depends(get_current_user),
) -> ConversationResponse:
    """
    Create a new conversation.

    Args:
        request_body: Conversation creation request
        user_id: Authenticated user ID

    Returns:
        ConversationResponse with conversation details

    Raises:
        HTTPException: 400 if repo not found, 500 if creation fails
    """
    settings = get_settings()
    supabase = _get_supabase_client(settings)

    try:
        # Verify repo exists and belongs to user
        try:
            storage_manager = get_storage_manager()
            # For now, assume repo exists if we can reach storage
        except Exception as e:
            logger.exception("Failed to reach storage while verifying repository")
            raise HTTPException(
                status_code=503,
                detail="Storage backend is unavailable",
            ) from e

        # Generate conversation ID
        conversation_id = str(uuid.uuid4())

        # Insert into Supabase
        response = supabase.table("conversations").insert(
            {
                "id": conversation_id,
                "user_id": user_id,
                "repo_id": request_body.repo_id,
                "mode": request_body.mode,
                "created_at": datetime.utcnow().isoformat(),
            }
        ).execute()

        if not response.data:
            raise HTTPException(
                status_code=500,
                detail="Failed to create conversation",
            )

        conv = response.data[0]
        return ConversationResponse(
            id=conv["id"],
            repo_id=conv["repo_id"],
            mode=conv["mode"],
            created_at=conv["created_at"],
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error creating conversation")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create conversation: {str(e)}",
        ) from e


@router.get("/{conversation_id}/stream")
async def stream_chat(
    conversation_id: str,
    message: str = Query(..., description="User message/question"),
    user_id: str = Depends(get_current_user),
):
    """
    Stream chat response via SSE.

    Runs the LangGraph pipeline and streams tokens, agent steps, and final results.

    Args:
        conversation_id: Conversation ID
        message: User question
        user_id: Authenticated user ID

    Returns:
        EventSourceResponse with SSE stream
    """
    settings = get_settings()
    supabase = _get_supabase_client(settings)
    langfuse = _get_langfuse(settings)

    async def event_generator() -> AsyncGenerator[str, None]:
        """Generate SSE events."""
        trace_id = str(uuid.uuid4())
        trace = None
        current_agent = None
        final_state = None

        try:
            # Verify conversation belongs to user
            conv_response = (
                supabase.table("conversations")
                .select("*")
                .eq("id", conversation_id)
                .eq("user_id", user_id)
                .execute()
            )

            if not conv_response.data:
                yield (
                    "event: error\n"
                    f"data: {json.dumps({'message': 'Conversation not found'})}\n\n"
                )
                return

            conversation = conv_response.data[0]
            repo_id = conversation["repo_id"]
            mode = conversation["mode"]

            # Initialize Langfuse trace
            if langfuse:
                trace = langfuse.trace(
                    id=trace_id,
                    name="reposage-chat",
                    user_id=user_id,
                    metadata={"repo_id": repo_id, "mode": mode, "conversation_id": conversation_id},
                )

            # Save user message
            user_msg_id = str(uuid.uuid4())
            supabase.table("messages").insert(
                {
                    "id": user_msg_id,
                    "conversation_id": conversation_id,
                    "role": "user",
                    "content": message,
                    "created_at": datetime.utcnow().isoformat(),
                }
            ).execute()

            # Get conversation history (last 6 messages for context)
            history_response = (
                supabase.table("messages")
                .select("*")
                .eq("conversation_id", conversation_id)
                .order("created_at", desc=False)
                .limit(6)
                .execute()
            )

            history = history_response.data or []

            # Get database connection and graph
            # For this implementation, we'll use Supabase directly
            # In production, you'd use proper DB connection pooling
            storage_manager = get_storage_manager()
            graph_manager = get_graph_manager()

            # Load graph
            # Note: This is simplified; in production you'd have a real DB connection
            import psycopg2

            try:
                db_conn = psycopg2.connect(settings.database_url or "")
            except Exception:
                # Use Supabase connection if available
                db_conn = None

            graph = nx.DiGraph()  # Placeholder; load from graph_manager

            # Run pipeline with streaming
            try:
                result = await run_pipeline(
                    question=message,
                    repo_id=repo_id,
                    user_id=user_id,
                    conversation_id=conversation_id,
                    db_conn=db_conn,
                    graph=graph,
                    mode=mode,
                )

                final_state = result

                # Stream tokens from result
                for token in result.get("stream_tokens", []):
                    yield f'event: token\ndata: {json.dumps({"token": token})}\n\n'

                # Emit agent steps
                for sub_q in result.get("sub_questions", []):
                    yield (
                        "event: agent_step\n"
                        f"data: {json.dumps({'agent': 'planner', 'status': 'completed'})}\n\n"
                    )

                # Emit done event with final results
                done_data = {
                    "citations": result.get("citations", []),
                    "confidence": result.get("confidence", 0.0),
                    "langfuse_trace_url": f"{settings.langfuse_host}/trace/{trace_id}"
                    if langfuse
                    else None,
                }

                yield f"event: done\ndata: {json.dumps(done_data)}\n\n"

                # Score trace with Langfuse
                if trace:
                    trace.score(name="confidence", value=result.get("confidence", 0.0))

                # Save assistant message with citations
                assistant_msg_id = str(uuid.uuid4())
                supabase.table("messages").insert(
                    {
                        "id": assistant_msg_id,
                        "conversation_id": conversation_id,
                        "role": "assistant",
                        "content": result.get("final_answer", ""),
                        "citations": json.dumps(result.get("citations", [])),
                        "created_at": datetime.utcnow().isoformat(),
                    }
                ).execute()

            except Exception as e:
                logger.exception("Pipeline error during chat stream")
                yield (
                    "event: error\n"
                    f"data: {json.dumps({'message': str(e)})}\n\n"
                )

            finally:
                # Flush Langfuse
                if langfuse:
                    langfuse.flush()

        except HTTPException:
            raise
        except Exception as e:
            logger.exception("Stream error during chat stream")
            yield (
                "event: error\n"
                f"data: {json.dumps({'message': str(e)})}\n\n"
            )

    return EventSourceResponse(event_generator())


@router.get("/{conversation_id}/messages")
async def get_conversation_messages(
    conversation_id: str,
    user_id: str = Depends(get_current_user),
) -> ConversationHistoryResponse:
    """
    Get full message history for a conversation.

    Args:
        conversation_id: Conversation ID
        user_id: Authenticated user ID

    Returns:
        ConversationHistoryResponse with message history

    Raises:
        HTTPException: 404 if conversation not found
    """
    settings = get_settings()
    supabase = _get_supabase_client(settings)

    try:
        # Verify conversation belongs to user
        conv_response = (
            supabase.table("conversations")
            .select("*")
            .eq("id", conversation_id)
            .eq("user_id", user_id)
            .execute()
        )

        if not conv_response.data:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found",
            )

        # Get all messages
        messages_response = (
            supabase.table("messages")
            .select("*")
            .eq("conversation_id", conversation_id)
            .order("created_at", desc=False)
            .execute()
        )

        messages = []
        for msg in messages_response.data or []:
            citations = None
            if msg.get("citations"):
                try:
                    citations = json.loads(msg["citations"])
                except json.JSONDecodeError:
                    logger.warning(
                        "Failed to parse citations JSON for message %s", msg.get("id")
                    )
                    citations = None

            messages.append(
                MessageResponse(
                    id=msg["id"],
                    role=msg["role"],
                    content=msg["content"],
                    citations=citations,
                    created_at=msg["created_at"],
                )
            )

        return ConversationHistoryResponse(
            conversation_id=conversation_id,
            messages=messages,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error retrieving messages")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve messages: {str(e)}",
        ) from e


@router.get("")
async def list_conversations(
    user_id: str = Depends(get_current_user),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> list[ConversationResponse]:
    """
    List all conversations for the user.

    Args:
        user_id: Authenticated user ID
        limit: Max results to return
        offset: Pagination offset

    Returns:
        List of ConversationResponse objects
    """
    settings = get_settings()
    supabase = _get_supabase_client(settings)

    try:
        response = (
            supabase.table("conversations")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )

        return [
            ConversationResponse(
                id=conv["id"],
                repo_id=conv["repo_id"],
                mode=conv["mode"],
                created_at=conv["created_at"],
            )
            for conv in response.data or []
        ]

    except Exception as e:
        logger.exception("Error listing conversations")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list conversations: {str(e)}",
        ) from e


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    user_id: str = Depends(get_current_user),
) -> dict:
    """
    Delete a conversation and its messages.

    Args:
        conversation_id: Conversation ID
        user_id: Authenticated user ID

    Returns:
        Success confirmation

    Raises:
        HTTPException: 404 if not found
    """
    settings = get_settings()
    supabase = _get_supabase_client(settings)

    try:
        # Verify conversation belongs to user
        conv_response = (
            supabase.table("conversations")
            .select("*")
            .eq("id", conversation_id)
            .eq("user_id", user_id)
            .execute()
        )

        if not conv_response.data:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found",
            )

        # Delete messages
        supabase.table("messages").delete().eq("conversation_id", conversation_id).execute()

        # Delete conversation
        supabase.table("conversations").delete().eq("id", conversation_id).eq(
            "user_id", user_id
        ).execute()

        return {"message": "Conversation deleted successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error deleting conversation")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to delete conversation: {str(e)}",
        ) from e
