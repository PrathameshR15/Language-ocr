import json
d = json.load(open('data/documents_db.json', encoding='utf-8'))
for doc in d.get('documents', []):
    print(f"Doc {doc.get('id')}: file={doc.get('original_filename')} type={doc.get('metadata_json', {}).get('document_type', '')}")
