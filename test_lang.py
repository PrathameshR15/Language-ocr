import sys
from backend.services.language_detection_service import LanguageDetectionService
def run():
    p_lang, conf = LanguageDetectionService.detect_language_with_confidence('বাণিজ্যিক ইনভয়েস')
    print(f"Language: {p_lang}, Confidence: {conf}")

if __name__ == '__main__':
    run()
