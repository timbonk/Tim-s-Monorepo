"""Tests for validation service."""

import io
import tarfile
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException, UploadFile
from giga.validation import ValidationResponse
from shared.constants import MAX_SUPPORTED_SDK_VERSION, MIN_SUPPORTED_SDK_VERSION

from validation.service import ValidationService


class TestValidationService:
    """Test ValidationService methods."""

    @pytest.mark.asyncio
    async def test_validate_repo_file_too_large(self):
        """Should reject files larger than 10MB."""
        # Create mock file larger than 10MB
        large_content = b"x" * (11 * 1024 * 1024)  # 11MB
        mock_file = AsyncMock(spec=UploadFile)
        mock_file.read = AsyncMock(return_value=large_content)
        
        with pytest.raises(HTTPException) as exc_info:
            await ValidationService.validate_repo(mock_file, "org-123", False)
        
        assert exc_info.value.status_code == 413
        assert "File too large" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_validate_repo_path_traversal_attack(self):
        """Should reject tarballs with path traversal attempts."""
        # Create tarball with path traversal
        temp_tar = io.BytesIO()
        with tarfile.open(fileobj=temp_tar, mode="w:gz") as tar:
            # Add file with path traversal attempt
            info = tarfile.TarInfo(name="../../../etc/passwd")
            info.size = 0
            tar.addfile(info, io.BytesIO())
        
        tarball_content = temp_tar.getvalue()
        mock_file = AsyncMock(spec=UploadFile)
        mock_file.read = AsyncMock(return_value=tarball_content)
        
        with pytest.raises(HTTPException) as exc_info:
            await ValidationService.validate_repo(mock_file, "org-123", False)
        
        assert exc_info.value.status_code == 422
        assert "unsafe path" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_validate_repo_symlink_attack(self):
        """Should reject tarballs with symlink entries."""
        temp_tar = io.BytesIO()
        with tarfile.open(fileobj=temp_tar, mode="w:gz") as tar:
            symlink_info = tarfile.TarInfo(name="manifest.json")
            symlink_info.type = tarfile.SYMTYPE
            symlink_info.linkname = "/etc/passwd"
            tar.addfile(symlink_info)

        tarball_content = temp_tar.getvalue()
        mock_file = AsyncMock(spec=UploadFile)
        mock_file.read = AsyncMock(return_value=tarball_content)

        with pytest.raises(HTTPException) as exc_info:
            await ValidationService.validate_repo(mock_file, "org-123", False)

        assert exc_info.value.status_code == 422
        assert "Invalid tarball" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_validate_repo_corrupt_tarball(self):
        """Should reject corrupt tarballs."""
        corrupt_content = b"not a valid tarball"
        mock_file = AsyncMock(spec=UploadFile)
        mock_file.read = AsyncMock(return_value=corrupt_content)
        
        with pytest.raises(HTTPException) as exc_info:
            await ValidationService.validate_repo(mock_file, "org-123", False)
        
        assert exc_info.value.status_code == 422
        assert "Corrupt tarball" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_validate_repo_rejects_unsupported_tar_format(self):
        """Should reject non-gzip tar formats with a clear message."""
        temp_tar = io.BytesIO()
        with tarfile.open(fileobj=temp_tar, mode="w:bz2") as tar:
            manifest_content = b'{"team_id": "team-123", "org_id": "org-123"}'
            manifest_info = tarfile.TarInfo(name="manifest.json")
            manifest_info.size = len(manifest_content)
            tar.addfile(manifest_info, io.BytesIO(manifest_content))

        tarball_content = temp_tar.getvalue()
        mock_file = AsyncMock(spec=UploadFile)
        mock_file.read = AsyncMock(return_value=tarball_content)

        with pytest.raises(HTTPException) as exc_info:
            await ValidationService.validate_repo(mock_file, "org-123", False)

        assert exc_info.value.status_code == 422
        assert "Unsupported tarball format" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_validate_repo_success(self):
        """Should successfully validate a valid tarball."""
        # Create valid tarball with manifest
        temp_tar = io.BytesIO()
        with tarfile.open(fileobj=temp_tar, mode="w:gz") as tar:
            # Add manifest.json
            manifest_content = b'{"team_id": "team-123", "org_id": "org-123"}'
            manifest_info = tarfile.TarInfo(name="manifest.json")
            manifest_info.size = len(manifest_content)
            tar.addfile(manifest_info, io.BytesIO(manifest_content))
        
        tarball_content = temp_tar.getvalue()
        mock_file = AsyncMock(spec=UploadFile)
        mock_file.read = AsyncMock(return_value=tarball_content)
        
        # Mock RepoSerializer
        mock_result = {
            "agents": [],
            "shared_policies": [],
            "shared_code": [],
            "test_cases": [],
            "errors": [],
        }
        
        with patch("validation.service.RepoSerializer") as mock_serializer:
            mock_instance = MagicMock()
            mock_instance.read_all.return_value = mock_result
            mock_serializer.return_value = mock_instance
            
            response = await ValidationService.validate_repo(mock_file, "org-123", False)
        
        assert isinstance(response, ValidationResponse)
        assert response.valid is True
        assert response.summary.error_count == 0

    @pytest.mark.asyncio
    async def test_validate_repo_with_errors(self):
        """Should return validation errors when repo has issues."""
        # Create valid tarball
        temp_tar = io.BytesIO()
        with tarfile.open(fileobj=temp_tar, mode="w:gz") as tar:
            manifest_content = b'{"team_id": "team-123", "org_id": "org-123"}'
            manifest_info = tarfile.TarInfo(name="manifest.json")
            manifest_info.size = len(manifest_content)
            tar.addfile(manifest_info, io.BytesIO(manifest_content))
        
        tarball_content = temp_tar.getvalue()
        mock_file = AsyncMock(spec=UploadFile)
        mock_file.read = AsyncMock(return_value=tarball_content)
        
        # Mock RepoSerializer with errors
        mock_result = {
            "agents": [{"name": "agent1"}],
            "shared_policies": [],
            "shared_code": [],
            "test_cases": [],
            "errors": [
                {
                    "type": "agent",
                    "path": "agents/agent1/agent.yaml",
                    "error": "Missing required field 'model'"
                }
            ],
        }
        
        with patch("validation.service.RepoSerializer") as mock_serializer:
            mock_instance = MagicMock()
            mock_instance.read_all.return_value = mock_result
            mock_serializer.return_value = mock_instance
            
            response = await ValidationService.validate_repo(mock_file, "org-123", False)
        
        assert isinstance(response, ValidationResponse)
        assert response.valid is False
        assert response.summary.error_count == 1
        assert len(response.diagnostics["errors"]) == 1
        assert response.diagnostics["errors"][0].file == "agents/agent1/agent.yaml"
        assert "Missing required field" in response.diagnostics["errors"][0].message

    @pytest.mark.asyncio
    async def test_validate_repo_allows_double_dot_in_filename(self):
        """Should allow valid filenames containing '..'."""
        temp_tar = io.BytesIO()
        with tarfile.open(fileobj=temp_tar, mode="w:gz") as tar:
            manifest_content = b'{"team_id": "team-123", "org_id": "org-123"}'
            manifest_info = tarfile.TarInfo(name="manifest.json")
            manifest_info.size = len(manifest_content)
            tar.addfile(manifest_info, io.BytesIO(manifest_content))

            notes_content = b"# Draft"
            notes_info = tarfile.TarInfo(name="docs/readme..draft.md")
            notes_info.size = len(notes_content)
            tar.addfile(notes_info, io.BytesIO(notes_content))

        tarball_content = temp_tar.getvalue()
        mock_file = AsyncMock(spec=UploadFile)
        mock_file.read = AsyncMock(return_value=tarball_content)

        mock_result = {
            "agents": [],
            "shared_policies": [],
            "shared_code": [],
            "test_cases": [],
            "errors": [],
        }

        with patch("validation.service.RepoSerializer") as mock_serializer:
            mock_instance = MagicMock()
            mock_instance.read_all.return_value = mock_result
            mock_serializer.return_value = mock_instance

            response = await ValidationService.validate_repo(mock_file, "org-123", False)

        assert response.valid is True
        assert response.summary.error_count == 0

    @pytest.mark.asyncio
    async def test_validate_repo_rejects_extracted_size_bomb(self):
        """Should reject tarballs with excessive total extracted size."""
        temp_tar = io.BytesIO()
        with tarfile.open(fileobj=temp_tar, mode="w:gz") as tar:
            manifest_content = b'{"team_id": "team-123", "org_id": "org-123"}'
            manifest_info = tarfile.TarInfo(name="manifest.json")
            manifest_info.size = len(manifest_content)
            tar.addfile(manifest_info, io.BytesIO(manifest_content))

            # Add highly-compressible content that can inflate beyond extracted-size limit.
            blob = b"\0" * (6 * 1024 * 1024)  # 6MB
            for idx in range(20):  # 120MB uncompressed total
                info = tarfile.TarInfo(name=f"data/blob_{idx}.bin")
                info.size = len(blob)
                tar.addfile(info, io.BytesIO(blob))

        tarball_content = temp_tar.getvalue()
        mock_file = AsyncMock(spec=UploadFile)
        mock_file.read = AsyncMock(return_value=tarball_content)

        with pytest.raises(HTTPException) as exc_info:
            await ValidationService.validate_repo(mock_file, "org-123", False)

        assert exc_info.value.status_code == 422
        assert "extracted content too large" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_validate_repo_rejects_too_many_members(self):
        """Should reject tarballs with excessive member count."""
        temp_tar = io.BytesIO()
        with tarfile.open(fileobj=temp_tar, mode="w:gz") as tar:
            # Include manifest first for realistic structure.
            manifest_content = b'{"team_id": "team-123", "org_id": "org-123"}'
            manifest_info = tarfile.TarInfo(name="manifest.json")
            manifest_info.size = len(manifest_content)
            tar.addfile(manifest_info, io.BytesIO(manifest_content))

            # Create many tiny files to exceed member cap.
            for idx in range(ValidationService.MAX_TAR_MEMBERS + 1):
                tiny_content = b"x"
                info = tarfile.TarInfo(name=f"files/f_{idx}.txt")
                info.size = len(tiny_content)
                tar.addfile(info, io.BytesIO(tiny_content))

        tarball_content = temp_tar.getvalue()
        mock_file = AsyncMock(spec=UploadFile)
        mock_file.read = AsyncMock(return_value=tarball_content)

        with pytest.raises(HTTPException) as exc_info:
            await ValidationService.validate_repo(mock_file, "org-123", False)

        assert exc_info.value.status_code == 422
        assert "too many entries" in exc_info.value.detail

    def test_extract_tarball_extracts_valid_archive(self):
        """Should extract a valid tarball with expected files."""
        temp_tar = io.BytesIO()
        with tarfile.open(fileobj=temp_tar, mode="w:gz") as tar:
            manifest_content = b'{"team_id": "team-123", "org_id": "org-123"}'
            manifest_info = tarfile.TarInfo(name="manifest.json")
            manifest_info.size = len(manifest_content)
            tar.addfile(manifest_info, io.BytesIO(manifest_content))

            tiny_content = b"x"
            info = tarfile.TarInfo(name="files/f_1.txt")
            info.size = len(tiny_content)
            tar.addfile(info, io.BytesIO(tiny_content))

        tarball_content = temp_tar.getvalue()
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            ValidationService._extract_tarball(tarball_content, dest)

            assert (dest / "manifest.json").exists()
            assert (dest / "files" / "f_1.txt").exists()

    def test_build_response_with_errors(self):
        """Should transform RepoSerializer errors to diagnostics."""
        result = {
            "agents": [{"name": "agent1"}],
            "shared_policies": [],
            "shared_code": [],
            "test_cases": [],
            "errors": [
                {
                    "type": "agent",
                    "path": "agents/test/agent.yaml",
                    "error": "Invalid YAML"
                },
                {
                    "type": "shared_policy",
                    "path": "shared/policies/tone.md",
                    "error": "Missing frontmatter"
                }
            ],
        }
        
        response = ValidationService._build_response(result)
        
        assert isinstance(response, ValidationResponse)
        assert response.valid is False
        assert response.summary.error_count == 2
        assert response.summary.agents == 1
        assert len(response.diagnostics["errors"]) == 2
        
        # Check first error
        error1 = response.diagnostics["errors"][0]
        assert error1.file == "agents/test/agent.yaml"
        assert error1.severity == "error"
        assert error1.message == "Invalid YAML"
        assert error1.type == "agent"
        
        # Check second error
        error2 = response.diagnostics["errors"][1]
        assert error2.file == "shared/policies/tone.md"
        assert error2.type == "shared_policy"

    def test_build_response_strips_absolute_temp_paths(self):
        """Should sanitize absolute paths in both file and message."""
        repo_root = Path("/tmp/giga_validate_abc123")
        result = {
            "agents": [],
            "shared_policies": [],
            "shared_code": [],
            "test_cases": [],
            "errors": [
                {
                    "type": "agent",
                    "path": "/tmp/giga_validate_abc123/agents/test-agent/agent.yaml",
                    "error": (
                        "agent.yaml missing required 'git_name' field in "
                        "/tmp/giga_validate_abc123/agents/test-agent/agent.yaml"
                    ),
                }
            ],
        }

        response = ValidationService._build_response(result, repo_root=repo_root)

        assert response.valid is False
        assert response.summary.error_count == 1
        assert response.diagnostics["errors"][0].file == "agents/test-agent/agent.yaml"
        assert (
            response.diagnostics["errors"][0].message
            == "agent.yaml missing required 'git_name' field in agents/test-agent/agent.yaml"
        )

    def test_build_response_strips_other_temp_paths_from_error_message(self):
        """Should sanitize temp-root paths in messages for other referenced files."""
        repo_root = Path("/tmp/giga_validate_abc123")
        result = {
            "agents": [],
            "shared_policies": [],
            "shared_code": [],
            "test_cases": [],
            "errors": [
                {
                    "type": "agent",
                    "path": "/tmp/giga_validate_abc123/agents/test-agent/agent.yaml",
                    "error": (
                        "Failed to convert markdown at "
                        "/tmp/giga_validate_abc123/agents/test-agent/policies/rules.md"
                    ),
                }
            ],
        }

        response = ValidationService._build_response(result, repo_root=repo_root)

        assert response.valid is False
        assert response.summary.error_count == 1
        assert (
            response.diagnostics["errors"][0].message
            == "Failed to convert markdown at agents/test-agent/policies/rules.md"
        )

    def test_build_response_no_errors(self):
        """Should create valid response when no errors."""
        result = {
            "agents": [{"name": "agent1"}, {"name": "agent2"}],
            "shared_policies": [{"name": "policy1"}],
            "shared_code": [],
            "test_cases": [{"name": "test1"}],
            "errors": [],
        }
        
        response = ValidationService._build_response(result)
        
        assert response.valid is True
        assert response.summary.error_count == 0
        assert response.summary.agents == 2
        assert response.summary.shared_policies == 1
        assert response.summary.test_cases == 1
        assert len(response.diagnostics["errors"]) == 0

    def test_build_response_requires_error_fields(self):
        """Should fail if error dict is missing required fields (type, path, error)."""
        # This test documents that we expect RepoSerializer to always provide
        # these fields. If the format changes, this test will catch it.
        result = {
            "agents": [],
            "shared_policies": [],
            "shared_code": [],
            "test_cases": [],
            "errors": [
                {
                    "type": "agent",
                    "path": "agents/test/agent.yaml",
                    # Missing "error" field
                }
            ],
        }
        
        with pytest.raises(KeyError):
            ValidationService._build_response(result)

    def test_validate_sdk_version_accepts_minimum(self):
        """Should accept minimum supported SDK version."""
        ValidationService.validate_sdk_version(MIN_SUPPORTED_SDK_VERSION)

    def test_validate_sdk_version_accepts_maximum(self):
        """Should accept maximum supported SDK version."""
        ValidationService.validate_sdk_version(MAX_SUPPORTED_SDK_VERSION)

    def test_validate_sdk_version_rejects_older(self):
        """Should reject SDK versions below minimum."""
        with pytest.raises(HTTPException) as exc_info:
            ValidationService.validate_sdk_version("v0.0.9")

        assert exc_info.value.status_code == 426
        assert "Minimum supported version" in exc_info.value.detail

    def test_validate_sdk_version_rejects_newer(self):
        """Should reject SDK versions above maximum."""
        with pytest.raises(HTTPException) as exc_info:
            ValidationService.validate_sdk_version("v0.2.2")

        assert exc_info.value.status_code == 426
        assert "Maximum supported version" in exc_info.value.detail

    def test_validate_sdk_version_rejects_missing(self):
        """Should reject requests that do not provide SDK version."""
        with pytest.raises(HTTPException) as exc_info:
            ValidationService.validate_sdk_version(None)

        assert exc_info.value.status_code == 400
        assert "Missing SDK version" in exc_info.value.detail

    def test_get_sdk_version_from_headers_prefers_explicit_header(self):
        """Should read SDK version from the supported header."""
        headers = {"X-Giga-SDK-Version": "v0.1.2"}

        assert ValidationService.get_sdk_version_from_headers(headers) == "v0.1.2"

    def test_get_sdk_version_from_headers_returns_none_when_missing(self):
        """Should return None when SDK version header is absent."""
        headers = {"User-Agent": "giga-sdk/v0.2.0", "X-SDK-Version": "v0.2.0"}
        assert ValidationService.get_sdk_version_from_headers(headers) is None
