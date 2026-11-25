import sys
sys.stdout.reconfigure(encoding='utf-8')
from backend.services.translation_service import TranslationService
def run():
    print(TranslationService.translate_paragraph('বাণিজ্যিক ইনভয়েস', 'Bengali'))
    print(TranslationService.translate_paragraph('ও চালানের চালানপত্র', 'Bengali'))
    print(TranslationService.translate_paragraph('ইনভয়েস নম্বর: INV-2026-BN-304 তারিখ: ০১ অক্টোবর, ২০২৬ অফিসি', 'Bengali'))
    print(TranslationService.translate_paragraph('সর্বমোট প্রদেয় অর্থ (Net Payable): ৩,৮৫,৯০০/- পেমেন্ট নির্দ', 'Bengali'))

if __name__ == '__main__':
    run()
