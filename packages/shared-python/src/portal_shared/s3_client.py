import hashlib
import os
from typing import Optional

import boto3
from botocore.client import BaseClient

from portal_shared.config import Settings


def get_s3_client(settings: Settings) -> BaseClient:
    kwargs = {"region_name": settings.aws_region}
    if settings.aws_endpoint_url:
        kwargs["endpoint_url"] = settings.aws_endpoint_url
        # LocalStack accepts any credentials; boto3 still requires them to be set.
        kwargs["aws_access_key_id"] = os.environ.get("AWS_ACCESS_KEY_ID", "test")
        kwargs["aws_secret_access_key"] = os.environ.get("AWS_SECRET_ACCESS_KEY", "test")
    return boto3.client("s3", **kwargs)


def upload_bytes(
    settings: Settings,
    bucket: str,
    key: str,
    data: bytes,
    content_type: str = "application/octet-stream",
) -> str:
    client = get_s3_client(settings)
    client.put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)
    return f"s3://{bucket}/{key}"


def download_bytes(settings: Settings, bucket: str, key: str) -> bytes:
    client = get_s3_client(settings)
    resp = client.get_object(Bucket=bucket, Key=key)
    return resp["Body"].read()


def compute_checksum(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def generate_presigned_upload_url(
    settings: Settings,
    bucket: str,
    key: str,
    expires_in: int = 3600,
) -> str:
    client = get_s3_client(settings)
    return client.generate_presigned_url(
        "put_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires_in,
    )
