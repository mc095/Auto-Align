"""Configuration settings for the application."""
from pydantic_settings import BaseSettings
from typing import Literal
from pathlib import Path

# Resolve .env file: check backend/.env first, then project root .env
_backend_dir = Path(__file__).resolve().parent
_project_root = _backend_dir.parent
_env_file = _backend_dir / ".env"
if not _env_file.exists():
    _env_file = _project_root / ".env"


class Settings(BaseSettings):
    """Application settings."""
    
    model_config = {"env_file": str(_env_file), "case_sensitive": False}
    
    # LLM Configuration
    llm_provider: Literal["ollama", "openai", "openrouter", "gemini", "groq"] = "groq"
    
    # Ollama Configuration
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3"
    
    # OpenAI Configuration
    openai_api_key: str = ""
    openai_model: str = "gpt-4"
    
    # OpenRouter Configuration
    openrouter_api_key: str = ""
    openrouter_model: str = "openai/gpt-oss-120b:free"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    
    # Google Gemini Configuration
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"
    
    # Groq Configuration (Fast Inference)
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    
    # Server Configuration
    host: str = "0.0.0.0"
    port: int = 8000
    
    # Database Configuration (MySQL)
    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "auto_align"
    
    @property
    def database_url(self) -> str:
        """Construct MySQL database URL."""
        return f"mysql+pymysql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"
    
    # JWT Authentication
    jwt_secret_key: str = "your-super-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7  # 7 days


settings = Settings()
