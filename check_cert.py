import sqlite3

conn = sqlite3.connect('gov_doc_translation.db')
c = conn.cursor()
c.execute("SELECT original_text, translated_text FROM documents WHERE translated_text LIKE '%Certificate of Appreciation%' LIMIT 1;")
res = c.fetchone()
if res:
    print("ORIGINAL TEXT:")
    print(res[0])
    print("="*40)
    print("TRANSLATED TEXT:")
    print(res[1])
else:
    print("Not found in documents.")
