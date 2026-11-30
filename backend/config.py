from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / '.env', extra='ignore')
    data_dir: Path = ROOT / 'data'
    enable_live_ai: bool = False
    llm_provider: Literal['ollama', 'anthropic', 'openrouter'] = 'openrouter'
    ollama_url: str = 'http://127.0.0.1:11434'
    ollama_model: str = 'qwen3.5:4b'
    ollama_timeout_seconds: float = 90
    ollama_num_ctx: int = 16384
    enable_voice: bool = False
    openrouter_api_key: str = ''
    openrouter_model: Literal['anthropic/claude-haiku-4.5'] = 'anthropic/claude-haiku-4.5'
    anthropic_api_key: str = ''
    anthropic_model: str = 'claude-haiku-4-5-20251001'
    elevenlabs_api_key: str = ''
    elevenlabs_engine_id: str = ''
    qdrant_url: str = ''
    qdrant_api_key: str = ''
    embedding_model: str = 'BAAI/bge-small-en-v1.5'
    embedding_model_path: str = ''
    support_docs_dir: Path = ROOT / 'knowledge' / 'policies'
    rag_threshold: float = 0.65
    daily_budget_usd: float = 5.0
    run_budget_usd: float | None = None
    session_budget_usd: float = 0.75
    input_usd_per_million: float = 1.0
    output_usd_per_million: float = 5.0
    voice_usd_per_minute: float = 0.08
    voice_max_seconds: int = Field(default=180, ge=1, le=180)
    voice_daily_limit: int = Field(default=20, ge=1, le=20)
    voice_concurrency_limit: int = Field(default=2, ge=1, le=2)
    max_turns: int = 30
    rate_window_seconds: int = Field(default=60, ge=1, le=3600)
    rate_session_limit: int = Field(default=10, ge=1, le=1000)
    rate_chat_limit: int = Field(default=30, ge=1, le=1000)
    rate_voice_token_limit: int = Field(default=5, ge=1, le=1000)
    rate_max_keys: int = Field(default=10000, ge=1, le=100000)
    event_stream_limit: int = Field(default=256, ge=1, le=1024)
    event_streams_per_owner: int = Field(default=4, ge=1, le=16)
    secure_cookie: bool = False
    public_url: str = 'http://localhost:8017'
    demo_access_code: str = ''


settings = Settings()
