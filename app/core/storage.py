from contextlib import asynccontextmanager

import aioboto3
from botocore.exceptions import ClientError

from .config import get_settings

settings = get_settings()

TEMPLATES_BUCKET = "templates"

_session = aioboto3.Session()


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
