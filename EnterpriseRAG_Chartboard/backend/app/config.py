from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./enterprise_rag.db"
    frontend_origins: str = "http://localhost:4200"
    jwt_secret: str = ""
    jwt_expiry_minutes: int = Field(default=60, gt=0, le=1440)
    app_tenant_id: str = "default"
    bootstrap_username: str = ""
    bootstrap_password: str = ""
    bootstrap_roles: str = "admin,chat.read,chat.write,documents.write"
    chat_roles: str = "chat.read,chat.write"
    upload_roles: str = "documents.write"
    admin_roles: str = "admin"
    max_upload_mb: int = Field(default=20, gt=0, le=200)
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = "2024-10-21"
    azure_openai_chat_deployment: str = ""
    azure_openai_embedding_deployment: str = ""
    azure_search_endpoint: str = ""
    azure_search_api_key: str = ""
    azure_search_admin_key: str = ""
    azure_search_index: str = "enterprise-rag"
    azure_search_vector_dimensions: int = Field(default=1536, gt=0)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]

    @staticmethod
    def parse_roles(value: str) -> set[str]:
        return {role.strip() for role in value.split(",") if role.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
