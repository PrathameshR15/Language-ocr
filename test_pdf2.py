import sys
sys.stdout.reconfigure(encoding='utf-8')
from backend.services.pdf_generation_service import PDFGenerationService

class DummyMetadata:
    pass

def run():
    paragraphs = [
        {"text": "Test1", "translated_text": "Para 0"},
        {"text": "Test2", "translated_text": "Para 1"},
        {"text": "বাণিজ্যিক ইনভয়েস", "translated_text": "Commercial Invoice", "block_type": "paragraph"},
        {"text": "Test3", "translated_text": "Para 3"}
    ]
    metadata = {
        "doc_category": "Invoice",
        "state": "DHAKA",
        "department": "N/A",
        "doc_number": "INV-2026-BN-304"
    }
    
    pgs = PDFGenerationService()
    try:
        pgs.generate_translated_pdf("123", "test.pdf", paragraphs, metadata, output_path="output/test_mock_output2.pdf")
        print("Generated successfully.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == '__main__':
    run()
