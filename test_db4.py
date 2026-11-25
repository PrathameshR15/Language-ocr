import json
d = json.load(open('data/documents_db.json', encoding='utf-8'))
for doc in d.get('documents', []):
    if 'c02c68be' in doc.get('id', ''):
        paras = doc.get('paragraphs', [])
        for i,p in enumerate(paras):
            print(f"P{i}: TEXT={p.get('text', '')!r} -> TRANS={p.get('translated_text', '')!r}")
