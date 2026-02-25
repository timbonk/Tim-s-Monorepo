"""Validation service for repository validation."""

import asyncio
import io
import re
import shutil
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath
from typing import Any, Dict, Mapping, Optional, Tuple

from fastapi import HTTPException, UploadFile
from giga.validation import Diagnostic, ValidationResponse, ValidationSummary
from shared.constants import MAX_SUPPORTED_SDK_VERSION, MIN_SUPPORTED_SDK_VERSION

from git_sync.serializers.repo import RepoSerializer
from logger import GlobalLogger
from tracing_utils import add_span_attributes, trace_function


class ValidationService:
    """Service for validating repository tarballs."""
    
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    MAX_EXTRACTED_SIZE = 100 * 1024 * 1024  # 100MB total uncompressed
    MAX_TAR_MEMBERS = 5000  # Cap member count to prevent tar bombs
    SDK_VERSION_HEADER = "X-Giga-SDK-Version"
    
    @staticmethod
    @trace_function(span_name="validate_repo_service")
    async def validate_repo(
        repo_file: UploadFile,
        org_id: str,
        skip_deep: bool = False
    ) -> ValidationResponse:
        """
        Validate a repository tarball.
        
        Args:
            repo_file: Uploaded tarball file
            org_id: Organization ID (for logging)
            skip_deep: If True, skip BlockNote markdown conversion
            
        Returns:
            ValidationResponse with diagnostics and summary
            
        Raises:
            HTTPException: For various validation failures
        """
        temp_dir = None
        overall_start = time.perf_counter()
        add_span_attributes(
            org_id=org_id,
            skip_deep=skip_deep,
            upload_filename=getattr(repo_file, "filename", "unknown"),
            upload_content_type=getattr(repo_file, "content_type", "unknown"),
        )

        try:
            # Phase 1: Read and validate file size with bounded memory.
            phase_start = time.perf_counter()
            content, file_size = await ValidationService._read_upload(repo_file, org_id)
            file_read_duration = time.perf_counter() - phase_start

            GlobalLogger.info(
                f"Validating repo for org_id={org_id}, size={file_size}, skip_deep={skip_deep}"
            )

            # Phase 2: Extract tarball to temp directory
            phase_start = time.perf_counter()
            temp_dir = tempfile.mkdtemp(prefix="giga_validate_")
            temp_path = Path(temp_dir)
            await ValidationService._extract_to_path(content, temp_path)
            tarball_extract_duration = time.perf_counter() - phase_start

            # Phase 3: Run validation via RepoSerializer
            phase_start = time.perf_counter()
            result = await ValidationService._serialize_repo(temp_path, skip_deep)
            serialization_duration = time.perf_counter() - phase_start

            # Phase 4: Transform to response format
            phase_start = time.perf_counter()
            response = ValidationService._build_validation_response(result, temp_path)
            response_build_duration = time.perf_counter() - phase_start

            total_duration = time.perf_counter() - overall_start
            add_span_attributes(
                file_read_s=round(file_read_duration, 3),
                tarball_extract_s=round(tarball_extract_duration, 3),
                serialization_s=round(serialization_duration, 3),
                response_build_s=round(response_build_duration, 3),
                total_s=round(total_duration, 3),
                agents_count=len(result.get("agents", [])),
                shared_policies_count=len(result.get("shared_policies", [])),
                shared_code_count=len(result.get("shared_code", [])),
                test_cases_count=len(result.get("test_cases", [])),
                serializer_error_count=len(result.get("errors", [])),
                valid=response.valid,
                error_count=response.summary.error_count,
                warning_count=response.summary.warning_count,
            )

            file_read_s = round(file_read_duration, 3)
            tarball_s = round(tarball_extract_duration, 3)
            serial_s = round(serialization_duration, 3)
            response_s = round(response_build_duration, 3)
            total_s = round(total_duration, 3)

            GlobalLogger.info(
                f"Validate request completed in {total_s}s "
                f"(file_read={file_read_s}s, tarball_extract={tarball_s}s, "
                f"serialization={serial_s}s, response_build={response_s}s)",
                extra={
                    "agents": len(result.get("agents", [])),
                    "shared_policies": len(result.get("shared_policies", [])),
                    "shared_code": len(result.get("shared_code", [])),
                    "test_cases": len(result.get("test_cases", [])),
                    "errors": len(result.get("errors", [])),
                },
            )

            return response

        finally:
            # Cleanup temp directory
            if temp_dir and Path(temp_dir).exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

    @staticmethod
    @trace_function(span_name="validate_read_upload")
    async def _read_upload(repo_file: UploadFile, org_id: str) -> tuple[bytes, int]:
        """Read upload content and enforce max file size."""
        content = await repo_file.read(ValidationService.MAX_FILE_SIZE + 1)
        file_size = len(content)
        add_span_attributes(
            upload_size_bytes=file_size,
            max_allowed_bytes=ValidationService.MAX_FILE_SIZE,
        )

        if file_size > ValidationService.MAX_FILE_SIZE:
            GlobalLogger.warning(
                "Rejecting oversized validation upload: "
                f"org_id={org_id}, "
                f"filename={getattr(repo_file, 'filename', 'unknown')}, "
                f"content_type={getattr(repo_file, 'content_type', 'unknown')}, "
                f"max_allowed_bytes={ValidationService.MAX_FILE_SIZE}, "
            )
            raise HTTPException(
                status_code=413,
                detail=(
                    "File too large: exceeds "
                    f"{ValidationService.MAX_FILE_SIZE // (1024 * 1024)}MB limit"
                ),
            )
        return content, file_size

    @staticmethod
    @trace_function(span_name="validate_extract_tarball")
    async def _extract_to_path(content: bytes, temp_path: Path) -> None:
        """Extract tarball bytes into a destination path."""
        add_span_attributes(archive_type="tar.gz")
        await asyncio.to_thread(ValidationService._extract_tarball, content, temp_path)

    @staticmethod
    @trace_function(span_name="validate_serialize_repo")
    async def _serialize_repo(temp_path: Path, skip_deep: bool) -> Dict[str, Any]:
        """Run RepoSerializer and return parsed repository data."""
        serializer = RepoSerializer(temp_path)
        result = await asyncio.to_thread(
            serializer.read_all,
            skip_blocknote=skip_deep,
        )
        add_span_attributes(
            skip_deep=skip_deep,
            serializer_error_count=len(result.get("errors", [])),
        )
        return result

    @staticmethod
    @trace_function(span_name="validate_build_response")
    def _build_validation_response(
        result: Dict[str, Any],
        repo_root: Path,
    ) -> ValidationResponse:
        """Convert serializer output to external ValidationResponse schema."""
        response = ValidationService._build_response(result, repo_root=repo_root)
        add_span_attributes(
            valid=response.valid,
            error_count=response.summary.error_count,
            warning_count=response.summary.warning_count,
        )
        return response

    @staticmethod
    def get_sdk_version_from_headers(headers: Mapping[str, str]) -> Optional[str]:
        """Extract SDK version from request headers."""
        return headers.get(ValidationService.SDK_VERSION_HEADER)

    @staticmethod
    def validate_sdk_version(sdk_version: Optional[str]) -> None:
        """Validate client SDK version against supported min/max bounds."""
        if not sdk_version:
            raise HTTPException(
                status_code=400,
                detail=f"Missing SDK version. Provide header {ValidationService.SDK_VERSION_HEADER}.",
            )

        parsed_version = ValidationService._extract_and_parse_semver(sdk_version)
        min_version = ValidationService._extract_and_parse_semver(MIN_SUPPORTED_SDK_VERSION)
        max_version = ValidationService._extract_and_parse_semver(MAX_SUPPORTED_SDK_VERSION)

        if parsed_version < min_version:
            raise HTTPException(
                status_code=426,
                detail=(
                    "Unsupported SDK version: "
                    f"{sdk_version}. Minimum supported version is {MIN_SUPPORTED_SDK_VERSION}."
                ),
            )

        if parsed_version > max_version:
            raise HTTPException(
                status_code=426,
                detail=(
                    "Unsupported SDK version: "
                    f"{sdk_version}. Maximum supported version is {MAX_SUPPORTED_SDK_VERSION}."
                ),
            )

    @staticmethod
    def _extract_and_parse_semver(version_text: str) -> Tuple[int, int, int]:
        """Extract and parse a semantic version into a comparable tuple."""
        match = re.search(r"v?(\d+)\.(\d+)\.(\d+)", version_text)
        if not match:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid SDK version format: {version_text}",
            )

        return (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    
    @staticmethod
    def _extract_tarball(content: bytes, dest_path: Path) -> None:
        """
        Extract tarball with security checks.
        
        Args:
            content: Tarball bytes
            dest_path: Destination directory
            
        Raises:
            HTTPException: For corrupt or malicious tarballs
        """
        # Endpoint contract accepts gzip-compressed tarballs only (tar.gz).
        # Return a clearer error for other archive formats.
        if ValidationService._looks_like_unsupported_tar_format(content):
            raise HTTPException(
                status_code=422,
                detail="Unsupported tarball format. Expected gzip-compressed tarball (.tar.gz).",
            )

        try:
            with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as tar:
                # Security: stream members incrementally to enforce limits early.
                total_extracted_size = 0
                member_count = 0
                while True:
                    member = tar.next()
                    if member is None:
                        break

                    member_count += 1
                    if member_count > ValidationService.MAX_TAR_MEMBERS:
                        raise HTTPException(
                            status_code=422,
                            detail=(
                                "Invalid tarball: too many entries "
                                f"({member_count} > {ValidationService.MAX_TAR_MEMBERS})"
                            ),
                        )

                    member_path = PurePosixPath(member.name)
                    if member_path.is_absolute() or ".." in member_path.parts:
                        raise HTTPException(
                            status_code=422,
                            detail=f"Invalid tarball: contains unsafe path '{member.name}'"
                        )

                    if member.isfile():
                        total_extracted_size += member.size
                        if total_extracted_size > ValidationService.MAX_EXTRACTED_SIZE:
                            raise HTTPException(
                                status_code=422,
                                detail=(
                                    "Invalid tarball: extracted content too large "
                                    f"({total_extracted_size} bytes > {ValidationService.MAX_EXTRACTED_SIZE} bytes)"
                                ),
                            )

                    # Security: Extract only regular files/directories
                    # (blocks symlinks, hardlinks, devices) via filter="data".
                    tar.extract(member, path=dest_path, filter="data")
        except tarfile.FilterError as e:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid tarball: contains blocked member type ({str(e)})"
            )
        except tarfile.TarError as e:
            raise HTTPException(
                status_code=422,
                detail=f"Corrupt tarball: {str(e)}"
            )

    @staticmethod
    def _looks_like_unsupported_tar_format(content: bytes) -> bool:
        """Detect common non-gzip tar formats to improve error messages."""
        if len(content) < 6:
            return False

        # bzip2 magic: BZh
        if content.startswith(b"BZh"):
            return True

        # xz magic: FD 37 7A 58 5A 00
        if content.startswith(b"\xfd7zXZ\x00"):
            return True

        # Plain tar typically has "ustar" at offset 257.
        if len(content) >= 262 and content[257:262] == b"ustar":
            return True

        return False
    
    @staticmethod
    def _build_response(
        result: Dict[str, Any],
        repo_root: Optional[Path] = None,
    ) -> ValidationResponse:
        """
        Transform RepoSerializer result to ValidationResponse.
        
        RepoSerializer error format:
        {
            "type": "agent" | "shared_code" | "shared_policy" | "test_case",
            "path": "agents/my-agent/agent.yaml",  # Full path as string
            "error": "agent.yaml not found in agents/my-agent"  # Exception message
        }
        
        Args:
            result: RepoSerializer output with entities and errors
            repo_root: Optional extracted repo root used to convert absolute
                error paths into repo-relative paths
            
        Returns:
            ValidationResponse with structured diagnostics
        """
        errors = []
        
        # Transform RepoSerializer errors to Diagnostic format
        for error_dict in result.get("errors", []):
            file_path = ValidationService._sanitize_error_path(
                error_dict["path"], repo_root=repo_root
            )
            error_message = ValidationService._sanitize_error_path_in_message(
                error_dict["error"],
                original_path=error_dict["path"],
                sanitized_path=file_path,
                repo_root=repo_root,
            )
            errors.append(Diagnostic(
                file=file_path,
                line=None,  # RepoSerializer doesn't track line numbers
                column=None,
                severity="error",
                message=error_message,
                code="validation-error",
                type=error_dict["type"],  # Entity type: agent, shared_policy, etc.
            ))
        
        summary = ValidationSummary(
            error_count=len(errors),
            warning_count=0,  # Reserved for future use
            agents=len(result.get("agents", [])),
            shared_policies=len(result.get("shared_policies", [])),
            shared_code=len(result.get("shared_code", [])),
            test_cases=len(result.get("test_cases", [])),
        )
        
        return ValidationResponse(
            valid=len(errors) == 0,
            diagnostics={
                "errors": errors,
                "warnings": [],  # Reserved for future use
            },
            summary=summary,
        )

    @staticmethod
    def _sanitize_error_path(error_path: str, repo_root: Optional[Path] = None) -> str:
        """Return a client-safe, repo-relative path when possible."""
        normalized = str(error_path).replace("\\", "/")
        path_obj = Path(normalized)

        if repo_root is not None:
            try:
                return str(path_obj.relative_to(repo_root)).replace("\\", "/")
            except ValueError:
                pass

        # Best-effort fallback for temp extraction paths like /tmp/giga_validate_xxx/...
        parts = PurePosixPath(normalized).parts
        for index, part in enumerate(parts):
            if part.startswith("giga_validate_"):
                relative_parts = parts[index + 1 :]
                if relative_parts:
                    return "/".join(relative_parts)

        # Avoid exposing absolute server filesystem paths.
        if PurePosixPath(normalized).is_absolute():
            return Path(normalized).name

        return normalized

    @staticmethod
    def _sanitize_error_path_in_message(
        error_message: str,
        original_path: str,
        sanitized_path: str,
        repo_root: Optional[Path] = None,
    ) -> str:
        """Replace raw error paths in messages with sanitized paths."""
        normalized_message = str(error_message).replace("\\", "/")
        normalized_original_path = str(original_path).replace("\\", "/")
        normalized_sanitized_path = str(sanitized_path).replace("\\", "/")

        # Remove any repo_root prefix from every path in the message, not only
        # the specific original_path. This prevents leaking temp extraction paths.
        if repo_root is not None:
            normalized_repo_root = str(repo_root).replace("\\", "/").rstrip("/")
            normalized_message = normalized_message.replace(
                f"{normalized_repo_root}/", ""
            )
            if normalized_message == normalized_repo_root:
                normalized_message = "."

        if normalized_original_path and normalized_original_path in normalized_message:
            return normalized_message.replace(
                normalized_original_path,
                normalized_sanitized_path,
            )

        return normalized_message
