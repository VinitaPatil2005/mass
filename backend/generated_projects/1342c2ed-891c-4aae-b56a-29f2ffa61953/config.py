# config.py

import os

class DatabaseConfig:
    DATABASE_TYPE = os.getenv("DATABASE_TYPE", "postgresql")
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/mydatabase")

class JWTConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "your_secret_key")
    ALGORITHM = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))

class AppConfig:
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*")
```

This `config.py` file contains configuration settings for a FastAPI application using SQLAlchemy and JWT. It includes settings for the database, JWT, and application itself. The settings are retrieved from environment variables, allowing for easy configuration changes without modifying the code.