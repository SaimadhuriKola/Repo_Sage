"""
Graph module for RepoSage.

Builds call/import graphs from stored edges, computes file importance
using Personalized PageRank, and enables graph-based retrieval expansion.
"""

import logging
from collections import deque
from typing import Optional

import networkx as nx
import psycopg2
from psycopg2.extras import execute_values

logger = logging.getLogger(__name__)


async def build_graph(
    repo_id: str,
    db_conn: psycopg2.extensions.connection,
) -> nx.DiGraph:
    """
    Build a directed graph from stored import edges.

    Loads all graph_edges for a repository and constructs a NetworkX
    DiGraph where nodes are file paths and edges represent imports/calls.

    Args:
        repo_id: Repository identifier
        db_conn: Database connection

    Returns:
        NetworkX directed graph with file paths as nodes

    Raises:
        RuntimeError: If database query fails
    """
    graph = nx.DiGraph()

    try:
        cur = db_conn.cursor()

        # Load all edges for this repository
        sql = """
            SELECT source_file, target_file, edge_type
            FROM graph_edges
            WHERE repo_id = %s
        """

        cur.execute(sql, (repo_id,))
        edges = cur.fetchall()

        # Add nodes and edges to graph
        for source, target, edge_type in edges:
            # Add nodes if they don't exist
            if source not in graph:
                graph.add_node(source)
            if target not in graph:
                graph.add_node(target)

            # Add edge with weight based on edge type
            # Weight preference: import > from_import > use > other
            weight_map = {
                "import": 1.0,
                "from_import": 0.9,
                "use": 0.8,
                "module": 0.7,
            }
            weight = weight_map.get(edge_type, 0.5)

            # If edge already exists, take the maximum weight
            if graph.has_edge(source, target):
                current_weight = graph[source][target].get("weight", 0.5)
                weight = max(weight, current_weight)

            graph.add_edge(source, target, weight=weight, edge_type=edge_type)

    except Exception as e:
        logger.exception("Failed to build graph for repo %s", repo_id)
        raise RuntimeError(f"Failed to build graph: {str(e)}") from e
    finally:
        cur.close()

    return graph


def compute_pagerank(
    graph: nx.DiGraph,
    alpha: float = 0.85,
    max_iter: int = 100,
) -> dict[str, float]:
    """
    Compute Personalized PageRank scores for all nodes in the graph.

    Uses NetworkX's pagerank algorithm with weights to determine
    node importance. Scores are normalized to [0, 1] range.

    Args:
        graph: NetworkX directed graph
        alpha: Damping factor (default 0.85)
        max_iter: Maximum iterations for convergence

    Returns:
        Dictionary mapping file paths to importance scores [0, 1]
    """
    if not graph or len(graph) == 0:
        return {}

    try:
        # Compute PageRank with weights
        scores = nx.pagerank(
            graph,
            alpha=alpha,
            max_iter=max_iter,
            weight="weight",
        )

        # Normalize to [0, 1] range
        if scores:
            min_score = min(scores.values())
            max_score = max(scores.values())
            score_range = max_score - min_score

            if score_range > 0:
                normalized_scores = {
                    node: (score - min_score) / score_range
                    for node, score in scores.items()
                }
            else:
                # All scores are equal, set to 0.5
                normalized_scores = {node: 0.5 for node in scores}

            return normalized_scores
        else:
            return {}

    except Exception:
        logger.exception("Error computing PageRank")
        return {}


async def update_chunk_importance(
    repo_id: str,
    pagerank_scores: dict[str, float],
    db_conn: psycopg2.extensions.connection,
) -> int:
    """
    Update chunk importance scores in the database.

    Batch updates the chunks table with precomputed importance scores
    from PageRank. Uses psycopg2 execute_values for efficiency.

    Args:
        repo_id: Repository identifier
        pagerank_scores: Dictionary mapping file paths to importance scores
        db_conn: Database connection

    Returns:
        Number of chunks updated

    Raises:
        RuntimeError: If database update fails
    """
    if not pagerank_scores:
        return 0

    try:
        cur = db_conn.cursor()

        # Prepare batch values for update
        # Format: (file_path, importance_score, repo_id)
        values = [
            (file_path, score, repo_id)
            for file_path, score in pagerank_scores.items()
        ]

        if not values:
            return 0

        # Use execute_values for batch update
        sql = """
            UPDATE chunks
            SET importance = v.score, updated_at = NOW()
            FROM (VALUES %s) AS v(file_path, score, repo_id)
            WHERE chunks.file_path = v.file_path
              AND chunks.repo_id = v.repo_id
        """

        execute_values(cur, sql, values)
        updated_count = cur.rowcount

        db_conn.commit()
        return updated_count

    except Exception as e:
        db_conn.rollback()
        logger.exception("Failed to update chunk importance for repo %s", repo_id)
        raise RuntimeError(f"Failed to update chunk importance: {str(e)}") from e
    finally:
        cur.close()


def get_related_files(
    graph: nx.DiGraph,
    seed_files: list[str],
    hops: int = 1,
    max_results: int = 20,
) -> list[str]:
    """
    Find related files through graph traversal.

    Performs bidirectional BFS (both incoming and outgoing edges) up to
    `hops` distance from seed files. Returns unique neighbors, capped at
    `max_results` (default 20).

    Args:
        graph: NetworkX directed graph
        seed_files: Starting file paths for traversal
        hops: Maximum number of hops away to traverse
        max_results: Maximum number of related files to return

    Returns:
        List of related file paths (excluding seed files)
    """
    if not graph or not seed_files or hops <= 0:
        return []

    # Filter seed files that exist in the graph
    seed_files = [f for f in seed_files if f in graph]

    if not seed_files:
        return []

    related = set()
    visited = set(seed_files)
    queue = deque([(seed_file, 0) for seed_file in seed_files])

    try:
        while queue and len(related) < max_results:
            current_file, current_hop = queue.popleft()

            # If we haven't exceeded hops, explore neighbors
            if current_hop < hops:
                # Traverse outgoing edges (files this one depends on)
                for neighbor in graph.successors(current_file):
                    if neighbor not in visited:
                        visited.add(neighbor)
                        related.add(neighbor)
                        queue.append((neighbor, current_hop + 1))

                # Traverse incoming edges (files that depend on this one)
                for neighbor in graph.predecessors(current_file):
                    if neighbor not in visited:
                        visited.add(neighbor)
                        related.add(neighbor)
                        queue.append((neighbor, current_hop + 1))

    except Exception:
        logger.exception("Error traversing graph")

    # Return sorted list, capped at max_results
    return sorted(list(related))[:max_results]


async def build_and_persist(
    repo_id: str,
    db_conn: psycopg2.extensions.connection,
) -> dict:
    """
    Build graph, compute PageRank, and persist importance scores.

    Orchestrates the complete graph building pipeline:
    1. Load edges from database
    2. Build NetworkX graph
    3. Compute Personalized PageRank
    4. Update chunk importance scores
    5. Log top-10 most important files

    Args:
        repo_id: Repository identifier
        db_conn: Database connection

    Returns:
        Dictionary with statistics:
        - graph_size: Number of nodes in graph
        - edges_count: Number of edges
        - importance_updated: Number of chunks updated
        - top_files: List of (file_path, score) tuples for top-10 files

    Raises:
        RuntimeError: If any step fails
    """
    try:
        # Step 1: Build graph
        logger.info("[%s] Building graph from stored edges...", repo_id)
        graph = await build_graph(repo_id, db_conn)

        graph_size = len(graph)
        edges_count = graph.number_of_edges()

        logger.info(
            "[%s] Graph built: %d nodes, %d edges", repo_id, graph_size, edges_count
        )

        # Step 2: Compute PageRank
        logger.info("[%s] Computing Personalized PageRank...", repo_id)
        pagerank_scores = compute_pagerank(graph)

        # Step 3: Update chunk importance
        logger.info("[%s] Updating chunk importance scores...", repo_id)
        importance_updated = await update_chunk_importance(
            repo_id, pagerank_scores, db_conn
        )

        logger.info(
            "[%s] Updated %d chunks with importance scores",
            repo_id,
            importance_updated,
        )

        # Step 4: Log top-10 files
        top_files = sorted(
            pagerank_scores.items(),
            key=lambda x: x[1],
            reverse=True,
        )[:10]

        logger.info("[%s] Top-10 most important files:", repo_id)
        for i, (file_path, score) in enumerate(top_files, 1):
            logger.info("  %d. %s: %.4f", i, file_path, score)

        return {
            "graph_size": graph_size,
            "edges_count": edges_count,
            "importance_updated": importance_updated,
            "top_files": top_files,
        }

    except Exception as e:
        logger.exception("[%s] Error building and persisting graph", repo_id)
        raise RuntimeError(f"Failed to build and persist graph: {str(e)}") from e


class GraphManager:
    """Manager for graph operations with caching."""

    def __init__(self):
        """Initialize graph manager."""
        self.graphs: dict[str, nx.DiGraph] = {}
        self.pagerank_scores: dict[str, dict[str, float]] = {}

    async def load_repo_graph(
        self,
        repo_id: str,
        db_conn: psycopg2.extensions.connection,
    ) -> nx.DiGraph:
        """
        Load and cache a repository graph.

        Args:
            repo_id: Repository identifier
            db_conn: Database connection

        Returns:
            NetworkX directed graph

        Raises:
            RuntimeError: If graph loading fails
        """
        if repo_id in self.graphs:
            return self.graphs[repo_id]

        graph = await build_graph(repo_id, db_conn)
        self.graphs[repo_id] = graph
        return graph

    async def get_importance_scores(
        self,
        repo_id: str,
        db_conn: psycopg2.extensions.connection,
    ) -> dict[str, float]:
        """
        Get or compute PageRank scores for a repository.

        Args:
            repo_id: Repository identifier
            db_conn: Database connection

        Returns:
            Dictionary mapping file paths to importance scores

        Raises:
            RuntimeError: If score computation fails
        """
        if repo_id in self.pagerank_scores:
            return self.pagerank_scores[repo_id]

        graph = await self.load_repo_graph(repo_id, db_conn)
        scores = compute_pagerank(graph)
        self.pagerank_scores[repo_id] = scores
        return scores

    def find_related(
        self,
        repo_id: str,
        seed_files: list[str],
        hops: int = 1,
        max_results: int = 20,
    ) -> list[str]:
        """
        Find related files using cached graph.

        Args:
            repo_id: Repository identifier
            seed_files: Starting file paths
            hops: Maximum traversal distance
            max_results: Maximum results to return

        Returns:
            List of related file paths

        Raises:
            RuntimeError: If repo graph not loaded
        """
        if repo_id not in self.graphs:
            raise RuntimeError(f"Graph for repo {repo_id} not loaded")

        graph = self.graphs[repo_id]
        return get_related_files(graph, seed_files, hops, max_results)

    def clear_cache(self, repo_id: Optional[str] = None):
        """
        Clear cached graphs and scores.

        Args:
            repo_id: Optional specific repo to clear. If None, clears all.
        """
        if repo_id:
            self.graphs.pop(repo_id, None)
            self.pagerank_scores.pop(repo_id, None)
        else:
            self.graphs.clear()
            self.pagerank_scores.clear()


# Global graph manager instance
_graph_manager: Optional[GraphManager] = None


def get_graph_manager() -> GraphManager:
    """Get or create global graph manager."""
    global _graph_manager
    if _graph_manager is None:
        _graph_manager = GraphManager()
    return _graph_manager


def set_graph_manager(manager: GraphManager):
    """Set global graph manager."""
    global _graph_manager
    _graph_manager = manager
