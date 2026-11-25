import json
d = json.load(open('data/documents_db.json', encoding='utf-8'))
for doc in d.get('documents', []):
    if doc.get('id') == 'c02c68be':
        m_json = doc.get('metadata_json', {})
        if isinstance(m_json, str):
            m_json = json.loads(m_json)
        paras = m_json.get('paragraphs', [])
        for i,p in enumerate(paras):
            print(f"P{i}: TEXT={p.get('text', '')!r} -> TRANS={p.get('translated_text', '')!r}")
