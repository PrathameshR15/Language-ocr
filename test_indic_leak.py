import json

with open('data/documents_db.json', encoding='utf-8') as f:
    d = json.load(f)

res = [t for t in d['extracted_texts'] if t.get('translated_text') and any(ord(c) >= 0x0900 and ord(c) <= 0x09FF for c in t.get('translated_text'))]

out = [{'doc_id': t['document_id'], 'translated_text': t['translated_text'], 'text': t['text']} for t in res]

with open('indic_leak.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
