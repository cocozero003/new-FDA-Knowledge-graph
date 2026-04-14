from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    obsidian_vault_path: str = "sample_vault"
    top_k_retrieval: int = 5
    top_k_neighbors: int = 10
    public_only: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
