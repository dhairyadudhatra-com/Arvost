"""Configuration management for the chess review backend."""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Application
    app_name: str = "Chess Game Review API"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # Database
    database_url: str = "postgresql://postgres:postgres@localhost:5432/chess_review"
    
    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None
    
    # Stockfish
    stockfish_path: Optional[str] = None  # Auto-detect if None
    stockfish_depth: int = 8
    stockfish_shallow_depth: int = 5
    
    # Cache
    cache_ttl_explanations: int = 86400  # 24 hours
    cache_ttl_evaluations: int = 604800  # 7 days (already correct)
    
    # Pattern thresholds
    template_pattern_threshold: float = 0.8  # Use template if pattern confidence > threshold
    
    # Template engine
    default_skill_level: str = "intermediate"  # beginner/intermediate/advanced

    # LLM
    llm_provider: str = "openai_compatible"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: Optional[str] = None
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 8
    llm_temperature: float = 0.3
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


settings = Settings()

