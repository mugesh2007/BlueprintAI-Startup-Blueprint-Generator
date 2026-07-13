"""
cos_storage.py — IBM Cloud Object Storage helper
Uploads and downloads files to/from a COS bucket so they survive
Render's ephemeral filesystem across deploys and restarts.

Required environment variables (set in Render dashboard):
    COS_API_KEY         — apikey from COS service credentials
    COS_INSTANCE_ID     — resource_instance_id from COS service credentials
    COS_ENDPOINT        — e.g. https://s3.eu-gb.cloud-object-storage.appdomain.cloud
    COS_BUCKET          — bucket name, e.g. startup-blueprint-uploads
    USE_COS             — set to "true" to enable (any other value = disabled)
"""

import os
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
#  Lazy client — only import ibm_boto3 if COS is actually enabled
# ---------------------------------------------------------------------------
_client = None


def is_enabled() -> bool:
    """Return True only when all 4 COS env vars are present and USE_COS=true."""
    return (
        os.getenv("USE_COS", "").lower() == "true"
        and bool(os.getenv("COS_API_KEY"))
        and bool(os.getenv("COS_INSTANCE_ID"))
        and bool(os.getenv("COS_ENDPOINT"))
        and bool(os.getenv("COS_BUCKET"))
    )


def _get_client():
    """Return a cached ibm_boto3 S3 client."""
    global _client
    if _client is not None:
        return _client
    try:
        import ibm_boto3
        from ibm_botocore.client import Config

        _client = ibm_boto3.client(
            "s3",
            ibm_api_key_id=os.getenv("COS_API_KEY"),
            ibm_service_instance_id=os.getenv("COS_INSTANCE_ID"),
            config=Config(signature_version="oauth"),
            endpoint_url=os.getenv("COS_ENDPOINT"),
        )
        logger.info("IBM COS client ready.")
    except Exception as e:
        logger.error("COS client init failed: %s", e)
        _client = None
    return _client


# ---------------------------------------------------------------------------
#  Public API
# ---------------------------------------------------------------------------

def upload_file(local_path: str, cos_key: str) -> bool:
    """
    Upload *local_path* to the COS bucket under *cos_key*.
    Returns True on success, False on failure.
    Silently skips if COS is not enabled.
    """
    if not is_enabled():
        return False
    client = _get_client()
    if client is None:
        return False
    try:
        bucket = os.getenv("COS_BUCKET")
        client.upload_file(local_path, bucket, cos_key)
        logger.info("COS upload OK: %s → %s/%s", local_path, bucket, cos_key)
        return True
    except Exception as e:
        logger.error("COS upload failed [%s]: %s", cos_key, e)
        return False


def download_file(cos_key: str, local_path: str) -> bool:
    """
    Download *cos_key* from COS to *local_path*.
    Returns True on success, False on failure / not enabled.
    """
    if not is_enabled():
        return False
    client = _get_client()
    if client is None:
        return False
    try:
        Path(local_path).parent.mkdir(parents=True, exist_ok=True)
        bucket = os.getenv("COS_BUCKET")
        client.download_file(bucket, cos_key, local_path)
        logger.info("COS download OK: %s/%s → %s", bucket, cos_key, local_path)
        return True
    except Exception as e:
        logger.error("COS download failed [%s]: %s", cos_key, e)
        return False


def list_files(prefix: str = "") -> list:
    """Return a list of COS object keys under *prefix*."""
    if not is_enabled():
        return []
    client = _get_client()
    if client is None:
        return []
    try:
        bucket = os.getenv("COS_BUCKET")
        resp = client.list_objects_v2(Bucket=bucket, Prefix=prefix)
        return [obj["Key"] for obj in resp.get("Contents", [])]
    except Exception as e:
        logger.error("COS list failed: %s", e)
        return []


def delete_file(cos_key: str) -> bool:
    """Delete *cos_key* from COS bucket."""
    if not is_enabled():
        return False
    client = _get_client()
    if client is None:
        return False
    try:
        client.delete_object(Bucket=os.getenv("COS_BUCKET"), Key=cos_key)
        logger.info("COS delete OK: %s", cos_key)
        return True
    except Exception as e:
        logger.error("COS delete failed [%s]: %s", cos_key, e)
        return False
