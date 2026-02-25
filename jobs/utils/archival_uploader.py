import asyncio
import io
import json
import time
from datetime import datetime, timezone
from typing import List, Optional

import boto3
from botocore.exceptions import ClientError
from pydantic import BaseModel, Field
from pydub import AudioSegment
from shared.utils.s3_client import S3Client
from shared.utils.vault import get_secret

from clients.giga_support import giga_support_client
from logger import GlobalLogger
from session_analysis.session_models import Medium

SOURCE_BUCKET = get_secret("CALL_RECORDING_BUCKET_NAME")

S3_CLIENT = boto3.client("s3")


class ArchivalConfig(BaseModel):
    """Where conversation artifacts (audio, transcripts, etc.) are archived for an organisation"""

    bucket_name: str = Field(
        ..., description="Destination bucket name in the client's account"
    )
    path_prefix: str = Field(
        "", description="Optional folder prefix inside the bucket, e.g. 'archival/'"
    )
    chat_path_prefix: Optional[str] = Field(
        None,
        description="Optional folder prefix for chat sessions. Falls back to path_prefix if not set."
    )
    is_active: bool = Field(
        False, description="Whether this archival target is currently in use"
    )
    role_arn: Optional[str] = Field(
        None,
        description="ARN of the IAM role we should assume when writing to the bucket (if applicable)",
    )
    external_id: Optional[str] = Field(
        None,
        description="External ID to use when assuming the customer's cross-account role",
    )
    kms_key_arn: Optional[str] = Field(None, description="KMS key ARN for the bucket")


def _get_s3_client(archival_cfg: ArchivalConfig):
    """Return an S3 client, assuming the customer's role if specified."""
    if archival_cfg.role_arn:
        try:
            sts = boto3.client("sts")
            assume_args = {
                "RoleArn": archival_cfg.role_arn,
                "RoleSessionName": "gigaml-archival",
            }
            if archival_cfg.external_id:
                assume_args["ExternalId"] = archival_cfg.external_id

            creds = sts.assume_role(**assume_args)["Credentials"]

            return boto3.client(
                "s3",
                aws_access_key_id=creds["AccessKeyId"],
                aws_secret_access_key=creds["SecretAccessKey"],
                aws_session_token=creds["SessionToken"],
            )
        except Exception as e:
            GlobalLogger.error(
                f"Failed to assume customer archival role - error: {str(e)}, role_arn: {archival_cfg.role_arn}"
            )
            # Fall back to ambient creds – might still work if bucket is same account
    return S3_CLIENT


async def _get_active_archival_configs(org_id: str) -> List[ArchivalConfig]:
    data = await giga_support_client.get_org_config(org_id=org_id)
    cfgs = data.get("config_data", {}).get("archival_configs", [])
    active = [ArchivalConfig(**cfg) for cfg in cfgs if cfg.get("is_active")]
    return active

async def _copy_recording_to_customer(s3, cfg: ArchivalConfig, source_key: str, dest_key: str, is_dev: bool = False):
    """Download the recording from our bucket, convert it to mp3, and upload it to the customer's bucket with retry logic."""
    # Custom retry logic for NoSuchKey errors (similar to redact_audio_deepgram)
    max_wait_time = 180  # 3 minutes total
    wait_interval = 30  # 30 seconds between attempts
    total_waited = 0

    s3_client = S3Client(bucket_name=SOURCE_BUCKET)
    while total_waited < max_wait_time:
        try:
            # Attempt to fetch the recording from our bucket
            mp4_body = s3_client.get_object_sync(key=source_key)

            # Convert MP4 to MP3 in memory
            mp4_buffer = io.BytesIO(mp4_body)
            audio = AudioSegment.from_file(mp4_buffer, format="mp4")
            
            mp3_buffer = io.BytesIO()
            audio.export(mp3_buffer, format="mp3")
            mp3_buffer.seek(0)  # Rewind buffer for reading

            # Override bucket name in development environment
            if is_dev:
                cfg.bucket_name = "cb-gigaml-call-artifacts-dev"

            # Use a direct PutObject to avoid multipart uploads entirely, which
            # sidesteps the additional kms:Decrypt permission requirement.
            put_kwargs = {
                "Bucket": cfg.bucket_name,
                "Key": dest_key,
                "Body": mp3_buffer.getvalue(),
                "ContentType": "audio/mp3",
            }
            if cfg.kms_key_arn:
                put_kwargs["ServerSideEncryption"] = "aws:kms"
                put_kwargs["SSEKMSKeyId"] = cfg.kms_key_arn

            if is_dev:
                put_kwargs["SSEKMSKeyId"] = "arn:aws:kms:us-east-1:700773733825:key/ad3be112-0d50-4485-8b2a-409ba8c0b765"

            s3.put_object(**put_kwargs)

            GlobalLogger.info(
                f"Copied and converted recording to customer bucket - bucket: {cfg.bucket_name}, key: {dest_key}, retry_time: {total_waited}"
            )
            return  # Success, exit the function

        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "")

            if error_code == "NoSuchKey":
                if total_waited == 0:
                    GlobalLogger.info(
                        f"Recording not yet available at {source_key}, starting retry with backoff"
                    )

                if total_waited >= max_wait_time:
                    GlobalLogger.error(
                        f"Recording not found at {source_key} after {max_wait_time} seconds - bucket: {cfg.bucket_name}, source_key: {source_key}"
                    )
                    raise

                # Wait before retrying – use asyncio.sleep to avoid blocking event loop
                await asyncio.sleep(wait_interval)
                total_waited += wait_interval

            else:
                # For other S3 errors, don't retry
                GlobalLogger.error(
                    f"Copy recording failed with non-retryable error - bucket: {cfg.bucket_name}, error: {str(e)}, error_code: {error_code}"
                )
                raise

        except Exception as e:
            # For unexpected errors, don't retry
            GlobalLogger.error(
                f"Copy recording failed with unexpected error - bucket: {cfg.bucket_name}, error: {str(e)}"
            )
            raise


def _upload_call_data(s3, cfg: ArchivalConfig, dest_key: str, call_data: dict, is_dev: bool = False):
    """Upload call data to the customer's bucket as events.json."""

    if is_dev:
        # override bucket name for dev 
        cfg.bucket_name = "cb-gigaml-call-artifacts-dev"

    body = json.dumps(call_data).encode()

    put_kwargs = {
        "Bucket": cfg.bucket_name,
        "Key": dest_key,
        "Body": body,
        "ContentType": "application/json",
    }
    if cfg.kms_key_arn:
        put_kwargs["ServerSideEncryption"] = "aws:kms"
        put_kwargs["SSEKMSKeyId"] = cfg.kms_key_arn

    if is_dev:
        put_kwargs["SSEKMSKeyId"] = "arn:aws:kms:us-east-1:700773733825:key/ad3be112-0d50-4485-8b2a-409ba8c0b765"

    s3.put_object(**put_kwargs)
    GlobalLogger.info(
        f"Uploaded call data - bucket: {cfg.bucket_name}, key: {dest_key}"
    )


def _get_default_kms_key_from_bucket(s3, bucket_name: str) -> Optional[str]:
    """
    Fetches the default SSE-KMS key ARN from a given S3 bucket's encryption configuration.

    Args:
        s3: The Boto3 S3 client to use for the request.
        bucket_name: The name of the S3 bucket.

    Returns:
        The KMS key ARN if found, otherwise None.
    """
    try:
        GlobalLogger.info(f"No KMS key in config, fetching default from bucket: {bucket_name}")
        encryption_config = s3.get_bucket_encryption(Bucket=bucket_name)
        sse_config = encryption_config.get("ServerSideEncryptionConfiguration", {})
        
        for rule in sse_config.get("Rules", []):
            sse_default = rule.get("ApplyServerSideEncryptionByDefault", {})
            if sse_default.get("SSEAlgorithm") == "aws:kms" and sse_default.get("KMSMasterKeyID"):
                key_arn = sse_default["KMSMasterKeyID"]
                GlobalLogger.info(f"Found default KMS key ARN for bucket {bucket_name}: {key_arn}")
                return key_arn
    
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code")
        if error_code == "ServerSideEncryptionConfigurationNotFoundError":
            GlobalLogger.info(f"No default bucket encryption found for {bucket_name}")
        else:
            GlobalLogger.warning(
                f"Failed to get bucket encryption for {bucket_name} - error: {str(e)}. "
                "This may be due to missing IAM permissions (s3:GetEncryptionConfiguration)."
            )
    except Exception as e:
        GlobalLogger.error(f"An unexpected error occurred while fetching bucket encryption for {bucket_name}: {e}")
        
    return None

async def upload_archival(org_id: str, ticket_id: str, external_id: str, call_data: dict, medium: Medium, is_dev: bool = False):
    """
    Upload call data and recording to customer archival buckets.

    Args:
        org_id: Organization ID
        ticket_id: Ticket/call ID
        call_data: Complete call document from Elasticsearch
        medium: The ticket medium (CHAT or CALL)
        is_dev: Whether this is a dev environment

    Returns:
        dict: Status of the archival operation
    """

    GlobalLogger.info(
        f"Upload archival started - org_id: {org_id}, ticket_id: {ticket_id}"
    )

    active_cfgs: List[ArchivalConfig] = await _get_active_archival_configs(org_id)
    if not active_cfgs:
        GlobalLogger.info(
            f"No active archival configs – nothing to do - org_id: {org_id}"
        )
        return {"status": "no_active_config"}

    source_key = f"{ticket_id}-recording.mp4"

    current_time = int(time.time())
    # Extract date from call data
    try:
        current_time = int(call_data.get("created_at") / 1000)
    except Exception as e:
        GlobalLogger.error(f"Error getting timestamp from call data: {e}")

    call_date = datetime.fromtimestamp(current_time, timezone.utc)
    # Format date as YYYY/MM/DD
    date_path = call_date.strftime("%Y/%m/%d")
    # Format timestamp as ISO 8601 with Z suffix
    iso_z = call_date.isoformat(timespec="seconds").replace("+00:00", "Z")

    for cfg in active_cfgs:
        # Assume any required customer role only once per config – re-use the same
        # S3 client for both the JSON upload and the recording copy to avoid the
        # cost of multiple STS AssumeRole calls.
        s3 = _get_s3_client(cfg)

        if not cfg.kms_key_arn:
            default_key_arn = _get_default_kms_key_from_bucket(s3, cfg.bucket_name)
            if default_key_arn:
                cfg.kms_key_arn = default_key_arn

        # Build path: {path_prefix}/YYYY/MM/DD/external_conversation_id/
        if medium == Medium.CHAT and cfg.chat_path_prefix:
            base_prefix = cfg.chat_path_prefix
        else:
            base_prefix = cfg.path_prefix
        prefix = f"{base_prefix.rstrip('/')}/{date_path}"

        # Upload with descriptive filenames
        if medium == Medium.CHAT and org_id == "3e992681-2d7d-4a60-a968-37285c0314c7":# specific to coinbase prod
            events_key = f"{prefix}/{external_id}_chat_{iso_z}.json"
        else:
            events_key = f"{prefix}/{external_id}_analysis_{iso_z}.json"
        recording_key = f"{prefix}/{external_id}_call_recording_{iso_z}.mp3"

        _upload_call_data(s3, cfg, events_key, call_data, is_dev)

        # Only copy recording for voice calls (chat has no audio)
        if medium == Medium.CALL and "messages" in call_data:
            await _copy_recording_to_customer(s3, cfg, source_key, recording_key, is_dev)

    return {"status": "success"}
