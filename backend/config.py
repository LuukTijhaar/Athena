from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Lokaal: root .env heeft prioriteit; fallback naar backend/.env voor edge cases
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    azure_tenant_id: str
    azure_client_id: str
    azure_client_secret: str

    anthropic_api_key: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""

    weaviate_url: str = "http://localhost:8080"
    weaviate_api_key: str = ""

    tavily_api_key: str = ""
    code_runner_url: str = "http://localhost:8081"

    database_url: str = "postgresql://postgres:postgres@localhost:5432/aibind"

    environment: str = "development"
    log_level: str = "INFO"

    @property
    def azure_jwks_uri(self) -> str:
        return f"https://login.microsoftonline.com/{self.azure_tenant_id}/discovery/v2.0/keys"

    @property
    def azure_issuer(self) -> str:
        return f"https://login.microsoftonline.com/{self.azure_tenant_id}/v2.0"


settings = Settings()
