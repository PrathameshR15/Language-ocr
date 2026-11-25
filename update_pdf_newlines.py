import sys
with open('backend/services/pdf_generation_service.py', 'r', encoding='utf-8') as f:
    content = f.read()

target = """                # Title / Main Header styling
                if p_idx == 0 and not is_official_gov_doc and len(strip_txt) < 120:"""

replacement = """                # Replace newlines with ReportLab <br/> tags to preserve alignment and sub-points
                strip_txt = strip_txt.replace('\\n', '<br/>\\n')

                # Title / Main Header styling
                if p_idx == 0 and not is_official_gov_doc and len(strip_txt) < 120:"""

new_content = content.replace(target, replacement)
with open('backend/services/pdf_generation_service.py', 'w', encoding='utf-8') as f:
    f.write(new_content)
print("Updated successfully.")
