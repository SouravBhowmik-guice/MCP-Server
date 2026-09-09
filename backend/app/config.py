from pydantic_settings import BaseSettings


class Settings(BaseSettings):
        APP_NAME: str = "MCP Server"
        DEBUG: bool = False
        API_V1_PREFIX: str = "/api/v1"

        # Database
        DATABASE_URL: str = "postgresql://mcp:mcp_password@localhost:5432/mcp"
        # Fallback SQLite for dev without Postgres
        DATABASE_URL_FALLBACK: str = "sqlite:///./mcp.db"

        # Redis
        REDIS_URL: str = "redis://localhost:6379/0"

        # JWT
        JWT_SECRET: str = "change-me-in-production-use-long-random-string"
        JWT_ALGORITHM: str = "HS256"
        ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
        REFRESH_TOKEN_EXPIRE_DAYS: int = 7

        # Vector store
        CHROMA_DIR: str = "./chroma_data"
        EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
        CHUNK_SIZE: int = 1000
        CHUNK_OVERLAP: int = 150

        # Model proxy
        MODEL_API_KEY: str = ""
        MODEL_BASE_URL: str = "https://api.openai.com/v1"
        MODEL_NAME: str = "gpt-4o-mini"
        SYSTEM_PROMPT: str = (
                "You are a helpful assistant. Do not provide financial, medical or legal advice. "
                "Base your answer only on the context provided; if insufficient, say so honestly. "
                "Your responses must be respectful, accurate and safe."
        )
        MAX_CONTEXT_TOKENS: int = 6000  # char budget for injected context

        # HITL defaults
        RANDOM_FLAG_RATE: float = 0.05
        CONFIDENCE_THRESHOLD: float = 0.4
        DEFAULT_DENYLIST: str = "violence,exploit,malware,extremist,confidential project"

        # CORS / frontend
        CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
        FRONTEND_URL: str = "http://localhost:3000"

        # Rate limiting
        RATE_LIMIT_PER_MINUTE: int = 100

        class Config:
                env_file = ".env"
                env_file_encoding = "utf-8"
                extra = "ignore"

        @property
        def cors_origins_list(self) -> list[str]:
                return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

        @property
        def denylist_keywords(self) -> list[str]:
                return [k.strip().lower() for k in self.DEFAULT_DENYLIST.split(",") if k.strip()]


settings = Settings()
