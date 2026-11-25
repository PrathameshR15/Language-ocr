import sys

with open('backend/services/ocr_service.py', 'r', encoding='utf-8') as f:
    content = f.read()

target = """                # Only merge body prose fragments into previous body block if previous block is not a structural boundary
                # and does not end with sentence termination (Danda '।', '.', '?', '!')
                if (prev_b_type not in STRUCTURAL_TYPES 
                        and not prev.get("table_grid") 
                        and not prev.get("is_list")
                        and not re.search(r'[\u0964\u0965.\!\?\|]\s*$', prev_text)):
                    
                    merged[-1]["text"] = f"{prev_text} {txt}".strip()"""

replacement = """                # Only merge body prose fragments into previous body block if previous block is not a structural boundary
                # and does not end with sentence termination (Danda '।', '.', '?', '!')
                # Additionally, prevent merging if there is a significant horizontal gap (e.g., Left vs Right data on the same line)
                # or a massive vertical gap.
                merge_allowed = True
                
                if prev.get("bbox") and p.get("bbox"):
                    prev_box = prev["bbox"]
                    curr_box = p["bbox"]
                    
                    # Horizontal gap between end of prev and start of curr
                    horizontal_gap = curr_box[0] - prev_box[2]
                    # Vertical gap between bottom of prev and top of curr
                    vertical_gap = curr_box[1] - prev_box[3]
                    
                    # If they are on the same line but widely separated (e.g. left and right columns), don't merge
                    if horizontal_gap > 30 and vertical_gap < 10:
                        merge_allowed = False
                        
                    # If they are on different lines but widely separated vertically (e.g. completely different sections), don't merge
                    if vertical_gap > 20:
                        merge_allowed = False
                        
                if (merge_allowed 
                        and prev_b_type not in STRUCTURAL_TYPES 
                        and not prev.get("table_grid") 
                        and not prev.get("is_list")
                        and not re.search(r'[\\u0964\\u0965.\\!\\?\\|]\\s*$', prev_text)):
                    
                    merged[-1]["text"] = f"{prev_text} {txt}".strip()"""

if target in content:
    new_content = content.replace(target, replacement)
    with open('backend/services/ocr_service.py', 'w', encoding='utf-8') as f:
        f.write(new_content)
    print("Updated successfully.")
else:
    print("Target not found in ocr_service.py!")
