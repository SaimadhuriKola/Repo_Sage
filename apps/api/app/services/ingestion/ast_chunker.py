"""
AST parsing and semantic chunking module for RepoSage.

Extracts functions, classes, and other semantic units from code files
using tree-sitter, with automatic chunk merging and size enforcement.
"""

import logging
from dataclasses import dataclass
from typing import Literal,Optional


from intervaltree import IntervalTree
from pydantic import BaseModel, Field

from .repo_walker import FileInfo

logger = logging.getLogger(__name__)

try:
    from tree_sitter_languages import get_language, get_parser
except ImportError as e:
    raise ImportError(
        "tree-sitter-languages is required. Install with: pip install tree-sitter-languages"
    ) from e


class Chunk(BaseModel):
    """Semantic chunk extracted from source code."""

    repo_id: str = Field(..., description="Repository identifier")
    file_path: str = Field(..., description="Relative path to file from repo root")
    language: str = Field(..., description="Programming language")
    start_line: int = Field(..., description="Start line number (1-based)")
    end_line: int = Field(..., description="End line number (1-based, inclusive)")
    symbol_name: Optional[str] = Field(
        None, description="Name of function, class, or module"
    )
    chunk_type: Literal["function", "class", "module", "comment", "other"] = Field(
        ..., description="Type of chunk"
    )
    content: str = Field(..., description="Actual code content")


class ImportEdge(BaseModel):
    """Import relationship between files."""

    source_file: str = Field(..., description="File containing the import")
    target_file: str = Field(..., description="Imported module or file")
    edge_type: str = Field(default="import", description="Type of import statement")


# Language to tree-sitter grammar mapping
LANGUAGE_GRAMMAR_MAP = {
    "python": "python",
    "typescript": "typescript",
    "javascript": "javascript",
    "go": "go",
    "rust": "rust",
    "java": "java",
}

# Node type configurations per language
EXTRACTION_RULES = {
    "python": {
        "function": ["function_definition", "decorated_definition"],
        "class": ["class_definition"],
    },
    "typescript": {
        "function": [
            "function_declaration",
            "arrow_function",
            "method_definition",
        ],
        "class": ["class_declaration"],
        "module": ["export_statement"],
    },
    "javascript": {
        "function": [
            "function_declaration",
            "arrow_function",
            "method_definition",
        ],
        "class": ["class_declaration"],
        "module": ["export_statement"],
    },
    "go": {
        "function": ["function_declaration", "method_declaration"],
        "class": ["type_declaration"],
    },
    "rust": {
        "function": ["function_item"],
        "class": ["struct_item", "impl_item"],
    },
    "java": {
        "function": ["method_declaration"],
        "class": ["class_declaration", "interface_declaration"],
    },
}

# Chunk size limits
MAX_CHUNK_LINES = 150
SPLIT_MIDPOINT = 75
SPLIT_OVERLAP = 5

# Fallback chunking parameters for unsupported languages
FALLBACK_CHUNK_SIZE = 80
FALLBACK_OVERLAP = 20


def _get_symbol_name(node) -> Optional[str]:
    """
    Extract symbol name from an AST node.

    Looks for the first identifier child node.

    Args:
        node: tree-sitter node

    Returns:
        Symbol name or None if not found
    """
    for child in node.children:
        if child.type == "identifier":
            return child.text.decode("utf-8", errors="ignore")
    return None


def _extract_node_chunks(
    file_info: FileInfo, language: str
) -> list[tuple[int, int, str, Optional[str]]]:
    """
    Extract semantic chunks from code using tree-sitter AST.

    Args:
        file_info: FileInfo object containing file content
        language: Programming language name

    Returns:
        List of (start_line, end_line, node_type, symbol_name) tuples
    """
    chunks = []

    # Get the appropriate tree-sitter parser
    try:
        grammar_name = LANGUAGE_GRAMMAR_MAP.get(language)
        if not grammar_name:
            return chunks

        lang = get_language(grammar_name)
        parser = get_parser(grammar_name)
    except Exception:
        logger.debug(
            "Failed to load parser for language %s (%s)",
            language,
            file_info.file_path,
            exc_info=True,
        )
        return chunks

    try:
        tree = parser.parse(file_info.content.encode("utf-8"))
    except Exception:
        logger.debug(
            "Failed to parse AST for %s", file_info.file_path, exc_info=True
        )
        return chunks

    root_node = tree.root_node
    rules = EXTRACTION_RULES.get(language, {})

    # Recursively walk AST to extract chunks
    def walk_node(node, depth=0):
        if node.type in rules.get("function", []):
            symbol = _get_symbol_name(node)
            start_line = node.start_point[0] + 1  # Convert to 1-based
            end_line = node.end_point[0] + 1
            chunks.append((start_line, end_line, "function", symbol))

        elif node.type in rules.get("class", []):
            symbol = _get_symbol_name(node)
            start_line = node.start_point[0] + 1
            end_line = node.end_point[0] + 1
            chunks.append((start_line, end_line, "class", symbol))

        elif node.type in rules.get("module", []):
            # For exports, try to extract the contained declaration
            for child in node.children:
                if child.type in (
                    rules.get("function", []) + rules.get("class", [])
                ):
                    symbol = _get_symbol_name(child)
                    start_line = child.start_point[0] + 1
                    end_line = child.end_point[0] + 1
                    chunks.append((start_line, end_line, "module", symbol))

        # Recurse to children
        for child in node.children:
            walk_node(child, depth + 1)

    walk_node(root_node)
    return chunks


def _get_lines(content: str, start_line: int, end_line: int) -> str:
    """
    Extract lines from content by line numbers (1-based, inclusive).

    Args:
        content: Full file content
        start_line: Starting line (1-based)
        end_line: Ending line (1-based, inclusive)

    Returns:
        Text spanning the lines
    """
    lines = content.split("\n")
    # Convert to 0-based indexing
    start_idx = max(0, start_line - 1)
    end_idx = min(len(lines), end_line)
    return "\n".join(lines[start_idx:end_idx])


def _merge_overlapping_chunks(
    chunks: list[tuple[int, int, str, Optional[str]]]
) -> list[tuple[int, int, str, Optional[str]]]:
    """
    Merge overlapping chunks, keeping the more specific (smaller) one.

    Uses interval tree to detect and resolve overlaps.

    Args:
        chunks: List of (start_line, end_line, node_type, symbol_name)

    Returns:
        Deduplicated list of chunks
    """
    if not chunks:
        return chunks

    # Build interval tree (using 0-based intervals for compatibility)
    tree = IntervalTree()
    for i, (start, end, node_type, symbol) in enumerate(chunks):
        # Store index in the interval data
        tree.add((start, end, i, node_type, symbol))

    merged = []
    seen_indices = set()

    # Sort chunks by start line, then by size (smaller first)
    sorted_chunks = sorted(chunks, key=lambda x: (x[0], x[1] - x[0]))

    for i, (start, end, node_type, symbol) in enumerate(sorted_chunks):
        if i in seen_indices:
            continue

        # Find all overlapping intervals
        overlaps = tree.overlap(start, end + 1)
        # Find the smallest interval (most specific)
        smallest = min(overlaps, key=lambda x: x[2] - x[0])

        if smallest[2] == (start, end):  # This is the smallest
            merged.append((start, end, node_type, symbol))
            seen_indices.add(i)

    return merged


def _split_large_chunks(
    chunks: list[tuple[int, int, str, Optional[str]]],
    content: str,
) -> list[tuple[int, int, str, Optional[str]]]:
    """
    Split chunks larger than MAX_CHUNK_LINES.

    Args:
        chunks: List of chunks
        content: File content

    Returns:
        List of chunks with large ones split
    """
    result = []

    for start, end, node_type, symbol in chunks:
        chunk_lines = end - start + 1

        if chunk_lines <= MAX_CHUNK_LINES:
            result.append((start, end, node_type, symbol))
        else:
            # Split at midpoint with overlap
            mid = start + SPLIT_MIDPOINT
            result.append((start, mid + SPLIT_OVERLAP, node_type, symbol))
            result.append((mid - SPLIT_OVERLAP, end, node_type, symbol))

    return result


def _create_fallback_chunks(
    file_info: FileInfo,
) -> list[tuple[int, int, str, Optional[str]]]:
    """
    Create chunks for unsupported languages using sliding window.

    Args:
        file_info: FileInfo object

    Returns:
        List of (start_line, end_line, node_type, symbol_name) tuples
    """
    lines = file_info.content.split("\n")
    total_lines = len(lines)
    chunks = []

    # Create sliding window chunks
    start = 1  # 1-based
    while start <= total_lines:
        end = min(start + FALLBACK_CHUNK_SIZE - 1, total_lines)
        chunks.append((start, end, "other", None))
        start += FALLBACK_CHUNK_SIZE - FALLBACK_OVERLAP

    return chunks


def parse_file(file_info: FileInfo) -> list[Chunk]:
    """
    Parse a file and extract semantic chunks.

    For supported languages (Python, TypeScript, JavaScript, Go, Rust, Java),
    extracts AST-based chunks (functions, classes). For other languages,
    uses sliding-window chunking.

    Args:
        file_info: FileInfo object containing file content and metadata

    Returns:
        List of Chunk objects
    """
    chunks_raw = []

    # Try AST-based extraction for supported languages
    if file_info.language in LANGUAGE_GRAMMAR_MAP:
        chunks_raw = _extract_node_chunks(file_info, file_info.language)

    # Fall back to sliding window for unsupported languages
    if not chunks_raw:
        chunks_raw = _create_fallback_chunks(file_info)

    # Add module-level chunk for whole file
    total_lines = len(file_info.content.split("\n"))
    chunks_raw.append((1, total_lines, "module", None))

    # Merge overlapping chunks
    chunks_raw = _merge_overlapping_chunks(chunks_raw)

    # Split large chunks
    chunks_raw = _split_large_chunks(chunks_raw, file_info.content)

    # Convert to Chunk objects
    result = []
    for start, end, chunk_type, symbol in chunks_raw:
        content = _get_lines(file_info.content, start, end)

        chunk = Chunk(
            repo_id=file_info.repo_id,
            file_path=file_info.file_path,
            language=file_info.language,
            start_line=start,
            end_line=end,
            symbol_name=symbol,
            chunk_type=chunk_type,
            content=content,
        )
        result.append(chunk)

    return result


def _extract_python_imports(
    file_info: FileInfo,
) -> list[ImportEdge]:
    """Extract imports from Python file."""
    imports = []

    try:
        lang = get_language("python")
        parser = get_parser("python")
        tree = parser.parse(file_info.content.encode("utf-8"))
    except Exception:
        logger.debug(
            "Failed to parse imports for %s", file_info.file_path, exc_info=True
        )
        return imports

    root = tree.root_node

    def walk_imports(node):
        if node.type == "import_statement":
            # import module_name
            for child in node.children:
                if child.type == "dotted_name" or child.type == "identifier":
                    target = child.text.decode("utf-8", errors="ignore")
                    imports.append(
                        ImportEdge(
                            source_file=file_info.file_path,
                            target_file=target,
                            edge_type="import",
                        )
                    )

        elif node.type == "import_from_statement":
            # from module import name
            module_name = None
            for i, child in enumerate(node.children):
                if child.type == "dotted_name" or (
                    child.type == "identifier" and i > 0
                ):
                    module_name = child.text.decode("utf-8", errors="ignore")
                    break

            if module_name:
                imports.append(
                    ImportEdge(
                        source_file=file_info.file_path,
                        target_file=module_name,
                        edge_type="from_import",
                    )
                )

        for child in node.children:
            walk_imports(child)

    walk_imports(root)
    return imports


def _extract_typescript_imports(
    file_info: FileInfo,
) -> list[ImportEdge]:
    """Extract imports from TypeScript/JavaScript file."""
    imports = []

    try:
        grammar = "typescript" if file_info.language == "typescript" else "javascript"
        lang = get_language(grammar)
        parser = get_parser(grammar)
        tree = parser.parse(file_info.content.encode("utf-8"))
    except Exception:
        logger.debug(
            "Failed to parse imports for %s", file_info.file_path, exc_info=True
        )
        return imports

    root = tree.root_node

    def walk_imports(node):
        if node.type == "import_statement":
            # import x from 'module'
            source = None
            for child in node.children:
                if child.type == "string":
                    source = child.text.decode("utf-8", errors="ignore")
                    # Remove quotes
                    source = source.strip('\'"')
                    break

            if source:
                imports.append(
                    ImportEdge(
                        source_file=file_info.file_path,
                        target_file=source,
                        edge_type="import",
                    )
                )

        for child in node.children:
            walk_imports(child)

    walk_imports(root)
    return imports


def _extract_go_imports(
    file_info: FileInfo,
) -> list[ImportEdge]:
    """Extract imports from Go file."""
    imports = []

    try:
        lang = get_language("go")
        parser = get_parser("go")
        tree = parser.parse(file_info.content.encode("utf-8"))
    except Exception:
        logger.debug(
            "Failed to parse imports for %s", file_info.file_path, exc_info=True
        )
        return imports

    root = tree.root_node

    def walk_imports(node):
        if node.type == "import_declaration" or node.type == "import_spec":
            # Recursively check children
            for child in node.children:
                if child.type == "string":
                    source = child.text.decode("utf-8", errors="ignore")
                    source = source.strip('\'"')
                    imports.append(
                        ImportEdge(
                            source_file=file_info.file_path,
                            target_file=source,
                            edge_type="import",
                        )
                    )
                else:
                    walk_imports(child)

        for child in node.children:
            walk_imports(child)

    walk_imports(root)
    return imports


def _extract_rust_imports(
    file_info: FileInfo,
) -> list[ImportEdge]:
    """Extract imports from Rust file."""
    imports = []

    try:
        lang = get_language("rust")
        parser = get_parser("rust")
        tree = parser.parse(file_info.content.encode("utf-8"))
    except Exception:
        logger.debug(
            "Failed to parse imports for %s", file_info.file_path, exc_info=True
        )
        return imports

    root = tree.root_node

    def walk_imports(node):
        if node.type == "use_declaration":
            # use module::path
            path_parts = []
            for child in node.children:
                if child.type == "identifier":
                    path_parts.append(child.text.decode("utf-8", errors="ignore"))
            
            if path_parts:
                imports.append(
                    ImportEdge(
                        source_file=file_info.file_path,
                        target_file="::".join(path_parts),
                        edge_type="use",
                    )
                )

        for child in node.children:
            walk_imports(child)

    walk_imports(root)
    return imports


def _extract_java_imports(
    file_info: FileInfo,
) -> list[ImportEdge]:
    """Extract imports from Java file."""
    imports = []

    try:
        lang = get_language("java")
        parser = get_parser("java")
        tree = parser.parse(file_info.content.encode("utf-8"))
    except Exception:
        logger.debug(
            "Failed to parse imports for %s", file_info.file_path, exc_info=True
        )
        return imports

    root = tree.root_node

    def walk_imports(node):
        if node.type == "import_declaration":
            # import fully.qualified.Class
            package_name = None
            for child in node.children:
                if child.type == "scoped_identifier":
                    package_name = child.text.decode("utf-8", errors="ignore")
                    break
                elif child.type == "identifier":
                    package_name = child.text.decode("utf-8", errors="ignore")
                    break

            if package_name:
                imports.append(
                    ImportEdge(
                        source_file=file_info.file_path,
                        target_file=package_name,
                        edge_type="import",
                    )
                )

        for child in node.children:
            walk_imports(child)

    walk_imports(root)
    return imports


def extract_imports(file_info: FileInfo) -> list[ImportEdge]:
    """
    Extract import statements from a file.

    Parses the AST to find all import/require statements and returns
    structured ImportEdge objects.

    Args:
        file_info: FileInfo object

    Returns:
        List of ImportEdge objects representing imports
    """
    if file_info.language == "python":
        return _extract_python_imports(file_info)
    elif file_info.language in ("typescript", "javascript"):
        return _extract_typescript_imports(file_info)
    elif file_info.language == "go":
        return _extract_go_imports(file_info)
    elif file_info.language == "rust":
        return _extract_rust_imports(file_info)
    elif file_info.language == "java":
        return _extract_java_imports(file_info)
    else:
        # Unsupported language
        return []
