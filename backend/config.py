from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / '.env', extra='ignore')
    data_dir: Path = ROOT / 'data'
    enable_live_ai: bool = False
    enable_voice: bool = False
    anthropic_api_key: str = ''
    anthropic_model: str = 'claude-haiku-4-5-20251001'
    elevenlabs_api_key: str = ''
    elevenlabs_engine_id: str = ''
    qdrant_url: str = ''
    qdrant_api_key: str = ''
    embedding_model: str = 'BAAI/bge-small-en-v1.5'
    embedding_model_path: str = ''
    rag_threshold: float = 0.65
    daily_budget_usd: float = 5.0
    session_budget_usd: float = 0.75
    input_usd_per_million: float = 1.0
    output_usd_per_million: float = 5.0
    voice_usd_per_minute: float = 0.08
    voice_max_seconds: int = 180
    max_turns: int = 30
    secure_cookie: bool = False
    public_url: str = 'http://localhost:8017'
    demo_access_code: str = ''


settings = Settings()
