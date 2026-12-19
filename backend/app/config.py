import logging
import os
import secrets
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings
from typing import List

logger = logging.getLogger(__name__)

# 공개 저장소(docker-compose*.yml, .env.example)에 적혀 있어 누구나 아는 기본값들.
# 이 값이 실제 서명 키로 쓰이면 누구나 관리자 JWT 를 위조할 수 있다.
_WEAK_SECRET_KEYS = {
    "",
    "your-secret-key-change-this-in-production",
    "change-me",
    "changeme",
    "secret",
}
_MIN_SECRET_KEY_LEN = 32


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://postgres:password@db:5432/myappstore"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Security
    #
    # 기본값은 빈 문자열이다. 검증은 _ensure_strong_secret_key 가 한다:
    # 비어 있거나 공개 기본값이거나 너무 짧으면, DATA_DIR 에 영속되는 키를
    # 자동 생성/재사용한다. (운영에서 실수로 기본값을 쓰더라도 위조를 막는다)
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 43200  # 30 days - stay logged in

    # AI
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    CLAUDE_API_KEY: str = ""

    # Google Custom Search
    GOOGLE_CUSTOM_SEARCH_API_KEY: str = ""
    GOOGLE_SEARCH_ENGINE_ID: str = ""

    # SMTP Email Settings
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "MyApp Store"
    APP_URL: str = "http://localhost:5900"  # Frontend URL for invitation links

    # Paths - 환경변수로 관리
    #
    # 기본값은 DATA_DIR 기준이며, DATA_DIR 자체도 환경변수로 바꿀 수 있다.
    # docker-compose 는 아래 값들을 모두 명시적으로 주입하므로 운영에서는
    # 기본값이 쓰이지 않지만, compose 밖(로컬 uvicorn, 테스트 등)에서는
    # 이 기본값으로 동작한다.
    #
    # 예전에는 "/home/nuricom/project/myappStore/data/..." 처럼 특정 개발 머신의
    # 절대 경로가 기본값이었다. 다른 환경에서는 존재하지 않는 경로다.
    DATA_DIR: str = os.getenv("DATA_DIR", "/app/data")

    SCAN_BASE_PATH: str = os.getenv("SCAN_BASE_PATH", f"{DATA_DIR}/library")
    ICON_CACHE_DIR: str = os.getenv("ICON_CACHE_DIR", f"{DATA_DIR}/icons")
    SCREENSHOT_CACHE_DIR: str = os.getenv("SCREENSHOT_CACHE_DIR", f"{DATA_DIR}/screenshots")
    EXIMAGE_DIR: str = os.getenv("EXIMAGE_DIR", f"{DATA_DIR}/eximage")
    PATCHES_DIR: str = os.getenv("PATCHES_DIR", f"{DATA_DIR}/patches")
    ATTACHMENTS_DIR: str = os.getenv("ATTACHMENTS_DIR", f"{DATA_DIR}/attachments")
    CONFIG_DATA_DIR: str = os.getenv("CONFIG_DATA_DIR", DATA_DIR)
    SCAN_EXCLUSIONS_FILE: str = os.getenv("SCAN_EXCLUSIONS_FILE", f"{DATA_DIR}/scan_exclusions.txt")
    VIDEOS_DIR: str = os.getenv("VIDEOS_DIR", f"{DATA_DIR}/videos")

    # CORS - comma-separated string
    CORS_ORIGINS: str = "http://localhost:5900,http://localhost:3000"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8110
    BACKEND_URL: str = ""  # Backend URL for image paths (will be auto-generated if empty)

    # Logging
    LOG_LEVEL: str = "INFO"  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    LOG_DIR: str = os.getenv("LOG_DIR", f"{DATA_DIR}/logs")
    ENVIRONMENT: str = "development"  # development, production

    @model_validator(mode="after")
    def _ensure_strong_secret_key(self) -> "Settings":
        """SECRET_KEY 가 비었거나 공개 기본값이거나 너무 짧으면,
        DATA_DIR 아래에 영속되는 강력한 키를 자동 생성/재사용한다.

        - fail-closed 로 하지 않는다: 운영이 기본값을 쓰고 있을 때 다음 :latest
          pull 에서 백엔드가 아예 뜨지 않으면 안 되기 때문이다.
        - 키 파일은 DATA_DIR(볼륨 영속)에 두므로 재시작해도 세션이 유지된다.
        - 운영자가 제대로 된 SECRET_KEY 를 주입하면 이 로직은 전혀 관여하지 않는다.
        """
        key = (self.SECRET_KEY or "").strip()
        if key and key not in _WEAK_SECRET_KEYS and len(key) >= _MIN_SECRET_KEY_LEN:
            return self  # 운영자가 제대로 설정함 — 그대로 사용

        key_file = Path(self.DATA_DIR) / ".secret_key"
        resolved = None

        # 이전에 자동 생성해 둔 키가 있으면 재사용 (재시작 시 로그아웃 방지)
        try:
            if key_file.exists():
                saved = key_file.read_text(encoding="utf-8").strip()
                if saved and len(saved) >= _MIN_SECRET_KEY_LEN:
                    resolved = saved
        except OSError:
            pass

        if resolved is None:
            resolved = secrets.token_urlsafe(64)
            try:
                key_file.parent.mkdir(parents=True, exist_ok=True)
                key_file.write_text(resolved, encoding="utf-8")
                os.chmod(key_file, 0o600)
                logger.warning(
                    "SECRET_KEY 가 설정되지 않았거나 공개 기본값입니다. "
                    "강력한 키를 자동 생성해 %s 에 저장했습니다. "
                    "기존 세션은 1회 무효화됩니다. 운영 환경에서는 Container Manager "
                    "등에서 고유한 SECRET_KEY 를 직접 지정하는 것을 강력히 권장합니다.",
                    key_file,
                )
            except OSError:
                logger.warning(
                    "SECRET_KEY 가 약하고, 자동 생성한 키를 %s 에 저장하지 못했습니다 "
                    "(경로 쓰기 불가). 이번 프로세스 동안만 유효한 임시 키를 사용합니다. "
                    "재시작할 때마다 모든 세션이 무효화됩니다. SECRET_KEY 를 직접 지정하세요.",
                    key_file,
                )
        else:
            logger.warning(
                "SECRET_KEY 가 약해, 이전에 자동 생성해 둔 키(%s)를 재사용합니다. "
                "운영 환경에서는 고유한 SECRET_KEY 를 직접 지정하는 것을 권장합니다.",
                key_file,
            )

        self.SECRET_KEY = resolved
        return self

    class Config:
        env_file = ".env"

    def get_cors_origins(self) -> List[str]:
        """Parse CORS_ORIGINS string into list"""
        # If "*" is set, allow all origins
        if self.CORS_ORIGINS.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    def get_backend_url(self) -> str:
        """Get backend URL - use BACKEND_URL if set, otherwise auto-generate from HOST and PORT"""
        if self.BACKEND_URL and self.BACKEND_URL.strip():
            return self.BACKEND_URL
        # Auto-generate from HOST and PORT
        return f"http://localhost:{self.PORT}"


settings = Settings()
