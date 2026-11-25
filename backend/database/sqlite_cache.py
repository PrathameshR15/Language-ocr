import os
import sqlite3
import hashlib
from typing import Optional, Tuple
from config import settings
from backend.utils.logger import logger

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "gov_doc_translation.db")

def _init_sqlite_cache():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS translation_cache (
                hash_key TEXT PRIMARY KEY,
                source_lang TEXT,
                target_lang TEXT,
                source_text TEXT,
                translated_text TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_corrections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id TEXT,
                paragraph_index INTEGER,
                source_lang TEXT,
                source_text TEXT,
                corrected_text TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Error initializing SQLite translation tables: {e}")

_init_sqlite_cache()

def compute_translation_hash(source_text: str, source_lang: str, target_lang: str = "en") -> str:
    norm_text = " ".join(source_text.strip().split())
    raw_key = f"{source_lang.lower().strip()}->{target_lang.lower().strip()}:{norm_text}"
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

def get_cached_translation(source_text: str, source_lang: str, target_lang: str = "en") -> Optional[str]:
    """Retrieve translated text from SQLite cache."""
    if not source_text or not source_text.strip():
        return source_text
    try:
        h = compute_translation_hash(source_text, source_lang, target_lang)
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT translated_text FROM translation_cache WHERE hash_key = ?", (h,))
        row = cursor.fetchone()
        conn.close()
        if row and row[0]:
            return row[0]
    except Exception as e:
        logger.warning(f"Error reading SQLite translation cache: {e}")
    return None

def set_cached_translation(source_text: str, translated_text: str, source_lang: str, target_lang: str = "en") -> None:
    """Store translation result in SQLite cache."""
    if not source_text or not source_text.strip() or not translated_text:
        return
    try:
        h = compute_translation_hash(source_text, source_lang, target_lang)
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO translation_cache (hash_key, source_lang, target_lang, source_text, translated_text)
            VALUES (?, ?, ?, ?, ?)
        """, (h, source_lang.lower().strip(), target_lang.lower().strip(), source_text.strip(), translated_text.strip()))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.warning(f"Error saving to SQLite translation cache: {e}")

def record_user_correction(doc_id: str, paragraph_index: int, source_text: str, corrected_text: str, source_lang: str) -> None:
    """Store user correction as candidate glossary entry in SQLite and update translation cache."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO user_corrections (doc_id, paragraph_index, source_lang, source_text, corrected_text)
            VALUES (?, ?, ?, ?, ?)
        """, (str(doc_id), paragraph_index, source_lang, source_text, corrected_text))
        conn.commit()
        conn.close()
        # Also update cache with the user's validated correction
        set_cached_translation(source_text, corrected_text, source_lang, "en")
    except Exception as e:
        logger.error(f"Error recording user correction in DB: {e}")
