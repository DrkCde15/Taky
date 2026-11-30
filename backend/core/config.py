import os
from dotenv import load_dotenv

load_dotenv()

_secret_key = os.getenv("SECRET_KEY", "change_me_in_production")
# No Render, a variavel RENDER existe: falhar no deploy e melhor do que
# rodar com uma chave publica e previsivel.
if _secret_key == "change_me_in_production" and os.getenv("RENDER"):
    raise RuntimeError("Defina a variavel SECRET_KEY no Render antes de publicar.")

class Settings:
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./taky.db")
    SECRET_KEY: str = _secret_key
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:5173")
    # Cookie de refresh so e enviado por HTTPS quando COOKIE_SECURE=true.
    COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "false").lower() in ("1", "true", "yes")
    # "none" e necessario quando o frontend e um site estatico em outro dominio.
    COOKIE_SAMESITE: str = os.getenv("COOKIE_SAMESITE", "lax")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ALLOWED_ORIGINS: list[str] = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024
    # SVG foi removido: arquivos SVG podem conter script e sao executados no
    # contexto da origem quando abertos diretamente.
    ALLOWED_EXTENSIONS: set[str] = {"pdf", "csv", "xlsx", "docx", "json", "png", "jpg", "jpeg", "gif", "txt", "zip"}
    CRON_SECRET: str = os.getenv("CRON_SECRET", "")

settings = Settings()
