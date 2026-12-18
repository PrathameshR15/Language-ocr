import os
import json
import requests
from typing import Dict, Any, Optional, List
from config import settings
from backend.utils.logger import logger

import time

class LLMEnhancementService:
    """LLM integration using OpenAI (GPT-4o-mini) and OpenRouter fallback for translation, metadata extraction, and OCR correction."""

    def __init__(self):
        self.openai_key = (getattr(settings, "OPENAI_API_KEY", "") or os.environ.get("OPENAI_API_KEY", "")).strip()
        self.openai_model = getattr(settings, "OPENAI_VISION_MODEL", "gpt-4o-mini")
        self.openai_disabled_until = 0.0

        self.openrouter_key = (getattr(settings, "OPENROUTER_API_KEY", "") or os.environ.get("OPENROUTER_API_KEY", "")).strip()
        self.openrouter_model = getattr(settings, "OPENROUTER_MODEL", "openai/gpt-4o-mini")
        self.openrouter_disabled_until = 0.0

    def is_available(self) -> bool:
        openai_ok = bool(self.openai_key) and time.time() > self.openai_disabled_until
        openrouter_ok = bool(self.openrouter_key) and time.time() > self.openrouter_disabled_until
        return openai_ok or openrouter_ok

    def _call_openrouter(self, prompt: str, timeout: float = 15.0, json_mode: bool = False) -> Optional[str]:
        """Generic OpenRouter API fallback returning raw text response."""
        if not self.openrouter_key or time.time() <= self.openrouter_disabled_until:
            return None
        try:
            url = "https://openrouter.ai/api/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.openrouter_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/multilingual-ocr",
                "X-Title": getattr(settings, "APP_NAME", "Multilingual OCR")
            }
            payload: Dict[str, Any] = {
                "model": self.openrouter_model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 1024
            }
            if json_mode:
                payload["response_format"] = {"type": "json_object"}

            res = requests.post(url, json=payload, headers=headers, timeout=timeout)
            if res.status_code == 200:
                data = res.json()
                logger.info(f"[FALLBACK SUCCESS] OpenRouter ({self.openrouter_model}) completed request.")
                return data["choices"][0]["message"]["content"].strip()
            else:
                self.openrouter_disabled_until = time.time() + 300.0
                logger.warning(f"OpenRouter API returned {res.status_code}: {res.text[:200]}. Circuit breaker active 5min.")
        except Exception as e:
            self.openrouter_disabled_until = time.time() + 300.0
            logger.warning(f"OpenRouter API call failed: {e}. Circuit breaker active 5min.")
        return None

    def _call_openai(self, prompt: str, timeout: float = 15.0, json_mode: bool = False) -> Optional[str]:
        """Generic OpenAI API call returning raw text response with automatic OpenRouter fallback."""
        now = time.time()
        # 1. Try OpenAI if configured and healthy
        if self.openai_key and now > self.openai_disabled_until:
            try:
                url = "https://api.openai.com/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {self.openai_key}",
                    "Content-Type": "application/json"
                }
                payload: Dict[str, Any] = {
                    "model": self.openai_model,
                    "messages": [{"role": "user", "content": prompt}]
                }
                if json_mode:
                    payload["response_format"] = {"type": "json_object"}

                res = requests.post(url, json=payload, headers=headers, timeout=timeout)
                if res.status_code == 200:
                    data = res.json()
                    return data["choices"][0]["message"]["content"].strip()
                else:
                    self.openai_disabled_until = now + 300.0
                    logger.warning(f"OpenAI API returned {res.status_code}. Circuit breaker active 5min. Falling back to OpenRouter...")
            except Exception as e:
                self.openai_disabled_until = time.time() + 300.0
                logger.warning(f"OpenAI API call failed: {e}. Circuit breaker active 5min. Falling back to OpenRouter...")

        # 2. Seamless Fallback: OpenRouter
        if self.openrouter_key and time.time() > self.openrouter_disabled_until:
            return self._call_openrouter(prompt, timeout=timeout, json_mode=json_mode)

        return None

    def extract_metadata_llm(self, text: str) -> Optional[Dict[str, Any]]:
        """Uses OpenAI to extract structured document metadata."""
        if not self.is_available() or not text:
            return None

        prompt = f"""You are a Multilingual Document Intelligence AI. Extract metadata from the document text below. Return ONLY a valid JSON object matching these exact keys:
{{
  "state": "State / Region Name or N/A",
  "district": "District / City Name or N/A",
  "department": "Department / Organization / Ministry Name or N/A",
  "doc_number": "Document Number / ID or N/A",
  "reference_number": "Reference Number / File ID or N/A",
  "date": "Document Date or N/A",
  "issue_date": "Issue Date or N/A",
  "subject": "Subject / Title / Heading of document or N/A",
  "authority_name": "Authority / Publisher / Office Name or N/A",
  "officer_name": "Officer / Author / Signatory Name or N/A",
  "election_constituency": "Election Constituency / Ward or N/A",
  "polling_booth": "Polling Booth Name/No. or N/A",
  "village": "Village / Locality or N/A",
  "taluka": "Taluka / Sub-division / Suburb or N/A",
  "pin_code": "PIN Code / Postal Code or N/A",
  "phone_number": "Phone Number or N/A",
  "email": "Email Address or N/A",
  "website": "Website URL or N/A",
  "doc_category": "Category (e.g. Letter, Report, Certificate, Invoice, General, Contract, Notice, Circular, Land Record, Tax Bill)",
  "summary": "2-3 sentence summary of the document purpose"
}}

DOCUMENT TEXT:
{text[:4000]}
"""
        raw = self._call_openai(prompt, timeout=45.0, json_mode=True)
        if raw:
            try:
                cleaned = raw.strip()
                if "```json" in cleaned:
                    cleaned = cleaned.split("```json")[1].split("```")[0].strip()
                elif "```" in cleaned:
                    cleaned = cleaned.split("```")[1].strip()
                return json.loads(cleaned)
            except Exception as e:
                logger.warning(f"Failed to parse OpenAI metadata JSON: {e}")
        return None

    def translate_paragraph_llm(self, text: str, source_lang: str, glossary: dict = None) -> Optional[str]:
        """Translates regional language text to clear English using OpenAI / OpenRouter."""
        if not self.is_available() or source_lang.lower() == "english":
            return text

        prompt = f"""You are a professional universal document translator specializing in Indian legal, administrative, and government documents.

Translate the following document or text into clear, formal English following these STRICT rules:

1. INDIAN NAMES & PROPER NOUNS PRESERVATION (CRITICAL - NEVER TRANSLATE TO ENGLISH WORDS):
   - Text enclosed in <NAME>...</NAME> tags represents Indian personal names, father/husband names, surnames, or titles. You MUST TRANSLITERATE them phonetically into English Latin script. NEVER translate their literal dictionary meaning into English words.
   - Remove the <NAME> and </NAME> tags in your final output so only the clean English transliterated name remains.
   - Even without <NAME> tags, NEVER translate native Indian given names, surnames, gotras, castes, or village/taluka/district names into literal English dictionary words. Always transliterate them phonetically into standard English letters.

   Contrastive Examples of what NOT to do vs Correct Translation:
   * 'प्रकाश' -> MUST be 'Prakash' (NEVER 'Light')
   * 'विश्वास' -> MUST be 'Vishwas' (NEVER 'Trust' or 'Faith')
   * 'विजय' -> MUST be 'Vijay' (NEVER 'Victory')
   * 'आनंद' -> MUST be 'Anand' (NEVER 'Joy' or 'Pleasure')
   * 'शांती' -> MUST be 'Shanti' (NEVER 'Peace')
   * 'जीवन' -> MUST be 'Jeevan' (NEVER 'Life')
   * 'सुखदेव' -> MUST be 'Sukhdev' (NEVER 'Pleasure God')
   * 'कदम' -> MUST be 'Kadam' (NEVER 'Step')
   * 'काळे' -> MUST be 'Kale' (NEVER 'Black')
   * 'पांढरे' -> MUST be 'Pandhare' (NEVER 'White')
   * 'सोने' -> MUST be 'Sone' (NEVER 'Gold')
   * 'सुतार' -> MUST be 'Sutar' (NEVER 'Carpenter')
   * 'लोहार' -> MUST be 'Lohar' (NEVER 'Blacksmith')
   * 'सूर्यवंशी' -> MUST be 'Suryavanshi' (NEVER 'Sun Dynasty')
   * 'अमर' -> MUST be 'Amar' (NEVER 'Immortal')
   * 'दयाराम' -> MUST be 'Dayaram' (NEVER 'Mercy Ram')

2. TABLE CELL & SHORT ENTRY RULE:
   - When translating isolated words or short entries inside table cells or list items, if the word could be an Indian given name, surname, or village name, ALWAYS prioritize interpreting it as a proper noun and transliterate it phonetically (e.g. cell 'विश्वास' -> 'Vishwas', cell 'प्रकाश' -> 'Prakash').

3. NAME CONSISTENCY RULE:
   - The same Indian name, person, or surname must maintain the EXACT same English spelling consistently across the entire document. Do not vary spellings.

4. GENERAL TRANSLATION RULES:
   - Preserve original meaning, idioms, sayings, and context.
   - Never summarize or omit any content.
   - Accept and translate ANY document type (general text, personal letters, business contracts, legal documents, technical reports, literature, idioms, government forms, certificates, invoices, etc.).
   - NEVER refuse a translation or claim that the input is not a valid document. Translate whatever text or proverb is provided.
   - Preserve formatting, numbers, dates, lists, tables, and headings.
   - Return ONLY the clean, translated text. Do not add meta-disclaimers, refusal notes, or commentary.

DOCUMENT TEXT:
{text}"""

        if glossary:
            relevant_terms = {k: v for k, v in glossary.items() if k in text}
            if relevant_terms:
                prompt += "\n\nUse the following exact English spellings for these specific terms:\n"
                for k, v in relevant_terms.items():
                    prompt += f"- {k} -> {v}\n"

        res = self._call_openai(prompt, timeout=45.0)
        if res:
            lower_res = res.lower()
            refusal_phrases = [
                "is not recognizable", "cannot translate", "please provide", 
                "i'm sorry", "i am sorry", "incomplete or corrupted", 
                "does not contain any coherent", "no coherent english",
                "i apologize", "sorry, but i can't"
            ]
            if any(phrase in lower_res for phrase in refusal_phrases):
                if len(text) < 40 or len(res) > (len(text) * 2):
                    logger.warning(f"Caught LLM translation refusal for text '{text}'. Returning original text.")
                    return text
        return res

    def _call_llm_raw(self, prompt: str, timeout: float = 45.0) -> Optional[str]:
        """Generic LLM call helper returning raw text response."""
        return self._call_openai(prompt, timeout=timeout)

    def correct_ocr_paragraphs_with_llm(self, paragraphs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Uses OpenAI to perform zero-shot contextual OCR error correction
        on raw extracted paragraphs BEFORE passing text to translation engine.
        Repairs corrupted Devanagari/Bengali matras, broken split halants, font artifacts, and OCR character typos.
        """
        import re
        if not self.is_available() or not paragraphs:
            return paragraphs

        items_to_correct = []
        for idx, p in enumerate(paragraphs):
            txt = p.get("text", "").strip()
            if txt and not p.get("table_grid") and len(txt) >= 3 and not txt.startswith("[TABLE GRID]"):
                items_to_correct.append({"id": idx, "text": txt})

        if not items_to_correct:
            return paragraphs

        batch_size = 15
        corrected_dict = {}

        for b_start in range(0, len(items_to_correct), batch_size):
            batch = items_to_correct[b_start:b_start + batch_size]
            prompt = """You are an expert Multilingual Preprocessing AI. Correct OCR character typos, corrupted Indic matras, split halants, and font encoding noise in the paragraphs below.

RULES:
1. Correct typos & broken matras (e.g. 'ऊजार्ट' -> 'ऊर्जा', 'पग्रɟत' -> 'प्रगति', 'सर्तिचाई' -> 'सिंचाई').
2. Return text IN THE ORIGINAL SOURCE LANGUAGE. Do NOT translate to English.
3. Keep numbers, dates, reference IDs, proper names (e.g. तळेघर, नाबार्ड), and punctuation intact.
4. If you see names similar to known proper nouns, fix them to match exactly.
5. Output ONLY a valid JSON array of objects with keys "id" and "corrected_text".

PARAGRAPHS TO CORRECT:
""" + json.dumps(batch, ensure_ascii=False, indent=2)

            # Inject known proper nouns to help OCR correction
            try:
                dict_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "custom_dictionary.json")
                if os.path.exists(dict_path):
                    with open(dict_path, "r", encoding="utf-8") as f:
                        custom_dict = json.load(f)
                    known_names = list(custom_dict.get("proper_nouns", {}).keys())
                    if known_names:
                        prompt += "\n\nKnown Proper Nouns (use these spellings if correcting names): " + ", ".join(known_names[:50]) # limit to 50
            except Exception:
                pass

            raw_resp = self._call_llm_raw(prompt, timeout=20.0)
            if raw_resp:
                try:
                    cleaned_json_str = re.sub(r'^```(?:json)?\s*', '', raw_resp.strip(), flags=re.MULTILINE)
                    cleaned_json_str = re.sub(r'\s*```$', '', cleaned_json_str, flags=re.MULTILINE).strip()
                    resp_json = json.loads(cleaned_json_str)
                    if isinstance(resp_json, list):
                        for item in resp_json:
                            if isinstance(item, dict) and "id" in item and "corrected_text" in item:
                                p_id = item["id"]
                                c_text = str(item["corrected_text"]).strip()
                                if c_text and len(c_text) >= 2:
                                    corrected_dict[p_id] = c_text
                except Exception as e:
                    logger.warning(f"Failed to parse OpenAI OCR correction JSON response: {e}")

        updated_paragraphs = []
        for idx, p in enumerate(paragraphs):
            p_copy = dict(p)
            if idx in corrected_dict:
                orig_text = p_copy.get("text", "")
                llm_text = corrected_dict[idx]
                p_copy["text"] = llm_text
                p_copy["ocr_raw_text"] = orig_text
                logger.info(f"[OpenAI OCR CORRECTION] Para {idx+1}: '{orig_text[:60]}' -> '{llm_text[:60]}'")
            updated_paragraphs.append(p_copy)

        return updated_paragraphs

    def correct_english_translation(self, text: str) -> str:
        """
        Validates English translation grammar, flow, and removes any remaining box characters (■, □)
        or font-scrambled numbers.
        """
        if not self.is_available() or not text or not text.strip():
            return text

        prompt = f"""You are an expert English editor.
Review and validate the following English translation.
1. Correct any grammar issues, awkward phrasing, and flow.
2. Remove any leftover OCR artifacts or glyph boxes (like ■, □, ǂ, or ǃ).
3. Repair any font-corrupted digits or words (e.g., if you see "7Banyamu=ly", "7dati", "7Bashmukt" convert to their proper English meaning like "commercial", "days", "toxic-free").
4. Keep the output formal, clean, and direct.
5. Return ONLY the final corrected English text. Do not add metadata, comments, or explanations.

INPUT TEXT:
{text}"""

        corrected = self._call_openai(prompt, timeout=45.0)
        if corrected:
            lower_res = corrected.lower()
            refusal_phrases = [
                "is not recognizable", "cannot translate", "please provide", 
                "i'm sorry", "i am sorry", "incomplete or corrupted", 
                "does not contain any coherent", "no coherent english",
                "i apologize", "sorry, but i can't"
            ]
            if any(phrase in lower_res for phrase in refusal_phrases):
                if len(text) < 40 or len(corrected) > (len(text) * 2):
                    logger.warning(f"Caught LLM correction refusal for text '{text}'. Returning original text.")
                    return text
            return corrected.strip()
        return text

    def summarize_document_llm(self, text: str, doc_type: str = "Document") -> Optional[str]:
        """Generates a short, concise executive summary of the translated document."""
        if not self.is_available() or not text or not text.strip():
            return None

        prompt = f"""You are a Multilingual Document Intelligence AI.
Give a SHORT, crisp English summary of the following {doc_type}.

Format your response cleanly with:
- **Summary**: 1-2 short sentences on the main purpose.
- **Key Points**: 3 brief bullet points (important names, dates, numbers, or decisions).

Keep the entire response under 80 words, factual, and strictly grounded in the provided text.

DOCUMENT TEXT:
{text[:12000]}"""

        return self._call_openai(prompt, timeout=45.0)


llm_service = LLMEnhancementService()
