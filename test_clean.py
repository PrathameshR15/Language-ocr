import sys; sys.path.append('.')
from backend.services.translation_service import clean_ocr_text

with open('test_out.txt', 'w', encoding='utf-8') as f:
    f.write(clean_ocr_text('২. সেবার পরিধি ও শর্তাবলী'))
