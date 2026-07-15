"""
Repository walker module for cloning and ingesting GitHub repositories.

Handles repository cloning, file walking, filtering, and structured output.
"""

import asyncio
import logging
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class FileInfo(BaseModel):
    """Structured representation of an ingested file."""

    repo_id: str = Field(..., description="Repository identifier")
    file_path: str = Field(..., description="Relative path to file from repo root")
    language: str = Field(..., description="Programming language detected from extension")
    content: str = Field(..., description="File content")
    size_bytes: int = Field(..., description="File size in bytes")


class IngestionError(Exception):
    """Custom exception for ingestion failures."""

    def __init__(self, message: str, status: str = "error"):
        self.message = message
        self.status = status
        super().__init__(message)


# Extension to language mapping
LANGUAGE_MAP = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".cpp": "cpp",
    ".c": "c",
    ".h": "c",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".swift": "swift",
    ".kt": "kotlin",
    ".md": "markdown",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".toml": "toml",
    ".env.example": "env",
}

# Directories to skip during traversal
SKIP_DIRS = {
    "node_modules",
    ".git",
    "__pycache__",
    "dist",
    "build",
    ".next",
    "vendor",
    "venv",
    ".venv",
    "env",
    ".env",
    ".pytest_cache",
    ".tox",
    "eggs",
    ".eggs",
    "*.egg-info",
    "target",
    ".gradle",
    ".m2",
    "Pods",
    ".carthage",
    "node_modules/.bin",
}

# Maximum file size in bytes (500 KB)
MAX_FILE_SIZE = 500 * 1024

# Maximum number of files to ingest
MAX_FILES = 5000


def _parse_github_url(github_url: str) -> tuple[str, str, Optional[str]]:
    """
    Parse GitHub URL to extract owner, repo, and optional branch.

    Args:
        github_url: GitHub repository URL (https or git format)

    Returns:
        Tuple of (owner, repo, branch)

    Raises:
        ValueError: If URL is not a valid GitHub URL
    """
    github_url = github_url.strip()

    # Remove .git suffix if present
    if github_url.endswith(".git"):
        github_url = github_url[:-4]

    # Handle https://github.com/owner/repo URLs
    if github_url.startswith("https://github.com/") or github_url.startswith(
        "http://github.com/"
    ):
        parts = github_url.rstrip("/").split("/")
        if len(parts) < 5:
            raise ValueError(
                f"Invalid GitHub URL format: {github_url}. Expected https://github.com/owner/repo"
            )
        owner = parts[3]
        repo = parts[4]
        branch = None

        # Check if branch is specified in URL (e.g., /tree/main)
        if len(parts) > 5 and parts[5] == "tree":
            branch = parts[6] if len(parts) > 6 else None

        if not owner or not repo:
            raise ValueError(
                f"Invalid GitHub URL format: {github_url}. Owner or repo name is empty"
            )

        return owner, repo, branch

    # Handle git@github.com:owner/repo format
    if github_url.startswith("git@github.com:"):
        parts = github_url.replace("git@github.com:", "").split("/")
        if len(parts) < 2:
            raise ValueError(
                f"Invalid GitHub URL format: {github_url}. Expected git@github.com:owner/repo"
            )
        owner = parts[0]
        repo = parts[1]
        if not owner or not repo:
            raise ValueError(
                f"Invalid GitHub URL format: {github_url}. Owner or repo name is empty"
            )
        return owner, repo, None

    raise ValueError(
        f"Invalid GitHub URL format: {github_url}. Must be HTTPS or SSH format"
    )


def _is_binary_file(file_path: Path) -> bool:
    """
    Check if a file is binary by attempting UTF-8 decode.

    Args:
        file_path: Path to the file

    Returns:
        True if file is binary, False if text
    """
    try:
        with open(file_path, "rb") as f:
            content = f.read(512)  # Read first 512 bytes for detection
            content.decode("utf-8")
            return False
    except (UnicodeDecodeError, IOError):
        return True


def _should_skip_dir(dir_name: str) -> bool:
    """Check if directory should be skipped."""
    return dir_name in SKIP_DIRS


def _get_language(file_path: Path) -> Optional[str]:
    """
    Detect language from file extension.

    Args:
        file_path: Path object for the file

    Returns:
        Language string or None if not a code file
    """
    # Handle .env.example specifically
    if file_path.name == ".env.example":
        return LANGUAGE_MAP.get(".env.example")

    suffix = file_path.suffix.lower()
    return LANGUAGE_MAP.get(suffix)


async def _clone_repository(
    github_url: str, repo_id: str, target_path: Path
) -> None:
    """
    Clone a GitHub repository with timeout.

    Args:
        github_url: GitHub repository URL
        repo_id: Repository identifier
        target_path: Target directory path

    Raises:
        IngestionError: If clone fails or times out
    """
    try:
        # Run git clone with timeout using asyncio
        process = await asyncio.create_subprocess_exec(
            "git",
            "clone",
            "--depth=1",
            "--single-branch",
            github_url,
            str(target_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            await asyncio.wait_for(process.wait(), timeout=60.0)
        except asyncio.TimeoutError as e:
            process.kill()
            raise IngestionError(
                f"Repository clone timed out after 60 seconds for {github_url}",
                status="timeout",
            ) from e

        if process.returncode != 0:
            stderr = (await process.stderr.read()).decode("utf-8", errors="ignore")
            if "Repository not found" in stderr or process.returncode == 128:
                raise IngestionError(
                    f"Repository not found or private: {github_url}",
                    status="error",
                )
            raise IngestionError(
                f"Failed to clone repository: {stderr}",
                status="error",
            )

    except asyncio.CancelledError:
        # Never swallow cancellation: re-raise so the surrounding task can
        # actually be cancelled rather than being masked as an ingestion error.
        raise
    except FileNotFoundError as e:
        raise IngestionError(
            "Git is not installed or not available in PATH",
            status="error",
        ) from e


async def clone_and_walk(github_url: str, repo_id: str) -> list[FileInfo]:
    """
    Clone a GitHub repository and walk through its files.

    Extracts relevant code files, filters by type and size, and returns
    structured FileInfo objects.

    Args:
        github_url: GitHub repository URL (https or git format)
        repo_id: Unique repository identifier

    Returns:
        List of FileInfo objects representing the repository files

    Raises:
        ValueError: If GitHub URL is invalid
        IngestionError: If cloning or processing fails
    """
    # Parse and validate GitHub URL
    try:
        owner, repo, branch = _parse_github_url(github_url)
    except ValueError as e:
        raise ValueError(f"Invalid GitHub URL: {str(e)}") from e

    # Prepare clone URL (prefer https for public repos)
    if not github_url.startswith("git@"):
        clone_url = github_url
    else:
        # Convert SSH to HTTPS if needed
        match = re.match(r"git@github\.com:(.+)/(.+?)(?:\.git)?$", github_url)
        if match:
            clone_url = f"https://github.com/{match.group(1)}/{match.group(2)}"
        else:
            clone_url = github_url

    # Create temporary directory for clone
    temp_base = Path(tempfile.gettempdir()) / "repos"
    temp_base.mkdir(parents=True, exist_ok=True)
    target_path = temp_base / repo_id

    # Clean up existing directory if it exists
    if target_path.exists():
        shutil.rmtree(target_path)

    try:
        # Clone the repository
        await _clone_repository(clone_url, repo_id, target_path)

        # Walk through files
        files: list[FileInfo] = []
        file_paths: list[tuple[Path, str]] = []  # (path, relative_path)

        for file_path in sorted(target_path.rglob("*")):
            # Skip if it's a directory
            if file_path.is_dir():
                continue

            # Get relative path
            try:
                relative_path = file_path.relative_to(target_path)
            except ValueError:
                continue

            # Skip if in excluded directory
            if any(_should_skip_dir(part) for part in relative_path.parts):
                continue

            # Check language (skip if not a code file)
            language = _get_language(file_path)
            if not language:
                continue

            # Check file size
            try:
                file_size = file_path.stat().st_size
                if file_size > MAX_FILE_SIZE:
                    continue
            except OSError:
                continue

            # Check if binary
            if _is_binary_file(file_path):
                continue

            file_paths.append((file_path, str(relative_path)))

        # Sort alphabetically and enforce 5000 file cap
        file_paths.sort(key=lambda x: x[1])
        if len(file_paths) > MAX_FILES:
            logger.warning(
                "Repository %s has %d files. Only ingesting first %d files alphabetically.",
                repo_id,
                len(file_paths),
                MAX_FILES,
            )
            file_paths = file_paths[:MAX_FILES]

        # Read file contents and create FileInfo objects
        for file_path, relative_path_str in file_paths:
            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
                file_size = file_path.stat().st_size

                file_info = FileInfo(
                    repo_id=repo_id,
                    file_path=relative_path_str.replace("\\", "/"),  # Normalize to forward slashes
                    language=_get_language(file_path),
                    content=content,
                    size_bytes=file_size,
                )
                files.append(file_info)

            except (OSError, IOError):
                # Skip files that can't be read
                logger.debug(
                    "Skipping unreadable file %s in repo %s",
                    relative_path_str,
                    repo_id,
                )
                continue

        return files

    finally:
        # Clean up cloned repository
        cleanup_repo(repo_id)


def cleanup_repo(repo_id: str) -> None:
    """
    Delete a cloned repository directory.

    Args:
        repo_id: Repository identifier to clean up
    """
    temp_base = Path(tempfile.gettempdir()) / "repos"
    target_path = temp_base / repo_id

    if target_path.exists():
        try:
            shutil.rmtree(target_path)
        except OSError:
            logger.warning(
                "Failed to clean up repository %s", repo_id, exc_info=True
            )
