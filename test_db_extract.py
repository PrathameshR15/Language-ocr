import json

with open('data/documents_db.json', encoding='utf-8') as f:
    d = json.load(f)

res = [t for t in d['extracted_texts'] if t.get('document_id') == 'ff006628']

with open('test_db.json', 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=2)
