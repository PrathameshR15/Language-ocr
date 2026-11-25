import os
import shutil
from pydantic import BaseModel
from typing import List

# Simple pure python .env loader
def load_dotenv(dotenv_path=".env"):
    if os.path.exists(dotenv_path):
        with open(dotenv_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ[k.strip()] = v.strip().strip("'\"")

load_dotenv()

class Settings(BaseModel):
    APP_NAME: str = os.getenv("APP_NAME", "AI Multilingual Document Translation & Intelligence System")
    DEBUG: bool = os.getenv("DEBUG", "True").lower() in ("true", "1", "yes")
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8001"))
    
    if os.getenv("RENDER", "0") == "1":
        UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "/data/uploads")
        TRANSLATED_DIR: str = os.getenv("TRANSLATED_DIR", "/data/translated")
        LOG_DIR: str = os.getenv("LOG_DIR", "/data/logs")
        ENABLE_GLINER: bool = False
    else:
        UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./uploads")
        TRANSLATED_DIR: str = os.getenv("TRANSLATED_DIR", "./translated")
        LOG_DIR: str = os.getenv("LOG_DIR", "./logs")
        ENABLE_GLINER: bool = os.getenv("ENABLE_GLINER", "True").lower() in ("true", "1", "yes")
    
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./gov_doc_translation.db")
    
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
    ALLOWED_EXTENSIONS: List[str] = ["pdf", "png", "jpeg", "jpg", "tiff", "docx", "zip", "txt"]
    RATE_LIMIT_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))
    
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    OCR_ENGINE: str = os.getenv("OCR_ENGINE", "auto").lower()  # Options: 'auto', 'surya', 'easyocr', 'rapidocr', 'paddleocr'
    ENABLE_LLM_OCR_CORRECTION: bool = os.getenv("ENABLE_LLM_OCR_CORRECTION", "True").lower() in ("true", "1", "yes")
    
    # Dynamic Tesseract path resolution (cross-platform)
    TESSERACT_PATH: str = os.getenv(
        "TESSERACT_PATH", 
        shutil.which("tesseract") or (r"C:\Program Files\Tesseract-OCR\tesseract.exe" if os.name == 'nt' else "tesseract")
    )
    
    TESSERACT_DATA_DIR: str = os.getenv(
        "TESSERACT_DATA_DIR", 
        r"C:\Program Files\Tesseract-OCR\tessdata" if os.name == 'nt' and os.path.exists(r"C:\Program Files\Tesseract-OCR\tessdata") else r"./tessdata"
    )
    
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    ENABLE_OPENAI_VISION: bool = os.getenv("ENABLE_OPENAI_VISION", "False").lower() in ("true", "1", "yes")
    OPENAI_VISION_MODEL: str = os.getenv("OPENAI_VISION_MODEL", "gpt-4o-mini")
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    OPENROUTER_MODEL: str = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
    QUALITY_PASS_THRESHOLD: int = int(os.getenv("QUALITY_PASS_THRESHOLD", "75"))
    QUALITY_WARN_THRESHOLD: int = int(os.getenv("QUALITY_WARN_THRESHOLD", "50"))
    QUALITY_FAIL_THRESHOLD: int = int(os.getenv("QUALITY_FAIL_THRESHOLD", "25"))

settings = Settings()

# Ensure required directories exist
for path in [settings.UPLOAD_DIR, settings.TRANSLATED_DIR, settings.LOG_DIR]:
    os.makedirs(path, exist_ok=True)
