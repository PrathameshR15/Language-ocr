import os
import base64
import time
from typing import Dict, Any, Optional
from config import settings
from backend.utils.logger import logger

class OpenAIVisionService:
    """Final premium fallback using OpenAI Vision for difficult OCR regions."""

    def __init__(self):
        self.api_key = getattr(settings, "OPENAI_API_KEY", "")
        self.enabled = getattr(settings, "ENABLE_OPENAI_VISION", False)
        self.model = getattr(settings, "OPENAI_VISION_MODEL", "gpt-4o-mini")
        self.disabled_until = 0.0

        self.openrouter_key = (getattr(settings, "OPENROUTER_API_KEY", "") or os.environ.get("OPENROUTER_API_KEY", "")).strip()
        self.openrouter_model = getattr(settings, "OPENROUTER_MODEL", "openai/gpt-4o-mini")
        self.openrouter_disabled_until = 0.0

    def is_available(self) -> bool:
        if not self.enabled:
            return False
        openai_ok = bool(self.api_key) and time.time() > self.disabled_until
        openrouter_ok = bool(self.openrouter_key) and time.time() > self.openrouter_disabled_until
        return openai_ok or openrouter_ok

    def extract_text_from_image(self, image_path: str, lang_hint: str = "Unknown") -> Optional[str]:
        """
        Extracts visible text exactly as it appears in the image. No translation.
        Attempts OpenAI Vision first; seamlessly falls back to OpenRouter Vision on failure.
        """
        if not self.is_available():
            return None

        if not os.path.exists(image_path):
            return None

        try:
            import requests

            with open(image_path, "rb") as image_file:
                base64_image = base64.b64encode(image_file.read()).decode('utf-8')

            prompt = (
                "Extract visible text exactly from this document image. "
                "Preserve the original language. Do not translate. Do not summarize. "
                "Do not infer missing information. Do not correct names, numbers, dates, IDs, or addresses. "
                "Preserve table rows and columns if any. "
                f"The document may contain {lang_hint} text."
            )

            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ]

            now = time.time()

            # 1. Try OpenAI Vision first if available
            if self.api_key and now > self.disabled_until:
                try:
                    headers = {
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {self.api_key}"
                    }
                    payload = {
                        "model": self.model,
                        "messages": messages,
                        "max_tokens": 1000
                    }
                    res = requests.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload, timeout=20.0)
                    if res.status_code == 200:
                        data = res.json()
                        if "choices" in data and len(data["choices"]) > 0:
                            return data["choices"][0]["message"]["content"].strip()
                    else:
                        logger.warning(f"OpenAI Vision API returned {res.status_code}: {res.text[:150]}. Circuit breaker active 5m. Falling back to OpenRouter Vision...")
                        self.disabled_until = now + 300.0
                except Exception as e:
                    logger.warning(f"OpenAI Vision API call failed: {e}. Circuit breaker active 5m. Falling back to OpenRouter Vision...")
                    self.disabled_until = time.time() + 300.0

            # 2. Fallback to OpenRouter Vision
            if self.openrouter_key and time.time() > self.openrouter_disabled_until:
                try:
                    openrouter_headers = {
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {self.openrouter_key}",
                        "HTTP-Referer": "https://github.com/multilingual-ocr",
                        "X-Title": getattr(settings, "APP_NAME", "Multilingual OCR")
                    }
                    openrouter_payload = {
                        "model": self.openrouter_model,
                        "messages": messages,
                        "max_tokens": 1000
                    }
                    res = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=openrouter_headers, json=openrouter_payload, timeout=25.0)
                    if res.status_code == 200:
                        data = res.json()
                        if "choices" in data and len(data["choices"]) > 0:
                            logger.info(f"[FALLBACK SUCCESS] OpenRouter Vision ({self.openrouter_model}) extracted text.")
                            return data["choices"][0]["message"]["content"].strip()
                    else:
                        logger.warning(f"OpenRouter Vision API returned {res.status_code}: {res.text[:150]}. Circuit breaker active for 5m.")
                        self.openrouter_disabled_until = time.time() + 300.0
                except Exception as e:
                    logger.warning(f"OpenRouter Vision API call failed: {e}. Circuit breaker active for 5m.")
                    self.openrouter_disabled_until = time.time() + 300.0

        except Exception as e:
            logger.error(f"Vision OCR failed on both OpenAI and OpenRouter: {e}")

        return None

openai_vision_service = OpenAIVisionService()

