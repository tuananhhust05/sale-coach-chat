from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # MongoDB
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "rag_chatbot"
    
    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection_name: str = "documents"
    
    # Groq
    groq_api_key: Optional[str] = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "llama-3.3-70b-versatile"  # hoặc mixtral-8x7b-32768, llama3-70b-8192
    
    # App
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    
    @property
    def api_key(self) -> Optional[str]:
        """Lấy API key"""
        return self.groq_api_key
    
    @property
    def base_url(self) -> str:
        """Lấy base URL"""
        return self.groq_base_url
    
    @property
    def model(self) -> str:
        """Lấy model"""
        return self.groq_model
    
    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"  # Bỏ qua các field không được định nghĩa


settings = Settings()
