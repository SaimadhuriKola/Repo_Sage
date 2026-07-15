"""
LangGraph multi-agent pipeline for RepoSage.

Orchestrates 5 agents (Planner → Retriever → CodeWalker → Synthesizer → Critic)
to produce citation-grounded answers with optional looping for refinement.
"""

import json
import logging
import re
from typing import Any, Literal, Optional, TypedDict

import networkx as nx
import psycopg2
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel, Field

from ..services.retrieval import RetrievedChunk, retrieve_and_rerank

logger = logging.getLogger(__name__)


class Citation(BaseModel):
    """Citation linking answer text to source code."""

    chunk_id: str = Field(..., description="ID of cited chunk")
    file_path: str = Field(..., description="Relative file path")
    start_line: int = Field(..., description="Start line of citation")
    end_line: int = Field(..., description="End line of citation")
    quote: str = Field(..., description="Quoted text from chunk")


class PipelineState(TypedDict):
    """State for the LangGraph pipeline."""

    # Context
    repo_id: str
    user_id: str
    conversation_id: str
    mode: Literal["chat", "onboarding", "pr_review"]
    original_question: str

    # Processing
    sub_questions: list[str]
    retrieved_chunks: list[RetrievedChunk]
    walked_symbols: list[str]
    draft_answer: str
    final_answer: str
    citations: list[Citation]
    confidence: float
    reflection_notes: str
    stream_tokens: list[str]
    error: Optional[str]
    iteration_count: int


def _extract_citations_from_text(text: str, chunks: list[RetrievedChunk]) -> list[Citation]:
    """
    Extract citation markers from text and map to chunks.

    Looks for patterns like [path/to/file.py:42-58].

    Args:
        text: Text with embedded citations
        chunks: Available chunks for mapping

    Returns:
        List of Citation objects
    """
    citations = []
    citation_pattern = r"\[([\w\-./]+\.[\w]+):(\d+)-(\d+)\]"

    for match in re.finditer(citation_pattern, text):
        file_path = match.group(1)
        start_line = int(match.group(2))
        end_line = int(match.group(3))

        # Find matching chunk
        for chunk in chunks:
            if (
                chunk.file_path == file_path
                and chunk.start_line <= start_line
                and chunk.end_line >= end_line
            ):
                citation = Citation(
                    chunk_id=chunk.chunk_id,
                    file_path=file_path,
                    start_line=start_line,
                    end_line=end_line,
                    quote=chunk.content[
                        max(0, (start_line - chunk.start_line) * 40) : (
                            end_line - chunk.start_line
                        )
                        * 40
                    ],
                )
                citations.append(citation)
                break

    return citations


def _format_chunks_for_context(chunks: list[RetrievedChunk]) -> str:
    """
    Format retrieved chunks for inclusion in agent prompts.

    Args:
        chunks: Retrieved code chunks

    Returns:
        Formatted string with chunk content and references
    """
    formatted = "## Code Snippets\n\n"

    for i, chunk in enumerate(chunks, 1):
        formatted += f"### Snippet {i}: {chunk.file_path}:{chunk.start_line}-{chunk.end_line}\n"
        formatted += f"Language: {chunk.language}\n"
        if chunk.symbol_name:
            formatted += f"Symbol: {chunk.symbol_name}\n"
        formatted += f"Importance: {chunk.importance:.2f}\n"
        formatted += f"```{chunk.language}\n{chunk.content}\n```\n\n"

    return formatted


async def planner_node(state: PipelineState, client: ChatGroq) -> dict:
    """
    Decompose user question into focused sub-questions.

    Args:
        state: Current pipeline state
        client: Groq chat client

    Returns:
        State update with sub_questions
    """
    question = state["original_question"]

    # Simple question heuristic: < 10 words and no 'how'/'why'/'explain'
    words = question.split()
    if len(words) < 10 and not any(word in question.lower() for word in ["how", "why", "explain"]):
        return {"sub_questions": [question]}

    system_prompt = """You are an expert code analyst. Given a user question about a codebase, decompose it into 2-4 focused sub-questions that together fully answer it.

Return ONLY a JSON object with this exact format:
{"sub_questions": ["question 1", "question 2", ...]}"""

    try:
        response = await client.ainvoke(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Question: {question}"},
            ]
        )

        # Parse JSON from response
        response_text = response.content
        json_match = re.search(r"\{.*\}", response_text, re.DOTALL)

        if json_match:
            parsed = json.loads(json_match.group())
            sub_questions = parsed.get("sub_questions", [question])
        else:
            sub_questions = [question]

        return {
            "sub_questions": sub_questions,
            "iteration_count": 0,
        }

    except Exception as e:
        logger.exception("Planner error")
        return {
            "sub_questions": [question],
            "error": f"Planner error: {str(e)}",
            "iteration_count": 0,
        }


async def retriever_node(
    state: PipelineState,
    db_conn: psycopg2.extensions.connection,
    graph: nx.DiGraph,
) -> dict:
    """
    Retrieve relevant code chunks for sub-questions.

    Args:
        state: Current pipeline state
        db_conn: Database connection
        graph: Import/call graph

    Returns:
        State update with retrieved chunks
    """
    all_chunks: dict[str, RetrievedChunk] = {}

    try:
        for sub_question in state["sub_questions"]:
            try:
                chunks = await retrieve_and_rerank(
                    query=sub_question,
                    repo_id=state["repo_id"],
                    user_id=state["user_id"],
                    db_conn=db_conn,
                    graph=graph,
                    top_k=12,
                )

                # Add to deduplication dict (by chunk_id)
                for chunk in chunks:
                    if chunk.chunk_id not in all_chunks:
                        all_chunks[chunk.chunk_id] = chunk

            except Exception:
                logger.exception("Error retrieving for sub-question: %s", sub_question)
                continue

        # Convert back to list and take top 12
        retrieved_chunks = sorted(
            all_chunks.values(),
            key=lambda x: x.retrieval_score,
            reverse=True,
        )[:12]

        return {
            "retrieved_chunks": retrieved_chunks,
            "walked_symbols": [],
        }

    except Exception as e:
        logger.exception("Retriever error")
        return {
            "error": f"Retriever error: {str(e)}",
            "retrieved_chunks": [],
            "walked_symbols": [],
        }


async def code_walker_node(
    state: PipelineState,
    db_conn: psycopg2.extensions.connection,
) -> dict:
    """
    Follow symbol references to retrieve additional related chunks.

    Args:
        state: Current pipeline state
        db_conn: Database connection

    Returns:
        State update with additional chunks
    """
    if not state["retrieved_chunks"]:
        return {"walked_symbols": state.get("walked_symbols", [])}

    walked_symbols = set(state.get("walked_symbols", []))
    additional_chunks: dict[str, RetrievedChunk] = {}

    try:
        # Extract potential symbol references from chunk content
        symbol_pattern = r"\b([A-Z][a-zA-Z0-9_]*(?:\.[a-zA-Z0-9_]+)*)\b"

        for chunk in state["retrieved_chunks"]:
            matches = re.findall(symbol_pattern, chunk.content)
            for symbol in matches:
                if symbol not in walked_symbols and len(additional_chunks) < 5:
                    walked_symbols.add(symbol)

                    # Try BM25 search for this symbol
                    try:
                        from ..services.retrieval import HybridRetriever

                        retriever = HybridRetriever(
                            state["repo_id"],
                            state["user_id"],
                            db_conn,
                        )
                        await retriever.build_bm25_index()

                        # BM25 search for symbol
                        bm25_results = retriever.bm25_search(symbol, top_k=3)

                        for chunk_id, _ in bm25_results:
                            if chunk_id not in {c.chunk_id for c in state["retrieved_chunks"]}:
                                # Fetch full chunk
                                cur = db_conn.cursor()
                                cur.execute(
                                    """
                                    SELECT id, file_path, start_line, end_line,
                                           symbol_name, content, language, importance
                                    FROM chunks
                                    WHERE id = %s
                                    """,
                                    (chunk_id,),
                                )
                                row = cur.fetchone()
                                cur.close()

                                if row:
                                    chunk = RetrievedChunk(
                                        chunk_id=str(row[0]),
                                        file_path=row[1],
                                        start_line=row[2],
                                        end_line=row[3],
                                        symbol_name=row[4],
                                        content=row[5],
                                        language=row[6],
                                        importance=row[7],
                                        retrieval_score=0.5,  # Lower score for indirect matches
                                    )
                                    additional_chunks[chunk_id] = chunk

                    except Exception:
                        logger.exception("Error walking symbol %s", symbol)
                        continue

        # Merge additional chunks with retrieved chunks
        all_chunks = {c.chunk_id: c for c in state["retrieved_chunks"]}
        all_chunks.update(additional_chunks)

        updated_chunks = sorted(
            all_chunks.values(),
            key=lambda x: x.retrieval_score,
            reverse=True,
        )[:17]  # Keep retrieved (12) + walked (5)

        return {
            "retrieved_chunks": updated_chunks,
            "walked_symbols": list(walked_symbols),
        }

    except Exception as e:
        logger.exception("CodeWalker error")
        return {
            "walked_symbols": list(walked_symbols),
            "error": f"CodeWalker error: {str(e)}",
        }


async def synthesizer_node(state: PipelineState, client: ChatGroq) -> dict:
    """
    Generate answer from retrieved chunks with streaming and citations.

    Args:
        state: Current pipeline state
        client: Groq chat client (with streaming enabled)

    Returns:
        State update with draft answer and stream tokens
    """
    if not state["retrieved_chunks"]:
        return {
            "draft_answer": "No relevant code snippets found to answer this question.",
            "final_answer": "No relevant code snippets found to answer this question.",
            "stream_tokens": [],
            "citations": [],
            "iteration_count": state.get("iteration_count", 0) + 1,
        }

    try:
        # Build system prompt based on mode
        chunks_context = _format_chunks_for_context(state["retrieved_chunks"])

        mode_instructions = {
            "chat": "Provide a direct, concise answer with inline citations [file.py:start-end].",
            "onboarding": "Create a structured 8-step walkthrough for a new engineer. Each step should reference a specific file and line range.",
            "pr_review": "Provide a structured review with sections: Summary, Risk Level (HIGH/MEDIUM/LOW), Issues with severity, and Suggestions.",
        }

        mode_text = mode_instructions.get(state["mode"], mode_instructions["chat"])

        reflection_context = (
            f"\n\nPrevious feedback:\n{state.get('reflection_notes', '')}"
            if state.get("reflection_notes")
            else ""
        )

        system_prompt = f"""You are a senior engineer explaining a codebase. Answer the question using ONLY the provided code snippets.

For EVERY claim you make, add an inline citation [file.py:start-end] immediately after the claim.
Format citations EXACTLY as [path/to/file.py:42-58] where 42 is the start line and 58 is the end line.

Mode: {state["mode"]}
{mode_text}

{reflection_context}

Provide a thorough but concise answer. Use markdown for structure."""

        user_prompt = f"""Question: {state["original_question"]}

{chunks_context}

Provide your answer with inline citations."""

        # Stream response
        stream_tokens = []
        full_response = ""

        async for chunk in await client.astream(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        ):
            token = chunk.content
            stream_tokens.append(token)
            full_response += token

        # Extract citations from response
        citations = _extract_citations_from_text(full_response, state["retrieved_chunks"])

        return {
            "draft_answer": full_response,
            "stream_tokens": stream_tokens,
            "citations": citations,
            "iteration_count": state.get("iteration_count", 0) + 1,
        }

    except Exception as e:
        logger.exception("Synthesizer error")
        return {
            "draft_answer": f"Error generating answer: {str(e)}",
            "stream_tokens": [],
            "citations": [],
            "error": f"Synthesizer error: {str(e)}",
            "iteration_count": state.get("iteration_count", 0) + 1,
        }


async def critic_node(state: PipelineState, client: ChatGroq) -> dict:
    """
    Verify answer quality and citations.

    Args:
        state: Current pipeline state
        client: Groq chat client (fast, cheap model)

    Returns:
        State update with confidence and reflection notes
    """
    if not state["draft_answer"] or not state["retrieved_chunks"]:
        return {"confidence": 0.0, "reflection_notes": "No answer to critique"}

    try:
        chunks_context = _format_chunks_for_context(state["retrieved_chunks"])

        system_prompt = """You are a fact-checker for code explanations. Verify the answer quality:

1. Are all citations real? (Do the [file:line-range] markers point to actual chunks?)
2. Are there any unsupported claims (claims without citations)?
3. Rate overall confidence 0.0-1.0

Return ONLY a JSON object:
{"confidence": 0.85, "issues": ["issue 1", "issue 2"], "reflection_notes": "brief feedback"}"""

        user_prompt = f"""Answer to verify:
{state["draft_answer"]}

Available code snippets:
{chunks_context}

Verify and rate this answer."""

        response = await client.ainvoke(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )

        # Parse JSON response
        response_text = response.content
        json_match = re.search(r"\{.*\}", response_text, re.DOTALL)

        if json_match:
            parsed = json.loads(json_match.group())
            confidence = float(parsed.get("confidence", 0.5))
            reflection_notes = parsed.get("reflection_notes", "")
        else:
            confidence = 0.5
            reflection_notes = "Could not parse critic response"

        return {
            "confidence": confidence,
            "reflection_notes": reflection_notes,
        }

    except Exception as e:
        logger.exception("Critic error")
        return {
            "confidence": 0.5,
            "reflection_notes": f"Critic error: {str(e)}",
            "error": f"Critic error: {str(e)}",
        }


def _should_route_to_synthesizer(state: PipelineState) -> str:
    """Determine if we should loop back to synthesizer."""
    if state.get("confidence", 0.0) < 0.7 and state.get("iteration_count", 0) < 2:
        return "synthesizer"
    return "end"


def build_pipeline(
    db_conn: psycopg2.extensions.connection,
    graph: nx.DiGraph,
) -> Any:
    """
    Build and compile the LangGraph pipeline.

    Args:
        db_conn: Database connection
        graph: Import/call graph

    Returns:
        Compiled StateGraph ready for execution
    """
    # Initialize Groq client
    groq_client = ChatGroq(
        model_name="llama-3.3-70b-versatile",
        temperature=0.3,
    )

    groq_client_fast = ChatGroq(
        model_name="llama-3.1-8b-instant",
        temperature=0.2,
    )

    # Create workflow
    workflow = StateGraph(PipelineState)

    # Add nodes
    workflow.add_node(
        "planner",
        lambda state: planner_node(state, groq_client),
    )

    workflow.add_node(
        "retriever",
        lambda state: retriever_node(state, db_conn, graph),
    )

    workflow.add_node(
        "code_walker",
        lambda state: code_walker_node(state, db_conn),
    )

    workflow.add_node(
        "synthesizer",
        lambda state: synthesizer_node(state, groq_client),
    )

    workflow.add_node(
        "critic",
        lambda state: critic_node(state, groq_client_fast),
    )

    # Add edges
    workflow.add_edge("planner", "retriever")
    workflow.add_edge("retriever", "code_walker")
    workflow.add_edge("code_walker", "synthesizer")
    workflow.add_edge("synthesizer", "critic")

    # Add conditional edge from critic
    workflow.add_conditional_edges(
        "critic",
        _should_route_to_synthesizer,
        {
            "synthesizer": "synthesizer",
            "end": "END",
        },
    )

    # Set entry point
    workflow.set_entry_point("planner")

    # Compile with memory checkpointer
    checkpointer = MemorySaver()
    graph = workflow.compile(checkpointer=checkpointer)

    return graph


async def run_pipeline(
    question: str,
    repo_id: str,
    user_id: str,
    conversation_id: str,
    db_conn: psycopg2.extensions.connection,
    graph: nx.DiGraph,
    mode: Literal["chat", "onboarding", "pr_review"] = "chat",
) -> dict:
    """
    Execute the pipeline for a user question.

    Args:
        question: User question about the codebase
        repo_id: Repository identifier
        user_id: User identifier
        conversation_id: Unique conversation ID for checkpointing
        db_conn: Database connection
        graph: Import/call graph
        mode: Response mode (chat, onboarding, or pr_review)

    Returns:
        Dictionary with final_answer, citations, confidence, and stream_tokens
    """
    # Build pipeline
    compiled_graph = build_pipeline(db_conn, graph)

    # Initial state
    initial_state: PipelineState = {
        "repo_id": repo_id,
        "user_id": user_id,
        "conversation_id": conversation_id,
        "mode": mode,
        "original_question": question,
        "sub_questions": [],
        "retrieved_chunks": [],
        "walked_symbols": [],
        "draft_answer": "",
        "final_answer": "",
        "citations": [],
        "confidence": 0.0,
        "reflection_notes": "",
        "stream_tokens": [],
        "error": None,
        "iteration_count": 0,
    }

    # Execute pipeline
    try:
        final_state = await compiled_graph.ainvoke(
            initial_state,
            config={"configurable": {"thread_id": conversation_id}},
        )

        # Set final answer
        if final_state.get("draft_answer"):
            final_state["final_answer"] = final_state["draft_answer"]

        return {
            "final_answer": final_state.get("final_answer", ""),
            "citations": [c.dict() for c in final_state.get("citations", [])],
            "confidence": final_state.get("confidence", 0.0),
            "stream_tokens": final_state.get("stream_tokens", []),
            "sub_questions": final_state.get("sub_questions", []),
            "error": final_state.get("error"),
        }

    except Exception as e:
        logger.exception("Pipeline execution error")
        return {
            "final_answer": "",
            "citations": [],
            "confidence": 0.0,
            "stream_tokens": [],
            "sub_questions": [],
            "error": str(e),
        }
