import json
d = json.load(open('data/documents_db.json', encoding='utf-8'))
for doc in d.get('documents', []):
    if doc.get('id') == 'c02c68be':
        paras = doc.get('metadata_json', {}).get('paragraphs', []) # Wait, the document doesn't store paragraphs. Where is the object that has paragraphs?
