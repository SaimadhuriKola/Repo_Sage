"""Unit tests for the repository walker (URL parsing, language detection, filtering)."""

from pathlib import Path

import pytest

from app.services.ingestion.repo_walker import (
    FileInfo,
    IngestionError,
    _get_language,
    _is_binary_file,
    _parse_github_url,
    _should_skip_dir,
)


class TestParseGithubUrl:
    def test_https_url(self):
        assert _parse_github_url("https://github.com/owner/repo") == ("owner", "repo", None)

    def test_https_url_with_git_suffix(self):
        assert _parse_github_url("https://github.com/owner/repo.git") == ("owner", "repo", None)

    def test_https_url_with_trailing_slash(self):
        assert _parse_github_url("https://github.com/owner/repo/") == ("owner", "repo", None)

    def test_https_url_with_branch(self):
        assert _parse_github_url("https://github.com/owner/repo/tree/develop") == (
            "owner",
            "repo",
            "develop",
        )

    def test_ssh_url(self):
        assert _parse_github_url("git@github.com:owner/repo.git") == ("owner", "repo", None)

    @pytest.mark.parametrize(
        "bad_url",
        [
            "https://github.com/owner",
            "https://gitlab.com/owner/repo",
            "not-a-url",
            "git@github.com:owner",
        ],
    )
    def test_invalid_urls_raise(self, bad_url):
        with pytest.raises(ValueError):
            _parse_github_url(bad_url)


class TestGetLanguage:
    @pytest.mark.parametrize(
        "name,expected",
        [
            ("main.py", "python"),
            ("app.ts", "typescript"),
            ("component.tsx", "typescript"),
            ("index.js", "javascript"),
            ("server.go", "go"),
            ("lib.rs", "rust"),
            ("Main.java", "java"),
            ("README.md", "markdown"),
            (".env.example", "env"),
        ],
    )
    def test_known_extensions(self, name, expected):
        assert _get_language(Path(name)) == expected

    def test_unknown_extension_returns_none(self):
        assert _get_language(Path("image.png")) is None


class TestShouldSkipDir:
    @pytest.mark.parametrize("d", ["node_modules", ".git", "__pycache__", "dist", "venv"])
    def test_skips_known_dirs(self, d):
        assert _should_skip_dir(d) is True

    def test_keeps_source_dirs(self):
        assert _should_skip_dir("src") is False


class TestIsBinaryFile:
    def test_text_file(self, tmp_path):
        f = tmp_path / "a.txt"
        f.write_text("hello world")
        assert _is_binary_file(f) is False

    def test_binary_file(self, tmp_path):
        f = tmp_path / "a.bin"
        f.write_bytes(b"\x00\x01\x02\xff\xfe")
        assert _is_binary_file(f) is True


class TestModels:
    def test_file_info_fields(self):
        fi = FileInfo(
            repo_id="r1", file_path="a.py", language="python", content="x=1", size_bytes=3
        )
        assert fi.repo_id == "r1"
        assert fi.language == "python"

    def test_ingestion_error_carries_status(self):
        err = IngestionError("boom", status="timeout")
        assert err.status == "timeout"
        assert str(err) == "boom"
