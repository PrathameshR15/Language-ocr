import sqlite3
import json
conn = sqlite3.connect('gov_doc_translation.db')
c = conn.cursor()
c.execute("SELECT name FROM sqlite_master WHERE type='table';")
print("Tables:", c.fetchall())

try:
    c.execute("SELECT id, text, translated_text FROM extracted_texts ORDER BY id DESC LIMIT 5;")
    for row in c.fetchall():
        print(row)
except Exception as e:
    print("Error querying extracted_texts:", e)
    
try:
    c.execute("SELECT id, original_text, translated_text FROM documents ORDER BY created_at DESC LIMIT 1;")
    print("Documents:", c.fetchone())
except Exception as e:
    pass
