import json

with open('data/documents_db.json', encoding='utf-8') as f:
    d = json.load(f)

res = [t for t in d['extracted_texts'] if t.get('document_id') == '1d3ae1aa']
out = [{'translated_text': t.get('translated_text'), 'text': t.get('text')} for t in res]

with open('1d3ae1aa_texts.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
