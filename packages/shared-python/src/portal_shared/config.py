from functools import lru_cache
from typing import Optional

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "local"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://portal:portal@localhost:5432/portal"
    redis_url: str = "redis://localhost:6379/0"
    kafka_bootstrap_servers: str = "localhost:9092"

    aws_region: str = "us-east-1"
    aws_endpoint_url: Optional[str] = "http://localhost:4566"
    s3_raw_bucket: str = "portal-raw-logs"
    s3_artifacts_bucket: str = "portal-artifacts"

    opensearch_url: str = "http://localhost:9200"
    opensearch_index_prefix: str = "events"

    # LLM: template | ollama (local) | bedrock (AWS). S3/Kafka still use LocalStack via aws_endpoint_url.
    llm_provider: str = "template"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    ollama_timeout_seconds: float = 120.0
    bedrock_model_id: str = "anthropic.claude-3-5-sonnet-20241022-v2:0"
    bedrock_endpoint_url: Optional[str] = None  # optional LocalStack/custom endpoint
    bedrock_enabled: bool = False  # legacy: if true and llm_provider=template → bedrock
    agents_enabled: bool = True

    service_name: str = "portal"
    otel_enabled: bool = True
    otel_exporter_endpoint: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("OTEL_EXPORTER_OTLP_ENDPOINT", "otel_exporter_endpoint"),
    )
    otel_traces_exporter: str = Field(default="otlp", validation_alias="OTEL_TRACES_EXPORTER")
    otel_service_name: Optional[str] = Field(default=None, validation_alias="OTEL_SERVICE_NAME")

    @property
    def resolved_otel_service_name(self) -> str:
        return self.otel_service_name or self.service_name

    jwt_secret: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    oidc_issuer: Optional[str] = None
    oidc_client_id: Optional[str] = None

    ingestion_url: str = "http://localhost:8001"
    case_management_url: str = "http://localhost:8002"
    knowledge_base_url: str = "http://localhost:8003"
    resolution_url: str = "http://localhost:8004"
    diagnostic_url: str = "http://localhost:8005"
    notification_url: str = "http://localhost:8006"
    auth_adapter_url: str = "http://localhost:8010"
    connector_hub_url: str = "http://localhost:8007"


@lru_cache
def get_settings() -> Settings:
    return Settings()
