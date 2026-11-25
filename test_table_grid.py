import json

with open('data/documents_db.json', encoding='utf-8') as f:
    d = json.load(f)

res = [t for t in d['extracted_texts'] if t.get('document_id') == '93edab19' and t.get('block_type') == 'table']

with open('table_grid_test.json', 'w', encoding='utf-8') as f:
    json.dump(res[0]['table_grid'], f, ensure_ascii=False, indent=2)
