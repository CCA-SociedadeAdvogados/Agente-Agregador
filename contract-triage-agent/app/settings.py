from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- OpenAI ---
    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")
    openai_model: str = Field("gpt-5.2", alias="OPENAI_MODEL")
    openai_embedding_model: str = Field("text-embedding-3-small", alias="OPENAI_EMBEDDING_MODEL")

    # --- Supabase ---
    supabase_url: str = Field(..., alias="SUPABASE_URL")
    supabase_anon_key: str | None = Field(None, alias="SUPABASE_ANON_KEY")
    # NEVER expose this key on the client. Use only on the backend.
    supabase_service_role_key: str = Field(..., alias="SUPABASE_SERVICE_ROLE_KEY")
    # Used only to verify JWTs issued by Supabase Auth (HMAC secret from Supabase dashboard).
    supabase_jwt_secret: str | None = Field(None, alias="SUPABASE_JWT_SECRET")

    # --- App ---
    environment: str = Field("prod", alias="ENVIRONMENT")  # dev|staging|prod
    cors_allow_origins: List[str] = Field(default_factory=list, alias="CORS_ALLOW_ORIGINS")

    # Security for server-to-server calls (e.g., from Lovable without user auth)
    api_key: str | None = Field(None, alias="AGENT_API_KEY")

    # Storage / privacy
    store_contract_text: bool = Field(False, alias="STORE_CONTRACT_TEXT")

    # Playbook bootstrap (fallback if DB empty)
    playbook_seed_path: str = Field("playbook_seed.json", alias="PLAYBOOK_SEED_PATH")

    # Limits
    max_contract_chars: int = Field(400_000, alias="MAX_CONTRACT_CHARS")  # safeguard
    max_clauses_per_request: int = Field(40, alias="MAX_CLAUSES_PER_REQUEST")


settings = Settings()
