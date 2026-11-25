import re

with open('backend/services/pdf_generation_service.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Remove Top Header Bar
header_pattern = r'(\s+# Draw top subtle header bar\s+pdf_page\.draw_rect.*?width=1\.2\))'
content = re.sub(header_pattern, '', content, flags=re.DOTALL)

# 2. Remove Section Heading Underline
section_pattern = r'(\s+# If block is section heading, draw subtle underline accent\s+if block_type == "section_heading":\s+pdf_page\.draw_line[^\n]+)'
content = re.sub(section_pattern, '', content)

# 3. Remove Footer
footer_pattern = r'(\s+# Bottom footer line & page number\s+pdf_page\.draw_line.*?align=1\))'
content = re.sub(footer_pattern, '', content, flags=re.DOTALL)

with open('backend/services/pdf_generation_service.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Removed all hardcoded output PDF stylings.")
