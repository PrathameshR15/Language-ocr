import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
from backend.services.document_parser_service import DocumentParserService

def run():
    doc_id = 'c02c68be'
    filename = 'bengali_commercial_invoice_deed.pdf'
    with open('output/bengali_commercial_invoice_deed.pdf', 'rb') as f:
        file_bytes = f.read()
    res = DocumentParserService.process_document(file_bytes, filename, doc_id)
    paras = res['metadata']['paragraphs']
    for p in paras:
        print(f"BBOX: {p.get('bbox')} TEXT: {p.get('text', '')[:30]} TRANS: {p.get('translated_text', '')[:30]}")

if __name__ == '__main__':
    run()
