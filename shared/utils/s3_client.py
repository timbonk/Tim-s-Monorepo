"""Async S3 client for uploading files and generating presigned URLs."""

import asyncio
import logging
from io import BytesIO
from typing import BinaryIO, Union, Optional, Dict, Any

import boto3
from botocore.exceptions import NoCredentialsError, ClientError

from .vault import get_secret

logger = logging.getLogger(__name__)

_aws_region = None


def _get_aws_region() -> str:
    """Lazily get AWS region from secrets."""
    global _aws_region
    if _aws_region is None:
        _aws_region = get_secret('AWS_DEFAULT_REGION')
    return _aws_region


class S3Client:
    """S3 client abstraction with both sync and async methods for S3 operations. Async methods use
    thread pools to avoid blocking. Connects to AWS using default configured credentials.
    """

    def __init__(self, bucket_name: str):
        self.client = boto3.client(
            's3',
            region_name=_get_aws_region()
        )
        self.bucket_name = bucket_name

    @property
    def url_prefix(self) -> str:
        """Get the S3 URL prefix for the bucket."""
        return f"https://{self.bucket_name}.s3.{_get_aws_region()}.amazonaws.com/"

    # =========================================================================
    # PUBLIC SYNC METHODS
    # =========================================================================

    def upload_file_sync(
        self, file: BinaryIO, filename: str, *, public: bool = True, extra_args: Optional[Dict[str, Any]] = None
    ) -> str:
        """Upload a file to S3 and return the URL (sync version).

        Args:
            file: File-like object to upload
            filename: S3 object key (path in bucket)
            public: If True, set public-read ACL. If False, private.
            extra_args: Optional dict of extra arguments to pass to upload_fileobj.
                       If provided, overrides default ACL behavior.

        Returns:
            S3 URL for the uploaded object
        """
        return self._upload_file_sync(file, filename, public, extra_args)

    def upload_bytes_sync(self, data: bytes, key: str, content_type: str) -> str:
        """Upload bytes to S3 with private ACL and server-side encryption (sync version).

        Args:
            data: Raw bytes to upload
            key: S3 object key (path in bucket)
            content_type: MIME type (e.g., "image/jpeg", "image/png")

        Returns:
            Canonical HTTPS S3 URL with region
        """
        return self._upload_bytes_sync(data, key, content_type)

    def get_presigned_url_sync(self, object_url: str, expires_in: int = 3600) -> str:
        """Generate a presigned URL for an S3 object (sync version).

        Args:
            object_url: The S3 object URL to generate a presigned URL for
            expires_in: URL expiration time in seconds (default 1 hour)

        Returns:
            Presigned URL string, or empty string if object not found or error
        """
        return self._get_presigned_url_sync(object_url, expires_in)

    def put_object_sync(
        self,
        body: Union[str, bytes],
        key: str,
        *,
        content_type: Optional[str] = None,
        kms_key_id: Optional[str] = None,
    ) -> str:
        """Upload data directly to S3 using put_object (sync version).

        Args:
            body: Data to upload (string or bytes)
            key: S3 object key (path in bucket)
            content_type: Optional MIME type (e.g., "application/json", "audio/mp4")
            kms_key_id: Optional KMS key ARN. If provided, uses "aws:kms" encryption.

        Returns:
            S3 URL for the uploaded object
        """
        return self._put_object_sync(body, key, content_type, kms_key_id)

    def generate_presigned_post_sync(
        self,
        key: str,
        *,
        expires_in: int = 600,
        content_type: Optional[str] = None,
        max_file_size: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Generate a presigned POST URL for client-side uploads (sync version).

        Args:
            key: S3 object key (path in bucket)
            expires_in: URL expiration time in seconds (default 10 minutes)
            content_type: Optional MIME type - adds Content-Type condition and field
            max_file_size: Optional maximum file size in bytes - adds content-length-range condition

        Returns:
            Dict with 'url' and 'fields' keys for FormData upload
        """
        return self._generate_presigned_post_sync(key, expires_in, content_type, max_file_size)

    def get_object_sync(self, key: str) -> bytes:
        """Download an object from S3 (sync version).

        Args:
            key: S3 object key (path in bucket)

        Returns:
            Object content as bytes
        """
        return self._get_object_sync(key)

    def copy_object_sync(
        self, source_key: str, dest_key: str, *, content_type: Optional[str] = None
    ) -> str:
        """Copy an object within S3 (sync version).

        Args:
            source_key: Source S3 object key
            dest_key: Destination S3 object key
            content_type: Optional MIME type for destination object

        Returns:
            S3 URL for the copied object at the destination key
        """
        return self._copy_object_sync(source_key, dest_key, content_type)

    def delete_object_sync(self, key: str) -> None:
        """Delete an object from S3 (sync version).

        Args:
            key: S3 object key (path in bucket)
        """
        self._delete_object_sync(key)

    def put_bucket_lifecycle_configuration_sync(self, lifecycle_configuration: Dict[str, Any]) -> None:
        """Configure bucket lifecycle policy (sync version).

        Args:
            lifecycle_configuration: Lifecycle configuration dict with 'Rules' key
        """
        self._put_bucket_lifecycle_configuration_sync(lifecycle_configuration)
    
    # =========================================================================
    # PUBLIC ASYNC METHODS
    # =========================================================================

    async def upload_bytes(self, data: bytes, key: str, content_type: str) -> str:
        """Upload bytes to S3 with private ACL and server-side encryption.

        Args:
            data: Raw bytes to upload
            key: S3 object key (path in bucket)
            content_type: MIME type (e.g., "image/jpeg", "image/png")

        Returns:
            Canonical HTTPS S3 URL with region
        """
        return await asyncio.to_thread(self._upload_bytes_sync, data, key, content_type)

    async def get_presigned_url(self, object_url: str, expires_in: int = 3600) -> str:
        """Generate a presigned URL for an S3 object.

        Args:
            object_url: The S3 object URL to generate a presigned URL for
            expires_in: URL expiration time in seconds (default 1 hour)

        Returns:
            Presigned URL string, or empty string if object not found or error
        """
        return await asyncio.to_thread(self._get_presigned_url_sync, object_url, expires_in)

    async def put_object(
        self,
        body: Union[str, bytes],
        key: str,
        *,
        content_type: Optional[str] = None,
        kms_key_id: Optional[str] = None,
    ) -> str:
        """Upload data directly to S3 using put_object.

        Args:
            body: Data to upload (string or bytes)
            key: S3 object key (path in bucket)
            content_type: Optional MIME type (e.g., "application/json", "audio/mp4")
            kms_key_id: Optional KMS key ARN. If provided, uses "aws:kms" encryption.

        Returns:
            S3 URL for the uploaded object
        """
        return await asyncio.to_thread(self._put_object_sync, body, key, content_type, kms_key_id)

    async def generate_presigned_post(
        self,
        key: str,
        *,
        expires_in: int = 600,
        content_type: Optional[str] = None,
        max_file_size: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Generate a presigned POST URL for client-side uploads.

        Args:
            key: S3 object key (path in bucket)
            expires_in: URL expiration time in seconds (default 10 minutes)
            content_type: Optional MIME type - adds Content-Type condition and field
            max_file_size: Optional maximum file size in bytes - adds content-length-range condition

        Returns:
            Dict with 'url' and 'fields' keys for FormData upload
        """
        return await asyncio.to_thread(
            self._generate_presigned_post_sync, key, expires_in, content_type, max_file_size
        )

    async def upload_file(
        self, file: BinaryIO, filename: str, *, public: bool = True, extra_args: Optional[Dict[str, Any]] = None
    ) -> str:
        """Upload a file to S3 and return the URL.

        Args:
            file: File-like object to upload
            filename: S3 object key (path in bucket)
            public: If True, set public-read ACL. If False, private.
            extra_args: Optional dict of extra arguments to pass to upload_fileobj.
                       If provided, overrides default ACL behavior.

        Returns:
            S3 URL for the uploaded object
        """
        return await asyncio.to_thread(self._upload_file_sync, file, filename, public, extra_args)

    async def get_object(self, key: str) -> bytes:
        """Download an object from S3.

        Args:
            key: S3 object key (path in bucket)

        Returns:
            Object content as bytes
        """
        return await asyncio.to_thread(self._get_object_sync, key)

    async def copy_object(self, source_key: str, dest_key: str, *, content_type: Optional[str] = None) -> str:
        """Copy an object within S3.

        Args:
            source_key: Source S3 object key
            dest_key: Destination S3 object key
            content_type: Optional MIME type for destination object

        Returns:
            S3 URL for the copied object
        """
        return await asyncio.to_thread(self._copy_object_sync, source_key, dest_key, content_type)

    async def delete_object(self, key: str) -> None:
        """Delete an object from S3.

        Args:
            key: S3 object key (path in bucket)
        """
        return await asyncio.to_thread(self._delete_object_sync, key)
    
    # =========================================================================
    # PRIVATE SYNC METHODS (used by async wrappers)
    # =========================================================================

    def _upload_file_sync(
        self, file: BinaryIO, filename: str, public: bool, extra_args: Optional[Dict[str, Any]] = None
    ) -> str:
        """Sync implementation of upload_file."""
        try:
            if extra_args is None:
                extra_args = {'ACL': 'public-read'} if public else {'ACL': 'private'}
            self.client.upload_fileobj(file, self.bucket_name, filename, ExtraArgs=extra_args)
            return f"{self.url_prefix}{filename}"
        except NoCredentialsError:
            logger.error("AWS credentials not available")
            raise Exception("Error uploading file: AWS credentials not found")
        except Exception as e:
            logger.error(f"Error uploading file to S3: {e}")
            raise Exception(f"Error uploading file: {e}")

    def _upload_bytes_sync(self, data: bytes, key: str, content_type: str) -> str:
        """Sync implementation of upload_bytes."""
        try:
            self.client.upload_fileobj(
                BytesIO(data),
                self.bucket_name,
                key,
                ExtraArgs={
                    'ACL': 'private',
                    'ContentType': content_type,
                    'ServerSideEncryption': 'AES256'
                }
            )
            return f"{self.url_prefix}{key}"
        except NoCredentialsError:
            logger.error("AWS credentials not available")
            raise Exception("Error uploading to S3: AWS credentials not found")
        except Exception as e:
            logger.error(f"Error uploading to S3: {e}")
            raise Exception(f"Error uploading to S3: {e}")

    def _get_presigned_url_sync(self, object_url: str, expires_in: int) -> str:
        """Sync implementation of get_presigned_url."""
        if not object_url:
            return ""

        clean_object_url = object_url.strip()

        if not clean_object_url.startswith(self.url_prefix):
            logger.warning(f"URL does not match bucket prefix: {clean_object_url}")
            return ""

        object_key = clean_object_url[len(self.url_prefix):]

        # Verify object exists
        try:
            self.client.head_object(Bucket=self.bucket_name, Key=object_key)
        except self.client.exceptions.ClientError as e:
            logger.warning(f"Object not found in S3: {object_key} - {e}")
            return ""

        # Generate presigned URL
        try:
            return self.client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket_name, "Key": object_key},
                ExpiresIn=expires_in,
            )
        except Exception as e:
            logger.error(f"Error generating presigned URL for {object_key}: {e}")
            return ""

    def _put_object_sync(
        self,
        body: Union[str, bytes],
        key: str,
        content_type: Optional[str],
        kms_key_id: Optional[str],
    ) -> str:
        """Sync implementation of put_object."""
        try:
            # Convert string to bytes if needed
            if isinstance(body, str):
                body_bytes = body.encode('utf-8')
            else:
                body_bytes = body

            put_kwargs: Dict[str, Any] = {
                "Bucket": self.bucket_name,
                "Key": key,
                "Body": body_bytes,
            }

            if content_type:
                put_kwargs["ContentType"] = content_type

            if kms_key_id:
                put_kwargs["ServerSideEncryption"] = "aws:kms"
                put_kwargs["SSEKMSKeyId"] = kms_key_id

            self.client.put_object(**put_kwargs)
            return f"{self.url_prefix}{key}"
        except NoCredentialsError:
            logger.error("AWS credentials not available")
            raise Exception("Error uploading to S3: AWS credentials not found")
        except Exception as e:
            logger.error(f"Error uploading to S3: {e}")
            raise Exception(f"Error uploading to S3: {e}")

    def _generate_presigned_post_sync(
        self,
        key: str,
        expires_in: int,
        content_type: Optional[str],
        max_file_size: Optional[int],
    ) -> Dict[str, Any]:
        """Sync implementation of generate_presigned_post."""
        try:
            # Build conditions
            conditions = [{"Access-Control-Allow-Origin": "*"}]
            if max_file_size:
                conditions.append(["content-length-range", 0, max_file_size])
            if content_type:
                conditions.append({"Content-Type": content_type})

            response = self.client.generate_presigned_post(
                Bucket=self.bucket_name,
                Key=key,
                Conditions=conditions,
                ExpiresIn=expires_in,
            )

            # Always add CORS header to fields
            response['fields']['Access-Control-Allow-Origin'] = '*'

            # Add Content-Type to fields if specified
            if content_type:
                response['fields']['Content-Type'] = content_type

            return response
        except Exception as e:
            logger.error(f"Error generating presigned POST URL for {key}: {e}")
            raise Exception(f"Error generating presigned POST URL: {e}")

    def _get_object_sync(self, key: str) -> bytes:
        """Sync implementation of get_object."""
        try:
            response = self.client.get_object(Bucket=self.bucket_name, Key=key)
            return response["Body"].read()
        except NoCredentialsError:
            logger.error("AWS credentials not available")
            raise Exception("Error downloading from S3: AWS credentials not found")
        except ClientError as e:
            # Preserve ClientError for callers that need to check error codes
            logger.error(f"Error downloading from S3: {e}")
            raise
        except Exception as e:
            logger.error(f"Error downloading from S3: {e}")
            raise Exception(f"Error downloading from S3: {e}")

    def _copy_object_sync(self, source_key: str, dest_key: str, content_type: Optional[str]) -> str:
        """Sync implementation of copy_object."""
        try:
            copy_source = {"Bucket": self.bucket_name, "Key": source_key}
            copy_kwargs: Dict[str, Any] = {
                "Bucket": self.bucket_name,
                "CopySource": copy_source,
                "Key": dest_key,
            }
            if content_type:
                copy_kwargs["ContentType"] = content_type

            self.client.copy_object(**copy_kwargs)
            return f"{self.url_prefix}{dest_key}"
        except NoCredentialsError:
            logger.error("AWS credentials not available")
            raise Exception("Error copying object in S3: AWS credentials not found")
        except Exception as e:
            logger.error(f"Error copying object in S3: {e}")
            raise Exception(f"Error copying object in S3: {e}")

    def _delete_object_sync(self, key: str) -> None:
        """Sync implementation of delete_object."""
        try:
            self.client.delete_object(Bucket=self.bucket_name, Key=key)
        except NoCredentialsError:
            logger.error("AWS credentials not available")
            raise Exception("Error deleting object from S3: AWS credentials not found")
        except Exception as e:
            logger.error(f"Error deleting object from S3: {e}")
            raise Exception(f"Error deleting object from S3: {e}")

    def _put_bucket_lifecycle_configuration_sync(self, lifecycle_configuration: Dict[str, Any]) -> None:
        """Sync implementation of put_bucket_lifecycle_configuration."""
        try:
            self.client.put_bucket_lifecycle_configuration(
                Bucket=self.bucket_name,
                LifecycleConfiguration=lifecycle_configuration
            )
        except NoCredentialsError:
            logger.error("AWS credentials not available")
            raise Exception("Error configuring bucket lifecycle: AWS credentials not found")
        except Exception as e:
            logger.error(f"Error configuring bucket lifecycle: {e}")
            raise Exception(f"Error configuring bucket lifecycle: {e}")
