import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR: Path = Path(__file__).parent.parent.parent

DATA_DIR: Path = BASE_DIR / "data"
UNIVERSES_DIR: Path = DATA_DIR / "universes"
RAW_DIR: Path = DATA_DIR / "raw"
PROCESSED_DIR: Path = DATA_DIR / "processed"
EMBEDDINGS_DIR: Path = DATA_DIR / "embeddings"
CACHE_DIR: Path = DATA_DIR / "cache"

OUTPUTS_DIR: Path = BASE_DIR / "outputs"
REPORTS_DIR: Path = OUTPUTS_DIR / "reports"
CHARTS_DIR: Path = OUTPUTS_DIR / "charts"

LOGS_DIR: Path = BASE_DIR / "logs"

NEWS_CACHE_DIR: Path = CACHE_DIR / "news"

LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "groq")
LLM_MODEL: str = os.getenv("LLM_MODEL", "qwen/qwen3-32b")
USE_LLM: bool = os.getenv("USE_LLM", "false").lower() == "true"

# SEC EDGAR
USE_SEC_EDGAR: bool = os.getenv("USE_SEC_EDGAR", "false").lower() == "true"
SEC_USER_AGENT: str = os.getenv("SEC_USER_AGENT", "")
SEC_CACHE_TTL_DAYS: int = int(os.getenv("SEC_CACHE_TTL_DAYS", "30"))
SEC_CATALOG_TTL_DAYS: int = int(os.getenv("SEC_CATALOG_TTL_DAYS", "7"))
SEC_FORMS: list[str] = ["10-K"]
SEC_MAX_CHUNKS_PER_FILING: int = int(os.getenv("SEC_MAX_CHUNKS_PER_FILING", "300"))
SEC_RATE_LIMIT: float = float(os.getenv("SEC_RATE_LIMIT", "5.0"))
SEC_TIMEOUT: int = int(os.getenv("SEC_TIMEOUT", "30"))
SEC_CACHE_DIR: Path = CACHE_DIR / "sec"
