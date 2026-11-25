import json
d = json.load(open('data/documents_db.json', encoding='utf-8'))
for doc in d.get('documents', []):
    if doc.get('id') == 'c02c68be':
        m = doc.get('metadata_json', {})
        if isinstance(m, str):
            m = json.loads(m)
        print("Doc type:", m.get('document_type'))
