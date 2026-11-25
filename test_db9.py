import json
d = json.load(open('data/documents_db.json', encoding='utf-8'))
for doc in d.get('documents', []):
    if doc.get('id') == 'c02c68be':
        m_json = doc.get('metadata_json', {})
        if isinstance(m_json, str):
            m_json = json.loads(m_json)
        print("M_JSON keys:", m_json.keys())
