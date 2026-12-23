from contextlib import asynccontextmanager
from typing import Protocol

import aioboto3
from botocore.exceptions import BotoCoreError, ClientError

from .config import get_settings
from .exceptions import ProviderError

settings = get_settings()

TEMPLATES_BUCKET = "templates"
DOCUMENTS_BUCKET = "documents"

_session = aioboto3.Session()


class ObjectStore(Protocol):
    async def put(self, bucket: str, key: str, data: bytes, content_type: str) -> None: ...

    async def get(self, bucket: str, key: str) -> bytes: ...

    async def delete(self, bucket: str, key: str) -> None: ...


@asynccontextmanager
async def get_s3_client():
    async with _session.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
    ) as client:
        yield client


class S3ObjectStore:
    async def put(self, bucket: str, key: str, data: bytes, content_type: str) -> None:
        try:
            async with get_s3_client() as client:
                await client.put_object(
                    Bucket=bucket, Key=key, Body=data, ContentType=content_type
                )
        except (BotoCoreError, ClientError) as error:
            raise _storage_error("store", error) from error

    async def get(self, bucket: str, key: str) -> bytes:
        try:
            async with get_s3_client() as client:
                response = await client.get_object(Bucket=bucket, Key=key)
                return await response["Body"].read()
        except (BotoCoreError, ClientError) as error:
            raise _storage_error("read", error) from error

    async def delete(self, bucket: str, key: str) -> None:
        try:
            async with get_s3_client() as client:
                await client.delete_object(Bucket=bucket, Key=key)
        except (BotoCoreError, ClientError) as error:
            raise _storage_error("delete", error) from error


def _storage_error(action: str, error: Exception) -> ProviderError:
    return ProviderError(f"Object storage could not {action} the file: {type(error).__name__}")


def get_object_store() -> ObjectStore:
    return S3ObjectStore()


async def ensure_bucket(bucket: str) -> None:
    async with get_s3_client() as client:
        try:
            await client.head_bucket(Bucket=bucket)
        except ClientError as error:
            status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if status != 404:
                raise
            await client.create_bucket(Bucket=bucket)


async def ensure_templates_bucket() -> None:
    await ensure_bucket(TEMPLATES_BUCKET)


async def ensure_documents_bucket() -> None:
    await ensure_bucket(DOCUMENTS_BUCKET)
