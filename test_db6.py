import json
d = json.load(open('data/documents_db.json', encoding='utf-8'))
for doc in d.get('documents', []):
    if doc.get('id') == 'c02c68be':
        print(doc.keys())
        print(doc.get('raw_text', '')[:500])
        print(doc.get('translated_text', '')[:500])
