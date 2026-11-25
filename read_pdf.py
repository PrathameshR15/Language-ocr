import os
import fitz # PyMuPDF
d = 'translated'
files = [os.path.join(d, f) for f in os.listdir(d) if f.endswith('.pdf')]
files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
if files:
    latest = files[0]
    print(f"Reading {latest}")
    doc = fitz.open(latest)
    for page in doc:
        print(page.get_text())
else:
    print("No PDFs found.")
