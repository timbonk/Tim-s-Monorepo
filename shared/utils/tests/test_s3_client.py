"""
Tests for utils/s3_client.py
"""

from io import BytesIO
from unittest.mock import MagicMock, patch

import pytest


import shared.utils.s3_client as s3_module


@pytest.fixture(autouse=True)
def mock_aws_region():
    """Mock the AWS region for all tests."""
    with patch.object(s3_module, "get_secret", return_value="us-east-1"):
        s3_module._aws_region = None
        yield
        s3_module._aws_region = None


@pytest.fixture
def mock_boto3_client():
    """Create a mock boto3 S3 client."""
    with patch.object(s3_module, "boto3") as mock_boto3:
        mock_client = MagicMock()
        mock_boto3.client.return_value = mock_client
        yield mock_client


class TestS3ClientInit:
    def test_creates_client_with_bucket(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        assert client.bucket_name == "test-bucket"

    def test_url_prefix(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        assert client.url_prefix == "https://test-bucket.s3.us-east-1.amazonaws.com/"


class TestUploadFile:
    @pytest.mark.asyncio
    async def test_upload_file_public(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        file = BytesIO(b"test content")

        result = await client.upload_file(file, "path/to/file.txt", public=True)

        mock_boto3_client.upload_fileobj.assert_called_once()
        call_args = mock_boto3_client.upload_fileobj.call_args
        assert call_args[0][1] == "test-bucket"
        assert call_args[0][2] == "path/to/file.txt"
        assert call_args[1]["ExtraArgs"]["ACL"] == "public-read"
        assert "test-bucket" in result
        assert "path/to/file.txt" in result

    @pytest.mark.asyncio
    async def test_upload_file_private(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        file = BytesIO(b"test content")

        await client.upload_file(file, "path/to/file.txt", public=False)

        call_args = mock_boto3_client.upload_fileobj.call_args
        assert call_args[1]["ExtraArgs"]["ACL"] == "private"

    @pytest.mark.asyncio
    async def test_upload_file_with_extra_args(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        file = BytesIO(b"test content")
        extra_args = {"ContentType": "image/jpeg", "ACL": "public-read"}

        result = await client.upload_file(file, "path/to/file.txt", public=False, extra_args=extra_args)

        mock_boto3_client.upload_fileobj.assert_called_once()
        call_args = mock_boto3_client.upload_fileobj.call_args
        assert call_args[1]["ExtraArgs"]["ContentType"] == "image/jpeg"
        assert call_args[1]["ExtraArgs"]["ACL"] == "public-read"
        assert "test-bucket" in result

    def test_upload_file_sync_with_extra_args(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        file = BytesIO(b"test content")
        extra_args = {"ContentType": "audio/mp4"}

        result = client.upload_file_sync(file, "audio/file.mp4", public=True, extra_args=extra_args)

        mock_boto3_client.upload_fileobj.assert_called_once()
        call_args = mock_boto3_client.upload_fileobj.call_args
        assert call_args[1]["ExtraArgs"]["ContentType"] == "audio/mp4"
        # When extra_args is provided, it's used directly without merging default ACL
        assert "ACL" not in call_args[1]["ExtraArgs"]
        assert "test-bucket" in result


class TestUploadBytes:
    @pytest.mark.asyncio
    async def test_upload_bytes(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        data = b"test image data"

        result = await client.upload_bytes(data, "images/test.jpg", "image/jpeg")

        mock_boto3_client.upload_fileobj.assert_called_once()
        call_args = mock_boto3_client.upload_fileobj.call_args
        assert call_args[0][1] == "test-bucket"
        assert call_args[0][2] == "images/test.jpg"
        assert call_args[1]["ExtraArgs"]["ContentType"] == "image/jpeg"
        assert call_args[1]["ExtraArgs"]["ACL"] == "private"
        assert call_args[1]["ExtraArgs"]["ServerSideEncryption"] == "AES256"


class TestGetPresignedUrl:
    @pytest.mark.asyncio
    async def test_get_presigned_url_success(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.generate_presigned_url.return_value = "https://presigned-url"

        result = await client.get_presigned_url(
            "https://test-bucket.s3.us-east-1.amazonaws.com/path/to/file.txt"
        )

        mock_boto3_client.head_object.assert_called_once()
        mock_boto3_client.generate_presigned_url.assert_called_once()
        assert result == "https://presigned-url"

    @pytest.mark.asyncio
    async def test_get_presigned_url_empty_input(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")

        result = await client.get_presigned_url("")

        assert result == ""
        mock_boto3_client.head_object.assert_not_called()

    @pytest.mark.asyncio
    async def test_get_presigned_url_wrong_bucket(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")

        result = await client.get_presigned_url(
            "https://other-bucket.s3.us-east-1.amazonaws.com/file.txt"
        )

        assert result == ""
        mock_boto3_client.head_object.assert_not_called()

    @pytest.mark.asyncio
    async def test_get_presigned_url_object_not_found(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.exceptions.ClientError = Exception
        mock_boto3_client.head_object.side_effect = Exception("Not found")

        result = await client.get_presigned_url(
            "https://test-bucket.s3.us-east-1.amazonaws.com/missing.txt"
        )

        assert result == ""


class TestPutObject:
    def test_put_object_sync_with_string_body(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        body = '{"key": "value"}'

        result = client.put_object_sync(body, "data.json")

        mock_boto3_client.put_object.assert_called_once()
        call_args = mock_boto3_client.put_object.call_args
        assert call_args[1]["Bucket"] == "test-bucket"
        assert call_args[1]["Key"] == "data.json"
        assert call_args[1]["Body"] == body.encode('utf-8')
        assert "test-bucket" in result
        assert "data.json" in result

    def test_put_object_sync_with_bytes_body(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        body = b"binary data"

        result = client.put_object_sync(body, "data.bin")

        mock_boto3_client.put_object.assert_called_once()
        call_args = mock_boto3_client.put_object.call_args
        assert call_args[1]["Body"] == body
        assert "test-bucket" in result

    def test_put_object_sync_with_content_type(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        body = '{"key": "value"}'

        client.put_object_sync(body, "data.json", content_type="application/json")

        call_args = mock_boto3_client.put_object.call_args
        assert call_args[1]["ContentType"] == "application/json"

    def test_put_object_sync_with_kms_key_id(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        body = b"encrypted data"
        kms_key_id = "arn:aws:kms:us-east-1:123456789012:key/12345678-1234-1234-1234-123456789012"

        client.put_object_sync(body, "encrypted.bin", kms_key_id=kms_key_id)

        call_args = mock_boto3_client.put_object.call_args
        assert call_args[1]["ServerSideEncryption"] == "aws:kms"
        assert call_args[1]["SSEKMSKeyId"] == kms_key_id

    def test_put_object_sync_with_content_type_and_kms(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        body = b"data"
        kms_key_id = "arn:aws:kms:us-east-1:123456789012:key/12345678-1234-1234-1234-123456789012"

        client.put_object_sync(body, "file.bin", content_type="audio/mp4", kms_key_id=kms_key_id)

        call_args = mock_boto3_client.put_object.call_args
        assert call_args[1]["ContentType"] == "audio/mp4"
        assert call_args[1]["ServerSideEncryption"] == "aws:kms"
        assert call_args[1]["SSEKMSKeyId"] == kms_key_id

    def test_put_object_sync_returns_url(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        body = "test"

        result = client.put_object_sync(body, "test.txt")

        assert result == "https://test-bucket.s3.us-east-1.amazonaws.com/test.txt"

    def test_put_object_sync_no_credentials_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        from botocore.exceptions import NoCredentialsError
        mock_boto3_client.put_object.side_effect = NoCredentialsError()

        with pytest.raises(Exception, match="AWS credentials not found"):
            client.put_object_sync("data", "test.txt")

    def test_put_object_sync_general_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.put_object.side_effect = Exception("S3 error")

        with pytest.raises(Exception, match="Error uploading to S3"):
            client.put_object_sync("data", "test.txt")

    @pytest.mark.asyncio
    async def test_put_object_async(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        body = "test data"

        result = await client.put_object(body, "test.txt")

        mock_boto3_client.put_object.assert_called_once()
        assert "test-bucket" in result
        assert "test.txt" in result


class TestGeneratePresignedPost:
    def test_generate_presigned_post_sync_basic(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.generate_presigned_post.return_value = {
            "url": "https://test-bucket.s3.amazonaws.com/",
            "fields": {}
        }

        result = client.generate_presigned_post_sync("file.json")

        mock_boto3_client.generate_presigned_post.assert_called_once()
        call_args = mock_boto3_client.generate_presigned_post.call_args
        assert call_args[1]["Bucket"] == "test-bucket"
        assert call_args[1]["Key"] == "file.json"
        assert call_args[1]["ExpiresIn"] == 600
        conditions = call_args[1]["Conditions"]
        assert {"Access-Control-Allow-Origin": "*"} in conditions
        assert "url" in result
        assert "fields" in result
        assert result["fields"]["Access-Control-Allow-Origin"] == "*"

    def test_generate_presigned_post_sync_with_content_type(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.generate_presigned_post.return_value = {
            "url": "https://test-bucket.s3.amazonaws.com/",
            "fields": {}
        }

        result = client.generate_presigned_post_sync("file.json", content_type="application/json")

        call_args = mock_boto3_client.generate_presigned_post.call_args
        conditions = call_args[1]["Conditions"]
        assert {"Access-Control-Allow-Origin": "*"} in conditions
        assert {"Content-Type": "application/json"} in conditions
        assert result["fields"]["Content-Type"] == "application/json"

    def test_generate_presigned_post_sync_with_max_file_size(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.generate_presigned_post.return_value = {
            "url": "https://test-bucket.s3.amazonaws.com/",
            "fields": {}
        }

        client.generate_presigned_post_sync("file.json", max_file_size=100 * 1024 * 1024)

        call_args = mock_boto3_client.generate_presigned_post.call_args
        conditions = call_args[1]["Conditions"]
        assert {"Access-Control-Allow-Origin": "*"} in conditions
        assert ["content-length-range", 0, 100 * 1024 * 1024] in conditions

    def test_generate_presigned_post_sync_with_both_params(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.generate_presigned_post.return_value = {
            "url": "https://test-bucket.s3.amazonaws.com/",
            "fields": {}
        }

        result = client.generate_presigned_post_sync(
            "file.json", content_type="application/json", max_file_size=50 * 1024 * 1024
        )

        call_args = mock_boto3_client.generate_presigned_post.call_args
        conditions = call_args[1]["Conditions"]
        assert {"Access-Control-Allow-Origin": "*"} in conditions
        assert ["content-length-range", 0, 50 * 1024 * 1024] in conditions
        assert {"Content-Type": "application/json"} in conditions
        assert result["fields"]["Content-Type"] == "application/json"

    def test_generate_presigned_post_sync_cors_header(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.generate_presigned_post.return_value = {
            "url": "https://test-bucket.s3.amazonaws.com/",
            "fields": {}
        }

        result = client.generate_presigned_post_sync("file.json")

        assert result["fields"]["Access-Control-Allow-Origin"] == "*"

    def test_generate_presigned_post_sync_custom_expires_in(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.generate_presigned_post.return_value = {
            "url": "https://test-bucket.s3.amazonaws.com/",
            "fields": {}
        }

        client.generate_presigned_post_sync("file.json", expires_in=3600)

        call_args = mock_boto3_client.generate_presigned_post.call_args
        assert call_args[1]["ExpiresIn"] == 3600

    def test_generate_presigned_post_sync_returns_dict(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.generate_presigned_post.return_value = {
            "url": "https://test-bucket.s3.amazonaws.com/",
            "fields": {"key": "value"}
        }

        result = client.generate_presigned_post_sync("file.json")

        assert isinstance(result, dict)
        assert "url" in result
        assert "fields" in result

    def test_generate_presigned_post_sync_error_handling(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.generate_presigned_post.side_effect = Exception("S3 error")

        with pytest.raises(Exception, match="Error generating presigned POST URL"):
            client.generate_presigned_post_sync("file.json")

    @pytest.mark.asyncio
    async def test_generate_presigned_post_async(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.generate_presigned_post.return_value = {
            "url": "https://test-bucket.s3.amazonaws.com/",
            "fields": {}
        }

        result = await client.generate_presigned_post("file.json")

        mock_boto3_client.generate_presigned_post.assert_called_once()
        assert "url" in result
        assert "fields" in result


class TestGetObject:
    def test_get_object_sync_success(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_body = MagicMock()
        mock_body.read.return_value = b"file content"
        mock_boto3_client.get_object.return_value = {"Body": mock_body}

        result = client.get_object_sync("file.txt")

        assert result == b"file content"
        mock_boto3_client.get_object.assert_called_once_with(Bucket="test-bucket", Key="file.txt")

    def test_get_object_sync_calls_get_object(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_body = MagicMock()
        mock_body.read.return_value = b"data"
        mock_boto3_client.get_object.return_value = {"Body": mock_body}

        client.get_object_sync("path/to/file.txt")

        mock_boto3_client.get_object.assert_called_once_with(Bucket="test-bucket", Key="path/to/file.txt")

    def test_get_object_sync_preserves_client_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        from botocore.exceptions import ClientError
        error_response = {"Error": {"Code": "NoSuchKey", "Message": "Not found"}}
        client_error = ClientError(error_response, "GetObject")
        # Set up the mock to have exceptions.ClientError attribute
        mock_boto3_client.exceptions.ClientError = ClientError
        mock_boto3_client.get_object.side_effect = client_error

        with pytest.raises(ClientError):
            client.get_object_sync("missing.txt")

    def test_get_object_sync_no_credentials_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        from botocore.exceptions import NoCredentialsError
        mock_boto3_client.get_object.side_effect = NoCredentialsError()

        with pytest.raises(Exception, match="AWS credentials not found"):
            client.get_object_sync("file.txt")

    def test_get_object_sync_general_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.get_object.side_effect = Exception("S3 error")

        with pytest.raises(Exception, match="Error downloading from S3"):
            client.get_object_sync("file.txt")

    @pytest.mark.asyncio
    async def test_get_object_async(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_body = MagicMock()
        mock_body.read.return_value = b"async content"
        mock_boto3_client.get_object.return_value = {"Body": mock_body}

        result = await client.get_object("file.txt")

        assert result == b"async content"
        mock_boto3_client.get_object.assert_called_once()


class TestCopyObject:
    def test_copy_object_sync_basic(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")

        result = client.copy_object_sync("source.txt", "dest.txt")

        mock_boto3_client.copy_object.assert_called_once()
        call_args = mock_boto3_client.copy_object.call_args
        assert call_args[1]["Bucket"] == "test-bucket"
        assert call_args[1]["CopySource"] == {"Bucket": "test-bucket", "Key": "source.txt"}
        assert call_args[1]["Key"] == "dest.txt"
        assert "ContentType" not in call_args[1]
        assert result == "https://test-bucket.s3.us-east-1.amazonaws.com/dest.txt"

    def test_copy_object_sync_with_content_type(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")

        result = client.copy_object_sync("source.mp4", "dest.mp4", content_type="audio/mp4")

        call_args = mock_boto3_client.copy_object.call_args
        assert call_args[1]["ContentType"] == "audio/mp4"
        assert "test-bucket" in result
        assert "dest.mp4" in result

    def test_copy_object_sync_returns_url(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")

        result = client.copy_object_sync("source.txt", "dest.txt")

        assert result == "https://test-bucket.s3.us-east-1.amazonaws.com/dest.txt"

    def test_copy_object_sync_correct_params(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")

        client.copy_object_sync("src/file.txt", "dst/file.txt")

        call_args = mock_boto3_client.copy_object.call_args
        assert call_args[1]["CopySource"]["Bucket"] == "test-bucket"
        assert call_args[1]["CopySource"]["Key"] == "src/file.txt"
        assert call_args[1]["Bucket"] == "test-bucket"
        assert call_args[1]["Key"] == "dst/file.txt"

    def test_copy_object_sync_no_credentials_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        from botocore.exceptions import NoCredentialsError
        mock_boto3_client.copy_object.side_effect = NoCredentialsError()

        with pytest.raises(Exception, match="AWS credentials not found"):
            client.copy_object_sync("source.txt", "dest.txt")

    def test_copy_object_sync_general_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.copy_object.side_effect = Exception("S3 error")

        with pytest.raises(Exception, match="Error copying object in S3"):
            client.copy_object_sync("source.txt", "dest.txt")

    @pytest.mark.asyncio
    async def test_copy_object_async(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")

        result = await client.copy_object("source.txt", "dest.txt")

        mock_boto3_client.copy_object.assert_called_once()
        assert "test-bucket" in result
        assert "dest.txt" in result


class TestDeleteObject:
    def test_delete_object_sync_success(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")

        client.delete_object_sync("file.txt")

        mock_boto3_client.delete_object.assert_called_once_with(Bucket="test-bucket", Key="file.txt")

    def test_delete_object_sync_calls_delete_object(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")

        client.delete_object_sync("path/to/file.txt")

        mock_boto3_client.delete_object.assert_called_once_with(Bucket="test-bucket", Key="path/to/file.txt")

    def test_delete_object_sync_no_credentials_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        from botocore.exceptions import NoCredentialsError
        mock_boto3_client.delete_object.side_effect = NoCredentialsError()

        with pytest.raises(Exception, match="AWS credentials not found"):
            client.delete_object_sync("file.txt")

    def test_delete_object_sync_general_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.delete_object.side_effect = Exception("S3 error")

        with pytest.raises(Exception, match="Error deleting object from S3"):
            client.delete_object_sync("file.txt")

    @pytest.mark.asyncio
    async def test_delete_object_async(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")

        await client.delete_object("file.txt")

        mock_boto3_client.delete_object.assert_called_once_with(Bucket="test-bucket", Key="file.txt")


class TestPutBucketLifecycleConfiguration:
    def test_put_bucket_lifecycle_configuration_sync_success(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        lifecycle_config = {
            "Rules": [
                {
                    "ID": "AutoDeleteObjects",
                    "Status": "Enabled",
                    "Filter": {"Prefix": ""},
                    "Expiration": {"Days": 90}
                }
            ]
        }

        client.put_bucket_lifecycle_configuration_sync(lifecycle_config)

        mock_boto3_client.put_bucket_lifecycle_configuration.assert_called_once()
        call_args = mock_boto3_client.put_bucket_lifecycle_configuration.call_args
        assert call_args[1]["Bucket"] == "test-bucket"
        assert call_args[1]["LifecycleConfiguration"] == lifecycle_config

    def test_put_bucket_lifecycle_configuration_sync_correct_params(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        lifecycle_config = {"Rules": [{"ID": "TestRule", "Status": "Enabled"}]}

        client.put_bucket_lifecycle_configuration_sync(lifecycle_config)

        call_args = mock_boto3_client.put_bucket_lifecycle_configuration.call_args
        assert call_args[1]["LifecycleConfiguration"]["Rules"][0]["ID"] == "TestRule"

    def test_put_bucket_lifecycle_configuration_sync_no_credentials_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        from botocore.exceptions import NoCredentialsError
        mock_boto3_client.put_bucket_lifecycle_configuration.side_effect = NoCredentialsError()

        with pytest.raises(Exception, match="AWS credentials not found"):
            client.put_bucket_lifecycle_configuration_sync({"Rules": []})

    def test_put_bucket_lifecycle_configuration_sync_general_error(self, mock_boto3_client):
        client = s3_module.S3Client("test-bucket")
        mock_boto3_client.put_bucket_lifecycle_configuration.side_effect = Exception("S3 error")

        with pytest.raises(Exception, match="Error configuring bucket lifecycle"):
            client.put_bucket_lifecycle_configuration_sync({"Rules": []})
