"""
Storage module for RepoSage using Supabase pgvector.

Stores code chunks, embeddings, and import graphs in PostgreSQL.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Optional

from psycopg2.extras import execute_values
from psycopg2.pool import SimpleConnectionPool

from .ast_chunker import Chunk, ImportEdge

# Column order returned by repo SELECT statements, used to map rows to dicts.
_REPO_COLUMNS = (
    "repo_id",
    "user_id",
    "github_url",
    "status",
    "file_count",
    "chunk_count",
    "created_at",
    "updated_at",
    "error_message",
)


def _row_to_repo_dict(row: tuple) -> dict:
    """Map a repo SELECT row to a dict keyed by ``_REPO_COLUMNS``."""
    return dict(zip(_REPO_COLUMNS, row, strict=True))


def _execute_in_batches(
    cur,
    sql: str,
    values: list[tuple],
    batch_size: int = 500,
) -> int:
    """Run ``execute_values`` over ``values`` in batches, returning rows affected."""
    total_stored = 0
    for batch_start in range(0, len(values), batch_size):
        batch = values[batch_start : batch_start + batch_size]
        execute_values(cur, sql, batch)
        total_stored += cur.rowcount
    return total_stored


class StorageManager:
    """Manager for database operations."""

    def __init__(self, connection_pool: Optional[SimpleConnectionPool] = None):
        """
        Initialize storage manager.

        Args:
            connection_pool: Optional psycopg2 connection pool
        """
        self.connection_pool = connection_pool

    @contextmanager
    def _cursor(
        self,
        *,
        commit: bool = False,
        error_prefix: Optional[str] = None,
    ) -> Iterator[Any]:
        """
        Acquire a cursor from the connection pool and manage its lifecycle.

        Handles connection checkout/return, optional commit on success, and
        rollback + error wrapping on failure.

        Args:
            commit: Commit the transaction when the block completes successfully.
            error_prefix: When set, wrap unexpected errors as
                ``RuntimeError(f"{error_prefix}: ...")``.
        """
        if not self.connection_pool:
            raise RuntimeError("No database connection pool configured")

        conn = self.connection_pool.getconn()
        try:
            cur = conn.cursor()
            yield cur
            if commit:
                conn.commit()
        except Exception as e:
            if commit:
                conn.rollback()
            if error_prefix is not None:
                raise RuntimeError(f"{error_prefix}: {str(e)}") from e
            raise
        finally:
            self.connection_pool.putconn(conn)

    async def store_chunks(
        self,
        repo_id: str,
        user_id: str,
        chunk_embeddings: list[tuple[Chunk, list[float]]],
    ) -> int:
        """
        Store code chunks and embeddings in Supabase pgvector.

        Batch upserts using psycopg2 execute_values with batch size 500.

        Args:
            repo_id: Repository identifier
            user_id: User identifier
            chunk_embeddings: List of (chunk, embedding_vector) tuples

        Returns:
            Number of chunks stored
        """
        if not chunk_embeddings:
            return 0

        values = [
            (
                repo_id,
                user_id,
                chunk.file_path,
                chunk.language,
                chunk.start_line,
                chunk.end_line,
                chunk.symbol_name,
                chunk.chunk_type,
                chunk.content,
                embedding,
            )
            for chunk, embedding in chunk_embeddings
        ]

        sql = """
            INSERT INTO chunks (
                repo_id, user_id, file_path, language,
                start_line, end_line, symbol_name,
                chunk_type, content, embedding
            ) VALUES %s
            ON CONFLICT (repo_id, file_path, start_line, end_line)
            DO UPDATE SET
                content = EXCLUDED.content,
                embedding = EXCLUDED.embedding,
                updated_at = NOW()
        """

        with self._cursor(commit=True, error_prefix="Failed to store chunks") as cur:
            return _execute_in_batches(cur, sql, values)

    async def store_graph_edges(
        self,
        repo_id: str,
        user_id: str,
        edges: list[ImportEdge],
    ) -> int:
        """
        Store import graph edges in Supabase.

        Batch upserts using psycopg2 execute_values with batch size 500.

        Args:
            repo_id: Repository identifier
            user_id: User identifier
            edges: List of ImportEdge objects

        Returns:
            Number of edges stored
        """
        if not edges:
            return 0

        values = [
            (
                repo_id,
                user_id,
                edge.source_file,
                edge.target_file,
                edge.edge_type,
            )
            for edge in edges
        ]

        sql = """
            INSERT INTO graph_edges (
                repo_id, user_id, source_file, target_file, edge_type
            ) VALUES %s
            ON CONFLICT (repo_id, source_file, target_file)
            DO UPDATE SET
                edge_type = EXCLUDED.edge_type,
                updated_at = NOW()
        """

        with self._cursor(commit=True, error_prefix="Failed to store graph edges") as cur:
            return _execute_in_batches(cur, sql, values)

    async def update_repo_status(
        self,
        repo_id: str,
        status: str,
        file_count: Optional[int] = None,
        chunk_count: Optional[int] = None,
        error_message: Optional[str] = None,
    ) -> bool:
        """
        Update repository ingestion status.

        Args:
            repo_id: Repository identifier
            status: New status (queued, cloning, parsing, embedding, storing, ready, error)
            file_count: Number of files ingested
            chunk_count: Number of chunks created
            error_message: Error message if status is error

        Returns:
            True if update succeeded
        """
        # Build update statement
        updates = ["status = %s", "updated_at = NOW()"]
        params = [status]

        if file_count is not None:
            updates.append("file_count = %s")
            params.append(file_count)

        if chunk_count is not None:
            updates.append("chunk_count = %s")
            params.append(chunk_count)

        if error_message is not None:
            updates.append("error_message = %s")
            params.append(error_message)

        params.append(repo_id)

        sql = f"""
            UPDATE repos
            SET {', '.join(updates)}
            WHERE repo_id = %s
        """

        with self._cursor(commit=True, error_prefix="Failed to update repo status") as cur:
            cur.execute(sql, params)
            return cur.rowcount > 0

    async def get_repo(self, repo_id: str, user_id: str) -> Optional[dict]:
        """
        Get repository metadata.

        Args:
            repo_id: Repository identifier
            user_id: User identifier

        Returns:
            Repository dict or None if not found
        """
        sql = """
            SELECT repo_id, user_id, github_url, status, file_count, chunk_count,
                   created_at, updated_at, error_message
            FROM repos
            WHERE repo_id = %s AND user_id = %s
        """

        with self._cursor() as cur:
            cur.execute(sql, (repo_id, user_id))
            row = cur.fetchone()

        return _row_to_repo_dict(row) if row else None

    async def list_repos(self, user_id: str, limit: int = 50, offset: int = 0) -> list[dict]:
        """
        List user's repositories.

        Args:
            user_id: User identifier
            limit: Max results to return
            offset: Offset for pagination

        Returns:
            List of repository dicts
        """
        sql = """
            SELECT repo_id, user_id, github_url, status, file_count, chunk_count,
                   created_at, updated_at, error_message
            FROM repos
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
        """

        with self._cursor() as cur:
            cur.execute(sql, (user_id, limit, offset))
            rows = cur.fetchall()

        return [_row_to_repo_dict(row) for row in rows]

    async def delete_repo(self, repo_id: str, user_id: str) -> bool:
        """
        Delete repository and all associated data.

        Args:
            repo_id: Repository identifier
            user_id: User identifier

        Returns:
            True if deleted successfully
        """
        with self._cursor(commit=True, error_prefix="Failed to delete repository") as cur:
            # Delete in order: chunks, graph_edges, repos
            cur.execute("DELETE FROM chunks WHERE repo_id = %s AND user_id = %s", (repo_id, user_id))
            cur.execute(
                "DELETE FROM graph_edges WHERE repo_id = %s AND user_id = %s",
                (repo_id, user_id),
            )
            cur.execute("DELETE FROM repos WHERE repo_id = %s AND user_id = %s", (repo_id, user_id))
            return cur.rowcount > 0


# Global storage manager instance
_storage_manager: Optional[StorageManager] = None


def get_storage_manager() -> StorageManager:
    """Get or create global storage manager."""
    global _storage_manager
    if _storage_manager is None:
        _storage_manager = StorageManager()
    return _storage_manager


def set_storage_manager(manager: StorageManager):
    """Set global storage manager."""
    global _storage_manager
    _storage_manager = manager
