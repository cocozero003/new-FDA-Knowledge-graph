from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VAULT_PATH = PROJECT_ROOT / "sample_vault"


class Settings(BaseSettings):
    obsidian_vault_path: str = str(DEFAULT_VAULT_PATH)
    database_url: str = f"sqlite:///{PROJECT_ROOT / 'backend' / 'app.db'}"
    jwt_secret_key: str = "change-this-dev-secret"
    jwt_algorithm: str = "HS256"
    jwt_access_token_minutes: int = 60
    embedding_model_name: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    vector_index_path: str = str(PROJECT_ROOT / "backend" / ".vector_index")
    chunk_size_lines: int = 24
    chunk_overlap_lines: int = 4
    llm_provider: str = "mock"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1"
    enable_llm_answers: bool = False
    top_k_retrieval: int = 5
    top_k_neighbors: int = 10
    public_only: bool = False
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:3000,http://localhost:3000"

    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")


settings = Settings()
