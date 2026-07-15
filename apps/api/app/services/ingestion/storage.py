"""
Storage module for RepoSage using Supabase pgvector.

Stores code chunks, embeddings, and import graphs in PostgreSQL.
"""

import logging
from typing import Any, Optional

import psycopg2
from psycopg2.extras import execute_values
from psycopg2.pool import SimpleConnectionPool

from .ast_chunker import Chunk, ImportEdge

logger = logging.getLogger(__name__)


class StorageManager:
    """Manager for database operations."""

    def __init__(self, connection_pool: Optional[SimpleConnectionPool] = None):
        """
        Initialize storage manager.

        Args:
            connection_pool: Optional psycopg2 connection pool
        """
        self.connection_pool = connection_pool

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

        # Get connection from pool or create direct connection
        if self.connection_pool:
            conn = self.connection_pool.getconn()
        else:
            raise RuntimeError("No database connection pool configured")

        try:
            cur = conn.cursor()

            # Prepare batch data
            batch_size = 500
            total_stored = 0

            for batch_start in range(0, len(chunk_embeddings), batch_size):
                batch_end = min(batch_start + batch_size, len(chunk_embeddings))
                batch = chunk_embeddings[batch_start:batch_end]

                # Prepare values for upsert
                values = []
                for chunk, embedding in batch:
                    values.append(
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
                    )

                # Execute batch upsert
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

                execute_values(cur, sql, values)
                total_stored += cur.rowcount

            conn.commit()
            return total_stored

        except Exception as e:
            conn.rollback()
            logger.exception("Failed to store chunks")
            raise RuntimeError(f"Failed to store chunks: {str(e)}") from e

        finally:
            if self.connection_pool:
                self.connection_pool.putconn(conn)
            else:
                conn.close()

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

        if self.connection_pool:
            conn = self.connection_pool.getconn()
        else:
            raise RuntimeError("No database connection pool configured")

        try:
            cur = conn.cursor()

            # Prepare batch data
            batch_size = 500
            total_stored = 0

            for batch_start in range(0, len(edges), batch_size):
                batch_end = min(batch_start + batch_size, len(edges))
                batch = edges[batch_start:batch_end]

                # Prepare values for upsert
                values = []
                for edge in batch:
                    values.append(
                        (
                            repo_id,
                            user_id,
                            edge.source_file,
                            edge.target_file,
                            edge.edge_type,
                        )
                    )

                # Execute batch upsert
                sql = """
                    INSERT INTO graph_edges (
                        repo_id, user_id, source_file, target_file, edge_type
                    ) VALUES %s
                    ON CONFLICT (repo_id, source_file, target_file)
                    DO UPDATE SET
                        edge_type = EXCLUDED.edge_type,
                        updated_at = NOW()
                """

                execute_values(cur, sql, values)
                total_stored += cur.rowcount

            conn.commit()
            return total_stored

        except Exception as e:
            conn.rollback()
            logger.exception("Failed to store graph edges")
            raise RuntimeError(f"Failed to store graph edges: {str(e)}") from e

        finally:
            if self.connection_pool:
                self.connection_pool.putconn(conn)
            else:
                conn.close()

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
        if self.connection_pool:
            conn = self.connection_pool.getconn()
        else:
            raise RuntimeError("No database connection pool configured")

        try:
            cur = conn.cursor()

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

            cur.execute(sql, params)
            conn.commit()

            return cur.rowcount > 0

        except Exception as e:
            conn.rollback()
            logger.exception("Failed to update repo status")
            raise RuntimeError(f"Failed to update repo status: {str(e)}") from e

        finally:
            if self.connection_pool:
                self.connection_pool.putconn(conn)
            else:
                conn.close()

    async def get_repo(self, repo_id: str, user_id: str) -> Optional[dict]:
        """
        Get repository metadata.

        Args:
            repo_id: Repository identifier
            user_id: User identifier

        Returns:
            Repository dict or None if not found
        """
        if self.connection_pool:
            conn = self.connection_pool.getconn()
        else:
            raise RuntimeError("No database connection pool configured")

        try:
            cur = conn.cursor()

            sql = """
                SELECT repo_id, user_id, github_url, status, file_count, chunk_count,
                       created_at, updated_at, error_message
                FROM repos
                WHERE repo_id = %s AND user_id = %s
            """

            cur.execute(sql, (repo_id, user_id))
            row = cur.fetchone()

            if row:
                return {
                    "repo_id": row[0],
                    "user_id": row[1],
                    "github_url": row[2],
                    "status": row[3],
                    "file_count": row[4],
                    "chunk_count": row[5],
                    "created_at": row[6],
                    "updated_at": row[7],
                    "error_message": row[8],
                }

            return None

        finally:
            if self.connection_pool:
                self.connection_pool.putconn(conn)
            else:
                conn.close()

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
        if self.connection_pool:
            conn = self.connection_pool.getconn()
        else:
            raise RuntimeError("No database connection pool configured")

        try:
            cur = conn.cursor()

            sql = """
                SELECT repo_id, user_id, github_url, status, file_count, chunk_count,
                       created_at, updated_at, error_message
                FROM repos
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT %s OFFSET %s
            """

            cur.execute(sql, (user_id, limit, offset))
            rows = cur.fetchall()

            result = []
            for row in rows:
                result.append(
                    {
                        "repo_id": row[0],
                        "user_id": row[1],
                        "github_url": row[2],
                        "status": row[3],
                        "file_count": row[4],
                        "chunk_count": row[5],
                        "created_at": row[6],
                        "updated_at": row[7],
                        "error_message": row[8],
                    }
                )

            return result

        finally:
            if self.connection_pool:
                self.connection_pool.putconn(conn)
            else:
                conn.close()

    async def delete_repo(self, repo_id: str, user_id: str) -> bool:
        """
        Delete repository and all associated data.

        Args:
            repo_id: Repository identifier
            user_id: User identifier

        Returns:
            True if deleted successfully
        """
        if self.connection_pool:
            conn = self.connection_pool.getconn()
        else:
            raise RuntimeError("No database connection pool configured")

        try:
            cur = conn.cursor()

            # Delete in order: chunks, graph_edges, repos
            cur.execute("DELETE FROM chunks WHERE repo_id = %s AND user_id = %s", (repo_id, user_id))
            cur.execute("DELETE FROM graph_edges WHERE repo_id = %s AND user_id = %s", (repo_id, user_id))
            cur.execute("DELETE FROM repos WHERE repo_id = %s AND user_id = %s", (repo_id, user_id))

            conn.commit()
            return cur.rowcount > 0

        except Exception as e:
            conn.rollback()
            logger.exception("Failed to delete repository")
            raise RuntimeError(f"Failed to delete repository: {str(e)}") from e

        finally:
            if self.connection_pool:
                self.connection_pool.putconn(conn)
            else:
                conn.close()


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
