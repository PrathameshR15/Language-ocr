import fitz
doc = fitz.open('output/Translated_Bengali Non-Disclosure Agreement Deed.pdf')
page = doc[0]
for b in page.get_text('blocks')[:15]:
    print(f"BBOX: {b[:4]} -> TEXT: {b[4][:30]}")
