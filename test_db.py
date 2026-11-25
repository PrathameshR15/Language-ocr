import json
import glob
docs = glob.glob('backend/data/documents/*/*.json')
for doc in docs:
    if 'c02c68be' in doc:
        with open(doc, encoding='utf-8') as f:
            data = json.load(f)
            paras = data.get('paragraphs', [])
            for i, p in enumerate(paras[:10]):
                print(f"Para {i}: TEXT='{p.get('text', '')}' -> TRANS='{p.get('translated_text', '')}'")
