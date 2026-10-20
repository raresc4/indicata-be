from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(default="server", description="Human-readable app name.")
    environment: str = Field(default="development", description="Deployment environment.")
    debug: bool = Field(default=False, description="Enable debug mode.")

    database_url: str = Field(
        default="",
        description="URL for connecting to postgres"
    )

    s3_endpoint_url: str = Field(
        default="http://localhost:9000",
        description="Endpoint URL for the S3-compatible object store.",
    )
    s3_access_key: str = Field(default="minioadmin", description="S3 access key.")
    s3_secret_key: str = Field(default="minioadmin", description="S3 secret key.")
    s3_bucket: str = Field(default="maindb", description="Default S3 bucket.")
    s3_region: str = Field(default="us-east-1", description="S3 region.")

    secret_key: str = Field(
        default="change-me",
        description="Secret used for signing/crypto. Override in .env.",
    )
    api_key: str = Field(
        default="",
        description="Example third-party API key loaded from the environment.",
    )

    opencode_base_url: str = Field(
        default="http://localhost:4096",
        description="Base URL of the opencode server.",
    )
    opencode_server_username: str = Field(
        default="opencode",
        description="Username for opencode server basic auth.",
    )
    opencode_server_password: str = Field(
        default="",
        description="Password for opencode server basic auth.",
    )
    llm_provider_id: str = Field(
        default="openai",
        description="Provider id selected on the opencode server.",
    )
    llm_model: str = Field(
        default="gpt-6.1-sol",
        description="Model id selected on the opencode server.",
    )
    llm_use_fake: bool = Field(
        default=True,
        description="Stream canned text from the fake provider instead of calling a real model.",
    )

    host: str = Field(default="127.0.0.1", description="Bind host.")
    port: int = Field(default=8000, description="Bind port.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
