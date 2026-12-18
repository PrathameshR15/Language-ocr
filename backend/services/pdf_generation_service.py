import os
import re
from typing import List, Dict, Any, Optional
from backend.utils.unicode_utils import normalize_indic_digits
# pyrefly: ignore [missing-import]
import fitz  # PyMuPDF

def estimate_font_size(rect_w: float, rect_h: float, txt_len: int) -> float:
    if txt_len == 0 or rect_w <= 0 or rect_h <= 0:
        return 10.0
    area = rect_w * rect_h
    est_fs = (area / float(txt_len)) ** 0.5 * 1.3
    return max(6.0, min(est_fs, rect_h * 0.75))

def clean_for_pdf(text: str) -> str:
    if not text:
        return ""
    # Strip any characters outside Latin-1 range (Helvetica/Standard PDF fonts only support ord(c) < 256)
    # This prevents 'need font file or buffer' errors caused by unstripped Indic or zero-width joiners.
    cleaned = "".join(c for c in text if ord(c) < 256)
    return cleaned.strip()

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib import colors
from config import settings
from backend.utils.logger import logger

class PDFGenerationService:
    """Generates structured English PDF documents recreating government document formatting using PyMuPDF bounding-box reconstruction."""

    @staticmethod
    def _find_best_fit(rect: 'fitz.Rect', txt: str, font_name: str, align_code: int, start_fs: float, min_fs: float = 4.0):
        import fitz
        temp_doc = fitz.open()
        temp_page = temp_doc.new_page(width=max(1000, rect.x1 + 50), height=max(1000, rect.y1 + 50))
        fs = float(start_fs)
        current_rect = fitz.Rect(rect)
        rc = temp_page.insert_textbox(current_rect, txt, fontsize=fs, fontname=font_name, align=align_code)
        while rc < 0:
            fs -= 0.5
            if fs < min_fs:
                break
            rc = temp_page.insert_textbox(current_rect, txt, fontsize=max(fs, min_fs), fontname=font_name, align=align_code)
        temp_doc.close()
        return current_rect, max(fs, min_fs)

    @staticmethod
    def _sample_bg_color(pil_img, x0: int, y0: int, x1: int, y1: int):
        """Samples median border pixel RGB (0..1) around a bbox to cleanly cover original text."""
        try:
            w, h = pil_img.size
            rgb_img = pil_img.convert("RGB")
            samples = []
            pad = 1
            bx0, by0 = max(0, x0 - pad), max(0, y0 - pad)
            bx1, by1 = min(w - 1, x1 + pad), min(h - 1, y1 + pad)
            step_x = max(1, (bx1 - bx0) // 12)
            step_y = max(1, (by1 - by0) // 12)
            for x in range(bx0, bx1 + 1, step_x):
                samples.append(rgb_img.getpixel((x, by0)))
                samples.append(rgb_img.getpixel((x, by1)))
            for y in range(by0, by1 + 1, step_y):
                samples.append(rgb_img.getpixel((bx0, y)))
                samples.append(rgb_img.getpixel((bx1, y)))
            if not samples:
                return (1.0, 1.0, 1.0)
            samples_r = sorted(s[0] for s in samples)
            samples_g = sorted(s[1] for s in samples)
            samples_b = sorted(s[2] for s in samples)
            mid = len(samples) // 2
            return (samples_r[mid] / 255.0, samples_g[mid] / 255.0, samples_b[mid] / 255.0)
        except Exception:
            return (1.0, 1.0, 1.0)

    @staticmethod
    def generate_image_overlay_pdf(
        orig_img_path: str,
        paragraphs: List[Dict[str, Any]],
        metadata: Dict[str, Any],
        output_path: str
    ) -> bool:
        """Image-only PDF overlay: scales OCR bboxes to full image dimensions, covers original text cleanly, and renders properly sized translated English text."""
        if not orig_img_path or not os.path.exists(orig_img_path):
            return False

        try:
            from PIL import Image
            from backend.services.translation_service import normalize_indic_digits

            with Image.open(orig_img_path) as pil_img:
                img_w, img_h = pil_img.size

                doc = fitz.open()
                pdf_page = doc.new_page(width=float(img_w), height=float(img_h))
                pdf_page.insert_image(pdf_page.rect, filename=orig_img_path)

                # Determine OCR coordinate space (usually downscaled to max 1600px)
                ref_w = float(paragraphs[0].get("page_width") or img_w) if paragraphs else float(img_w)
                ref_h = float(paragraphs[0].get("page_height") or img_h) if paragraphs else float(img_h)
                sx = float(img_w) / ref_w if ref_w > 0 else 1.0
                sy = float(img_h) / ref_h if ref_h > 0 else 1.0

                def _sanitize_for_fitz(text: str) -> str:
                    if not text:
                        return ""
                    text = text.replace('\u2013', '-').replace('\u2014', '-')
                    text = text.replace('‘', "'").replace('’', "'")
                    text = text.replace('“', '"').replace('”', '"')
                    return clean_for_pdf(text)

                min_visible_fs = max(10.0, img_h * 0.014)
                pad_px = max(4.0, img_h * 0.006)

                # 1. Scale all bounding boxes (keep full cover_rect to erase all original text, and separate text_rect on overlap)
                raw_items = []
                for p in paragraphs:
                    bbox = p.get("bbox")
                    if not bbox or len(bbox) != 4:
                        continue
                    x0 = max(0.0, float(bbox[0]) * sx - pad_px)
                    y0 = max(0.0, float(bbox[1]) * sy - pad_px)
                    x1 = min(float(img_w), float(bbox[2]) * sx + pad_px)
                    y1 = min(float(img_h), float(bbox[3]) * sy + pad_px)
                    if (x1 - x0) <= 5 or (y1 - y0) <= 5:
                        continue
                    r = fitz.Rect(x0, y0, x1, y1)
                    raw_items.append([p, r, fitz.Rect(r)])  # [para, cover_rect, text_rect]

                # De-overlap text_rect only: if a smaller box sits inside the top of a larger box, push larger box's text_rect.y0 down
                for i in range(len(raw_items)):
                    for j in range(len(raw_items)):
                        if i == j:
                            continue
                        ri = raw_items[i][2]
                        rj = raw_items[j][2]
                        inter = ri & rj
                        if not inter.is_empty and ri.get_area() < rj.get_area():
                            if inter.get_area() > 0.3 * ri.get_area() and ri.y1 < rj.y0 + 0.5 * rj.height:
                                new_y0 = min(rj.y1 - 15.0, ri.y1 + 4.0)
                                if new_y0 > rj.y0:
                                    raw_items[j][2] = fitz.Rect(rj.x0, new_y0, rj.x1, rj.y1)

                # 2. Cover all original text regions completely first (largest first so smaller boxes sit cleanly on top)
                scaled_items = []
                for p, cover_rect, text_rect in sorted(raw_items, key=lambda item: item[1].get_area(), reverse=True):
                    bg_rgb = PDFGenerationService._sample_bg_color(pil_img, int(cover_rect.x0), int(cover_rect.y0), int(cover_rect.x1), int(cover_rect.y1))
                    pdf_page.draw_rect(cover_rect, color=bg_rgb, fill=bg_rgb)
                    scaled_items.append((p, text_rect, bg_rgb))

                # 2. Render translated English text scaled to fit each box clearly
                for p, rect, bg_rgb in scaled_items:
                    block_type = p.get("block_type", "paragraph")
                    raw_txt = p.get("translated_text") or p.get("text") or ""
                    txt = normalize_indic_digits(raw_txt)
                    txt = re.sub(r'[\u0900-\u0DFF]', '', txt).strip()
                    txt = _sanitize_for_fitz(txt)
                    if not txt:
                        continue

                    lum = 0.299 * bg_rgb[0] + 0.587 * bg_rgb[1] + 0.114 * bg_rgb[2]
                    txt_color = (0.08, 0.08, 0.12) if lum > 0.5 else (1.0, 1.0, 1.0)

                    align_name = p.get("alignment", "left")
                    align_code = 0
                    if align_name == "center":
                        align_code = 1
                    elif align_name == "right":
                        align_code = 2
                    elif align_name == "justify":
                        align_code = 3

                    is_bold = p.get("bold", False) or block_type in ["title", "section_heading", "signature"]
                    font_name = "hebo" if is_bold else "helv"

                    start_fs = estimate_font_size(rect.width, rect.height, len(txt))
                    start_fs = max(start_fs, min_visible_fs)
                    fit_rect, final_fs = PDFGenerationService._find_best_fit(
                        rect, txt, font_name, align_code, start_fs, min_fs=min_visible_fs
                    )
                    rc = pdf_page.insert_textbox(
                        fit_rect, txt, fontsize=final_fs, fontname=font_name, align=align_code, color=txt_color
                    )
                    if rc < 0:
                        pdf_page.insert_textbox(
                            fit_rect, txt, fontsize=max(8.0, final_fs * 0.8), fontname=font_name, align=align_code, color=txt_color
                        )

                doc.save(output_path)
                doc.close()
                logger.info(f"[IMAGE OVERLAY ENGINE] Generated scaled image overlay PDF at {output_path}")
                return True
        except Exception as e:
            logger.warning(f"Image overlay PDF generation failed: {e}")
            return False

    @staticmethod
    def generate_in_place_redacted_pdf(
        orig_pdf_path: str,
        paragraphs: List[Dict[str, Any]],
        metadata: Dict[str, Any],
        output_path: str
    ) -> bool:
        """Opens original PDF, redacts original text blocks in-place while keeping vector background/borders, and inserts translated English text into original bounding boxes."""
        if not orig_pdf_path or not os.path.exists(orig_pdf_path):
            return False

        try:
            doc = fitz.open(orig_pdf_path)

            pages_map: Dict[int, List[Dict[str, Any]]] = {}
            for p in paragraphs:
                pg = p.get("page", 1)
                pages_map.setdefault(pg, []).append(p)

            for pg_num, page_paras in pages_map.items():
                if pg_num > len(doc):
                    continue

                pdf_page = doc[pg_num - 1]

                # 1. Add redactions over original text bounding boxes
                processed_rects = []
                for p in page_paras:
                    bbox = p.get("bbox")
                    if bbox and len(bbox) == 4:
                        rect = fitz.Rect(float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
                        
                        # Overlap detection check
                        # Removed strict ValueError to prevent unnecessary ReportLab fallback
                        processed_rects.append(rect)
                        pdf_page.add_redact_annot(rect, fill=(1, 1, 1))

                # Apply redactions to erase original text
                pdf_page.apply_redactions()

                # 2. Insert translated text in-place into original bounding boxes with adaptive font scaling & symbol preservation
                from backend.services.translation_service import normalize_indic_digits

                for p in page_paras:
                    bbox = p.get("bbox")
                    block_type = p.get("block_type", "paragraph")

                    # Handle 2D Styled Table Grid rendering
                    if block_type == "table" and (p.get("translated_table_grid") or p.get("table_grid")):
                        grid = p.get("translated_table_grid") or p.get("table_grid")
                        cell_bboxes = p.get("table_cell_bboxes")
                        if bbox and len(bbox) == 4 and grid:
                            t_x0, t_y0, t_x1, t_y1 = float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])
                            num_rows = len(grid)
                            num_cols = max(len(r) for r in grid) if grid else 1
                            col_w = (t_x1 - t_x0) / float(num_cols)
                            row_h = (t_y1 - t_y0) / float(num_rows)

                            for r_idx, row in enumerate(grid):
                                for c_idx, cell_val in enumerate(row):
                                    c_txt = normalize_indic_digits(str(cell_val or ""))
                                    c_txt = re.sub(r'[\u0900-\u0DFF]', '', c_txt).strip()

                                    # Try to use original cell coordinates if available
                                    cell_rect = None
                                    if cell_bboxes and r_idx < len(cell_bboxes) and c_idx < len(cell_bboxes[r_idx]):
                                        c_bbox = cell_bboxes[r_idx][c_idx]
                                        if c_bbox and len(c_bbox) == 4:
                                            orig_table_bbox = p.get("bbox")
                                            if orig_table_bbox and len(orig_table_bbox) == 4:
                                                o_x0, o_y0, o_x1, o_y1 = float(orig_table_bbox[0]), float(orig_table_bbox[1]), float(orig_table_bbox[2]), float(orig_table_bbox[3])
                                                o_w = o_x1 - o_x0
                                                o_h = o_y1 - o_y0
                                                if o_w > 0 and o_h > 0:
                                                    rx0 = (float(c_bbox[0]) - o_x0) / o_w
                                                    ry0 = (float(c_bbox[1]) - o_y0) / o_h
                                                    rx1 = (float(c_bbox[2]) - o_x0) / o_w
                                                    ry1 = (float(c_bbox[3]) - o_y0) / o_h
                                                    
                                                    t_w = t_x1 - t_x0
                                                    t_h = t_y1 - t_y0
                                                    cell_rect = fitz.Rect(
                                                        t_x0 + rx0 * t_w,
                                                        t_y0 + ry0 * t_h,
                                                        t_x0 + rx1 * t_w,
                                                        t_y0 + ry1 * t_h
                                                    )
                                            if cell_rect is None:
                                                cell_rect = fitz.Rect(float(c_bbox[0]), float(c_bbox[1]), float(c_bbox[2]), float(c_bbox[3]))

                                    if cell_rect is None:
                                        c_x0 = t_x0 + (c_idx * col_w)
                                        c_y0 = t_y0 + (r_idx * row_h)
                                        c_x1 = c_x0 + col_w
                                        c_y1 = c_y0 + row_h
                                        cell_rect = fitz.Rect(c_x0, c_y0, c_x1, c_y1)

                                    cell_w = cell_rect.width
                                    cell_h = cell_rect.height
                                    
                                    # Sanitize for fitz encoding
                                    c_txt_clean = c_txt.replace('\u2013', '-').replace('\u2014', '-').replace('‘', "'").replace('’', "'").replace('“', '"').replace('”', '"')
                                    cell_fs = estimate_font_size(cell_w, cell_h, len(c_txt_clean))

                                    # Header row formatting (#1e4d35 dark green fill)
                                    if r_idx == 0:
                                        pdf_page.draw_rect(cell_rect, color=(0.12, 0.30, 0.21), fill=(0.12, 0.30, 0.21))
                                        cell_rect, final_fs = PDFGenerationService._find_best_fit(cell_rect, c_txt_clean, "hebo", 1, cell_fs, min_fs=3.0)
                                        pdf_page.insert_textbox(cell_rect, c_txt_clean, fontsize=final_fs, fontname="hebo", color=(1, 1, 1), align=1)
                                    else:
                                        pdf_page.draw_rect(cell_rect, color=(0.75, 0.75, 0.75), fill=(1, 1, 1))
                                        align_c = 1 if (c_idx == 0 or c_idx == num_cols - 1) else 0
                                        cell_rect, final_fs = PDFGenerationService._find_best_fit(cell_rect, c_txt_clean, "helv", align_c, cell_fs, min_fs=3.0)
                                        pdf_page.insert_textbox(cell_rect, c_txt_clean, fontsize=final_fs, fontname="helv", color=(0.1, 0.1, 0.15), align=align_c)
                        continue

                    raw_txt = p.get("translated_text")
                    if not raw_txt:
                        orig = p.get("text", "")
                        if orig and re.search(r'[\u0900-\u0DFF]', orig):
                            from backend.services.translation_service import translation_engine
                            raw_txt = translation_engine.translate_paragraph(orig, p.get("language", "Marathi"))
                        else:
                            raw_txt = orig or ""
                    
                    def _sanitize_for_fitz(text: str) -> str:
                        if not text: return ""
                        # Fitz standard fonts don't support en-dash, em-dash, or smart quotes
                        text = text.replace('\u2013', '-').replace('\u2014', '-')
                        text = text.replace('‘', "'").replace('’', "'")
                        text = text.replace('“', '"').replace('”', '"')
                        return text

                    txt = normalize_indic_digits(raw_txt)
                    txt = re.sub(r'[\u0900-\u0DFF]', '', txt).strip()
                    txt = _sanitize_for_fitz(txt)
                    if not txt:
                        continue

                    align_name = p.get("alignment", "left")
                    is_bold = p.get("bold", False)

                    align_code = 0
                    if align_name == "center": align_code = 1
                    elif align_name == "right": align_code = 2
                    elif align_name == "justify": align_code = 3

                    font_name = "hebo" if is_bold or block_type in ["title", "section_heading", "signature"] else "helv"

                    if bbox and len(bbox) == 4 and (bbox[2] - bbox[0]) > 5 and (bbox[3] - bbox[1]) > 5:
                        rect = fitz.Rect(float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
                        fs_est = estimate_font_size(rect.width, rect.height, len(txt))
                        fs = float(p.get("font_size") or fs_est)

                        rect, final_fs = PDFGenerationService._find_best_fit(rect, txt, font_name, align_code, fs, min_fs=4.0)
                        rc = pdf_page.insert_textbox(rect, txt, fontsize=final_fs, fontname=font_name, align=align_code, color=(0.1, 0.1, 0.15))
                        if rc < 0:
                            pdf_page.insert_text(fitz.Point(rect.x0, rect.y0 + final_fs), txt, fontsize=final_fs, fontname=font_name, color=(0.1, 0.1, 0.15))

            doc.save(output_path)
            doc.close()
            logger.info(f"[IN-PLACE ENGINE] In-place redacted & replaced PDF generated at {output_path}")
            return True
        except Exception as e:
            logger.warning(f"In-place PDF redaction failed: {e}")
            return False


    @staticmethod
    def generate_reconstructed_fitz_pdf(
        doc_id: str,
        filename: str,
        paragraphs: List[Dict[str, Any]],
        metadata: Dict[str, Any],
        output_path: str
    ) -> bool:
        """Reconstructs translated PDF page by placing translated blocks inside original OCR bounding boxes with font auto-scaling."""
        try:
            doc = fitz.open()

            # Group paragraphs by page
            pages_map: Dict[int, List[Dict[str, Any]]] = {}
            for p in paragraphs:
                pg = p.get("page", 1)
                pages_map.setdefault(pg, []).append(p)

            if not pages_map:
                doc.close()
                return False

            for pg_num in sorted(pages_map.keys()):
                page_paras = pages_map[pg_num]
                
                # Determine page dimensions
                first_p = page_paras[0]
                page_w = float(first_p.get("page_width") or 595.0)
                page_h = float(first_p.get("page_height") or 842.0)

                pdf_page = doc.new_page(width=page_w, height=page_h)

                # Collect horizontal line markers and draw divider lines
                y_positions = [p.get("bbox", [0, 0, 0, 0])[1] for p in page_paras if p.get("bbox")]
                if y_positions:
                    top_y = min(y_positions)
                    pdf_page.draw_line(fitz.Point(30, max(30, top_y - 8)), fitz.Point(page_w - 30, max(30, top_y - 8)), color=(0.17, 0.42, 0.69), width=1.2)

                processed_rects = []
                for p in page_paras:
                    bbox = p.get("bbox")
                    if bbox and len(bbox) == 4:
                        rect = fitz.Rect(float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
                        processed_rects.append(rect)
                        
                    block_type = p.get("block_type", "paragraph")

                    if block_type == "table" and (p.get("translated_table_grid") or p.get("table_grid")):
                        grid = p.get("translated_table_grid") or p.get("table_grid")
                        cell_bboxes = p.get("table_cell_bboxes")
                        if not bbox or len(bbox) != 4:
                            num_rows = len(grid) if grid else 1
                            t_y0 = max(40.0, float(p.get("paragraph", 1) * 25.0))
                            t_y1 = min(page_h - 40.0, t_y0 + (num_rows * 22.0))
                            bbox = [30.0, t_y0, page_w - 30.0, t_y1]

                        if bbox and len(bbox) == 4 and grid:
                            t_x0, t_y0, t_x1, t_y1 = float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])
                            num_rows = len(grid)
                            num_cols = max(len(r) for r in grid) if grid else 1
                            col_w = (t_x1 - t_x0) / float(num_cols)
                            row_h = (t_y1 - t_y0) / float(num_rows)

                            for r_idx, row in enumerate(grid):
                                for c_idx, cell_val in enumerate(row):
                                    c_txt = normalize_indic_digits(str(cell_val or ""))
                                    c_txt = re.sub(r'[\u0900-\u0DFF]', '', c_txt).strip()

                                    # Try to use original cell coordinates if available
                                    cell_rect = None
                                    if cell_bboxes and r_idx < len(cell_bboxes) and c_idx < len(cell_bboxes[r_idx]):
                                        c_bbox = cell_bboxes[r_idx][c_idx]
                                        if c_bbox and len(c_bbox) == 4:
                                            orig_table_bbox = p.get("bbox")
                                            if orig_table_bbox and len(orig_table_bbox) == 4:
                                                o_x0, o_y0, o_x1, o_y1 = float(orig_table_bbox[0]), float(orig_table_bbox[1]), float(orig_table_bbox[2]), float(orig_table_bbox[3])
                                                o_w = o_x1 - o_x0
                                                o_h = o_y1 - o_y0
                                                if o_w > 0 and o_h > 0:
                                                    rx0 = (float(c_bbox[0]) - o_x0) / o_w
                                                    ry0 = (float(c_bbox[1]) - o_y0) / o_h
                                                    rx1 = (float(c_bbox[2]) - o_x0) / o_w
                                                    ry1 = (float(c_bbox[3]) - o_y0) / o_h
                                                    
                                                    t_w = t_x1 - t_x0
                                                    t_h = t_y1 - t_y0
                                                    cell_rect = fitz.Rect(
                                                        t_x0 + rx0 * t_w,
                                                        t_y0 + ry0 * t_h,
                                                        t_x0 + rx1 * t_w,
                                                        t_y0 + ry1 * t_h
                                                    )
                                            if cell_rect is None:
                                                cell_rect = fitz.Rect(float(c_bbox[0]), float(c_bbox[1]), float(c_bbox[2]), float(c_bbox[3]))

                                    if cell_rect is None:
                                        c_x0 = t_x0 + (c_idx * col_w)
                                        c_y0 = t_y0 + (r_idx * row_h)
                                        c_x1 = c_x0 + col_w
                                        c_y1 = c_y0 + row_h
                                        cell_rect = fitz.Rect(c_x0, c_y0, c_x1, c_y1)

                                    if r_idx == 0:
                                        pdf_page.draw_rect(cell_rect, color=(0.12, 0.30, 0.21), fill=(0.12, 0.30, 0.21))
                                        pdf_page.insert_textbox(cell_rect, c_txt, fontsize=9, fontname="hebo", color=(1, 1, 1), align=1)
                                    else:
                                        pdf_page.draw_rect(cell_rect, color=(0.75, 0.75, 0.75), fill=(1, 1, 1))
                                        align_c = 1 if (c_idx == 0 or c_idx == num_cols - 1) else 0
                                        pdf_page.insert_textbox(cell_rect, c_txt, fontsize=8.5, fontname="helv", color=(0.1, 0.1, 0.15), align=align_c)
                        continue

                    raw_txt = p.get("translated_text")
                    if not raw_txt:
                        orig = p.get("text", "")
                        if orig and re.search(r'[\u0900-\u0DFF]', orig):
                            from backend.services.translation_service import translation_engine
                            raw_txt = translation_engine.translate_paragraph(orig, p.get("language", "Marathi"))
                        else:
                            raw_txt = orig or ""
                    txt = normalize_indic_digits(raw_txt)
                    txt = re.sub(r'[\u0900-\u0DFF]', '', txt).strip()
                    if not txt:
                        continue

                    block_type = p.get("block_type", "paragraph")
                    align_name = p.get("alignment", "left")
                    is_bold = p.get("bold", False)

                    align_code = 0  # 0: left, 1: center, 2: right, 3: justify
                    if align_name == "center": align_code = 1
                    elif align_name == "right": align_code = 2
                    elif align_name == "justify": align_code = 3

                    font_name = "hebo" if is_bold or block_type in ["title", "section_heading", "signature"] else "helv"

                    if bbox and len(bbox) == 4 and (bbox[2] - bbox[0]) > 10 and (bbox[3] - bbox[1]) > 5:
                        x0, y0, x1, y1 = float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])

                        rect = fitz.Rect(x0, y0, x1, y1)

                        # Auto-scale font size so text fits bounding box
                        start_fs = float(p.get("font_size") or (14 if block_type == "title" else 11 if block_type == "section_heading" else 10))
                        fs = start_fs

                        rect, final_fs = PDFGenerationService._find_best_fit(rect, txt, font_name, align_code, fs, min_fs=6.0)
                        rc = pdf_page.insert_textbox(rect, txt, fontsize=final_fs, fontname=font_name, align=align_code, color=(0.1, 0.1, 0.15))
                        if rc < 0:
                            pdf_page.insert_text(fitz.Point(rect.x0, rect.y0 + final_fs), txt, fontsize=final_fs, fontname=font_name, color=(0.1, 0.1, 0.15))

                        # If block is section heading, draw subtle underline accent
                        if block_type == "section_heading":
                            pdf_page.draw_line(fitz.Point(x0, min(page_h - 10, y1 + 2)), fitz.Point(min(page_w - 20, x0 + 120), min(page_h - 10, y1 + 2)), color=(0.17, 0.42, 0.69), width=0.8)

                    else:
                        # Fallback for blocks without bbox
                        y_offset = 40.0 + (p.get("paragraph", 1) * 22.0)
                        if y_offset < (page_h - 40):
                            rect = fitz.Rect(40, y_offset, page_w - 40, y_offset + 20)
                            pdf_page.insert_textbox(rect, txt, fontsize=10, fontname=font_name, align=align_code)

                # Bottom footer line & page number
                pass

            doc.save(output_path)
            doc.close()
            logger.info(f"PyMuPDF high-fidelity bounding-box layout PDF successfully generated at {output_path}")
            return True
        except Exception as e:
            logger.warning(f"PyMuPDF bounding-box PDF generation failed: {e}. ReportLab fallback will be used.")
            return False

    @staticmethod
    def generate_translated_pdf(
        doc_id: str,
        filename: str,
        paragraphs: List[Dict[str, Any]],
        metadata: Dict[str, Any],
        output_path: Optional[str] = None
    ) -> str:
        """Generates English PDF file and returns output file path."""
        if not output_path:
            output_filename = f"translated_{doc_id}_{filename}.pdf"
            output_path = os.path.join(settings.TRANSLATED_DIR, output_filename)

        # 1. Try In-Place PDF Text Redaction & Replacement to preserve images/formatting
        orig_path = metadata.get("original_pdf_path") or metadata.get("temp_input_path")
        if orig_path and os.path.exists(orig_path):
            ext = orig_path.lower().split('.')[-1]
            if ext == "pdf":
                success = PDFGenerationService.generate_in_place_redacted_pdf(
                    orig_path, paragraphs, metadata, output_path
                )
                if success and os.path.exists(output_path):
                    return output_path
            elif ext in ["png", "jpg", "jpeg", "tiff", "bmp"]:
                # Use dedicated image overlay engine (scales OCR bboxes, covers original text, enlarges font to fit)
                success = PDFGenerationService.generate_image_overlay_pdf(
                    orig_path, paragraphs, metadata, output_path
                )
                if success and os.path.exists(output_path):
                    return output_path

        # 2. Try PyMuPDF Bounding-Box Layout Reconstruction for Scanned Images
        if paragraphs and any(p.get("bbox") for p in paragraphs):
            success = PDFGenerationService.generate_reconstructed_fitz_pdf(
                doc_id, filename, paragraphs, metadata, output_path
            )
            if success and os.path.exists(output_path):
                return output_path

        try:
            doc = SimpleDocTemplate(
                output_path,
                pagesize=letter,
                rightMargin=40, leftMargin=40,
                topMargin=40, bottomMargin=40
            )

            styles = getSampleStyleSheet()
            
            title_style = ParagraphStyle(
                'DocTitle',
                parent=styles['Heading1'],
                fontSize=14,
                leading=18,
                alignment=1, # Center
                textColor=colors.HexColor('#1a365d'),
                spaceAfter=12
            )

            header_style = ParagraphStyle(
                'DocHeader',
                parent=styles['Heading2'],
                fontSize=11,
                leading=14,
                textColor=colors.HexColor('#2b6cb0'),
                spaceBefore=8,
                spaceAfter=6
            )

            body_style = ParagraphStyle(
                'DocBody',
                parent=styles['Normal'],
                fontSize=10,
                leading=14,
                spaceAfter=8,
                textColor=colors.HexColor('#2d3748')
            )

            meta_style = ParagraphStyle(
                'MetaText',
                parent=styles['Normal'],
                fontSize=8,
                leading=11,
                textColor=colors.HexColor('#4a5568')
            )

            list_style = ParagraphStyle(
                'DocList',
                parent=styles['Normal'],
                fontSize=10,
                leading=14,
                leftIndent=20,
                firstLineIndent=-14,
                spaceAfter=6,
                textColor=colors.HexColor('#2d3748')
            )

            story = []
            from backend.utils.unicode_utils import normalize_indic_digits

            import re
            p_idx = 0
            while p_idx < len(paragraphs):
                p = paragraphs[p_idx]
                grid = p.get("translated_table_grid") or p.get("table_grid")
                block_type = p.get("block_type", "paragraph")

                # Structured Multi-Row Table Grid Rendering
                if (block_type == "table" or grid) and grid:
                    try:
                        table_data = []
                        for r_idx, row in enumerate(grid):
                            row_flowables = []
                            for c_val in row:
                                c_str = normalize_indic_digits(str(c_val or "")).strip()
                                c_str = re.sub(r'[\u0900-\u0DFF]', '', c_str).strip()
                                c_style = ParagraphStyle(f'TCell_{r_idx}_{p_idx}', parent=body_style, fontSize=8.5, leading=11)
                                if r_idx == 0:
                                    c_style.fontName = 'Helvetica-Bold'
                                    c_style.textColor = colors.white
                                row_flowables.append(Paragraph(c_str if c_str else "&nbsp;", c_style))
                            table_data.append(row_flowables)

                        col_count = max(len(r) for r in grid) if grid else 1
                        avail_w = 520
                        col_w = avail_w / float(max(1, col_count))
                        col_widths = [col_w] * col_count

                        rl_table = Table(table_data, colWidths=col_widths)
                        rl_table.setStyle(TableStyle([
                            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e4d35')),
                            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                            ('VALIGN', (0,0), (-1,-1), 'TOP'),
                            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e0')),
                            ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#ffffff')),
                            ('TOPPADDING', (0,0), (-1,-1), 5),
                            ('BOTTOMPADDING', (0,0), (-1,-1), 5),
                            ('LEFTPADDING', (0,0), (-1,-1), 6),
                            ('RIGHTPADDING', (0,0), (-1,-1), 6),
                        ]))
                        story.append(rl_table)
                        story.append(Spacer(1, 10))
                        p_idx += 1
                        continue
                    except Exception as te:
                        logger.warning(f"ReportLab table flowable generation failed: {te}")

                trans_text = p.get("translated_text", "")
                if not trans_text:
                    p_idx += 1
                    continue

                # Standardize digits, currency (₹ → Rs. ), and clean black box markers
                strip_txt = normalize_indic_digits(trans_text).strip()
                strip_txt = re.sub(r'[\u0900-\u0DFF]', '', strip_txt).strip()
                if not strip_txt:
                    p_idx += 1
                    continue
                
                # Check if current paragraph is ONLY a list number marker (e.g. "1.", "(a)", "1)")
                if re.match(r'^(?:\d+[\.\)]|\([a-z0-9]+\)|[•\-\*])\s*$', strip_txt, re.IGNORECASE) and p_idx + 1 < len(paragraphs):
                    next_trans = paragraphs[p_idx + 1].get("translated_text", "").strip()
                    if next_trans:
                        strip_txt = f"{strip_txt} {normalize_indic_digits(next_trans).strip()}"
                        p_idx += 1

                # Detect side-by-side signature blocks (e.g. Secretary & Chairperson)
                is_sig_block = bool(re.search(r'\b(?:Suhas\s+Kulkarni|Secretary|Chairperson|President|Dr\.\s+Anita\s+Joshi)\b', strip_txt, re.IGNORECASE))
                if is_sig_block and p_idx + 1 < len(paragraphs):
                    next_sig_txt = normalize_indic_digits(paragraphs[p_idx + 1].get("translated_text", "")).strip()
                    next_sig_txt = re.sub(r'[\u0900-\u0DFF]', '', next_sig_txt).strip()
                    if next_sig_txt and any(k in next_sig_txt.lower() for k in ["joshi", "chairperson", "president", "secretary", "kulkarni"]):
                        sig_table_data = [[
                            Paragraph(f"<b>{strip_txt}</b>", body_style),
                            Paragraph(f"<b>{next_sig_txt}</b>", ParagraphStyle('RightSig', parent=body_style, alignment=2))
                        ]]
                        sig_table = Table(sig_table_data, colWidths=[260, 260])
                        sig_table.setStyle(TableStyle([
                            ('VALIGN', (0,0), (-1,-1), 'TOP'),
                            ('TOPPADDING', (0,0), (-1,-1), 12),
                            ('BOTTOMPADDING', (0,0), (-1,-1), 12),
                        ]))
                        story.append(sig_table)
                        p_idx += 2
                        continue

                # Table cell format (key | value)
                if " | " in strip_txt:
                    cells = [c.strip() for c in strip_txt.split(" | ")]
                    if len(cells) >= 2:
                        t_data = [[Paragraph(f"<b>{cells[0]}</b>", body_style), Paragraph(" | ".join(cells[1:]), body_style)]]
                        cell_table = Table(t_data, colWidths=[180, 340])
                        cell_table.setStyle(TableStyle([
                            ('VALIGN', (0,0), (-1,-1), 'TOP'),
                            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
                            ('TOPPADDING', (0,0), (-1,-1), 2),
                        ]))
                        story.append(cell_table)
                        p_idx += 1
                        continue

                # Replace newlines with ReportLab <br/> tags to preserve alignment and sub-points
                strip_txt = strip_txt.replace('\n', '<br/>\n')

                # Title / Main Header styling
                if p_idx == 0 and len(strip_txt) < 120:
                    story.append(Paragraph(f"<b>{strip_txt}</b>", title_style))
                # Numbered list or bullet point
                elif re.match(r'^(?:\d+[\.\)]|\([a-z0-9]+\)|[•\-\*])\s+', strip_txt, re.IGNORECASE):
                    story.append(Paragraph(strip_txt, list_style))
                else:
                    story.append(Paragraph(strip_txt, body_style))
                
                p_idx += 1

            # 4. Certification Footer
            story.append(Spacer(1, 15))
            story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor('#a0aec0'), spaceAfter=8))
            footer_text = "<i>Certified English Translation generated by AI Multilingual Document Translation System.</i>"
            story.append(Paragraph(footer_text, meta_style))

            doc.build(story)
            logger.info(f"Generated translated PDF: {output_path}")
            return output_path

        except Exception as e:
            logger.error(f"Failed to generate translated PDF for doc {doc_id}: {e}")
            return ""

    @staticmethod
    def generate_translated_docx(
        doc_id: str,
        filename: str,
        paragraphs: List[Dict[str, Any]],
        metadata: Dict[str, Any],
        original_path: Optional[str] = None,
        output_path: Optional[str] = None
    ) -> str:
        """Generates English Word DOCX document matching original layout."""
        if not output_path:
            output_filename = f"translated_{doc_id}_{filename}"
            if not output_filename.endswith(".docx"):
                output_filename = f"{output_filename}.docx"
            output_path = os.path.join(settings.TRANSLATED_DIR, output_filename)

        # 1. Try In-Place DOCX replacement preserving exact original document styles, tables, borders, and headers
        if original_path and os.path.exists(original_path) and original_path.lower().endswith(".docx"):
            try:
                # pyrefly: ignore [missing-import]
                from docx import Document
                from backend.services.translation_service import translation_engine
                
                doc = Document(original_path)
                
                for p in doc.paragraphs:
                    if p.text.strip():
                        trans = translation_engine.translate_paragraph(p.text, "auto")
                        if p.runs:
                            p.runs[0].text = trans
                            for r in p.runs[1:]:
                                r.text = ""
                        else:
                            p.text = trans
                            
                for table in doc.tables:
                    for row in table.rows:
                        for cell in row.cells:
                            for cp in cell.paragraphs:
                                if cp.text.strip():
                                    ctrans = translation_engine.translate_paragraph(cp.text, "auto")
                                    if cp.runs:
                                        cp.runs[0].text = ctrans
                                        for r in cp.runs[1:]:
                                            r.text = ""
                                    else:
                                        cp.text = ctrans
                                        
                doc.save(output_path)
                logger.info(f"Generated in-place translated DOCX preserving original formatting: {output_path}")
                return output_path
            except Exception as e:
                logger.warning(f"In-place DOCX translation failed ({e}), falling back to structured template generation.")

        # 2. Fallback structured DOCX template generation
        try:
            # pyrefly: ignore [missing-import]
            from docx import Document
            doc = Document()
            doc.add_heading(f"ENGLISH TRANSLATION: {metadata.get('subject', filename)}", level=1)
            doc.add_paragraph(f"State: {metadata.get('state', 'N/A')} | Department: {metadata.get('department', 'N/A')} | Doc No: {metadata.get('doc_number', 'N/A')} | Date: {metadata.get('date', 'N/A')}")
            doc.add_paragraph("=" * 60)

            for p in paragraphs:
                grid = p.get("translated_table_grid") or p.get("table_grid")
                if (p.get("block_type") == "table" or grid) and grid:
                    try:
                        rows_cnt = len(grid)
                        cols_cnt = max(len(r) for r in grid)
                        t_obj = doc.add_table(rows=rows_cnt, cols=cols_cnt)
                        t_obj.style = 'Table Grid'
                        for r_idx, row in enumerate(grid):
                            for c_idx, cell_val in enumerate(row):
                                if c_idx < cols_cnt:
                                    cell = t_obj.cell(r_idx, c_idx)
                                    cell.text = str(cell_val or "").strip()
                        doc.add_paragraph()
                        continue
                    except Exception as te:
                        logger.warning(f"DOCX table fallback generation error: {te}")

                trans_text = p.get("translated_text", "")
                if trans_text:
                    doc.add_paragraph(trans_text)

            doc.add_paragraph("-" * 60)
            doc.add_paragraph("Certified English Translation generated by AI Multilingual Document Intelligence System.")
            doc.save(output_path)
            logger.info(f"Generated translated DOCX: {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate translated DOCX for doc {doc_id}: {e}")
            return ""

    @staticmethod
    def generate_translated_txt(
        doc_id: str,
        filename: str,
        paragraphs: List[Dict[str, Any]],
        metadata: Dict[str, Any],
        original_path: Optional[str] = None,
        output_path: Optional[str] = None
    ) -> str:
        """Generates English Plain Text file matching original layout."""
        if not output_path:
            output_filename = f"translated_{doc_id}_{filename}"
            if not output_filename.endswith(".txt"):
                output_filename = f"{output_filename}.txt"
            output_path = os.path.join(settings.TRANSLATED_DIR, output_filename)

        try:
            lines = [
                f"OFFICIAL ENGLISH TRANSLATION - {filename.upper()}",
                f"State: {metadata.get('state', 'N/A')}",
                f"Department: {metadata.get('department', 'N/A')}",
                f"Doc Number: {metadata.get('doc_number', 'N/A')}",
                f"Date: {metadata.get('date', 'N/A')}",
                "=" * 60,
                ""
            ]
            for p in paragraphs:
                trans_text = p.get("translated_text", "")
                if trans_text:
                    lines.append(trans_text)
                    lines.append("")

            lines.append("-" * 60)
            lines.append("Certified English Translation generated by AI Multilingual Document Intelligence System.")
            
            with open(output_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            logger.info(f"Generated translated TXT: {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate translated TXT for doc {doc_id}: {e}")
            return ""

    @staticmethod
    def generate_translated_image(
        doc_id: str,
        filename: str,
        paragraphs: List[Dict[str, Any]],
        metadata: Dict[str, Any],
        img_format: str = "png",
        original_path: Optional[str] = None,
        output_path: Optional[str] = None
    ) -> str:
        """Generates English Image file (.png, .jpg, etc.) matching original layout."""
        if not output_path:
            ext = img_format.lower().lstrip('.')
            if ext in ['jpeg', 'jpg']:
                ext = 'jpg'
            elif ext not in ['png', 'jpg', 'tiff', 'bmp']:
                ext = 'png'

            base_name = os.path.splitext(filename)[0]
            output_filename = f"translated_{doc_id}_{base_name}.{ext}"
            output_path = os.path.join(settings.TRANSLATED_DIR, output_filename)

        try:
            # pyrefly: ignore [missing-import]
            from PIL import Image, ImageDraw, ImageFont
            import textwrap

            width = 1200
            lines_text = []
            for p in paragraphs:
                txt = p.get("translated_text", "").strip()
                if txt:
                    wrapped = textwrap.wrap(txt, width=90)
                    lines_text.extend(wrapped)
                    lines_text.append("")

            line_height = 32
            header_height = 250
            body_height = max(400, len(lines_text) * line_height + 100)
            total_height = header_height + body_height + 100

            img = Image.new("RGB", (width, total_height), color=(250, 252, 255))
            draw = ImageDraw.Draw(img)

            # Draw Header Banner
            draw.rectangle([(0, 0), (width, 140)], fill=(26, 54, 93))
            
            state_text = str(metadata.get("state", "DOCUMENT TRANSLATION")).upper()
            dept_text = str(metadata.get("department", "OFFICIAL TRANSLATION")).upper()
            
            draw.text((width // 2, 40), state_text, fill=(255, 255, 255), anchor="mm")
            draw.text((width // 2, 85), dept_text, fill=(226, 232, 240), anchor="mm")

            # Metadata Table Box
            draw.rectangle([(40, 160), (width - 40, 230)], fill=(237, 242, 247), outline=(203, 213, 224), width=2)
            meta_line1 = f"Doc No: {metadata.get('doc_number', 'N/A')}   |   Date: {metadata.get('date', 'N/A')}   |   Category: {metadata.get('doc_category', 'Official')}"
            meta_line2 = f"Subject: {str(metadata.get('subject', 'N/A'))[:90]}"
            draw.text((60, 175), meta_line1, fill=(45, 55, 72))
            draw.text((60, 202), meta_line2, fill=(45, 55, 72))

            # Document Title Header
            draw.text((40, 255), "TRANSLATED DOCUMENT CONTENT (ENGLISH)", fill=(43, 108, 176))
            draw.line([(40, 285), (width - 40, 285)], fill=(203, 213, 224), width=2)

            # Content lines
            y_cursor = 305
            for line in lines_text:
                if line:
                    draw.text((50, y_cursor), line, fill=(45, 55, 72))
                y_cursor += line_height

            # Footer
            draw.line([(40, y_cursor + 10), (width - 40, y_cursor + 10)], fill=(160, 174, 192), width=1)
            draw.text((40, y_cursor + 25), "Certified English Translation generated by AI Multilingual Document Intelligence System.", fill=(113, 128, 150))

            if ext in ['jpg', 'jpeg']:
                img = img.convert("RGB")
                img.save(output_path, "JPEG", quality=92)
            else:
                img.save(output_path)

            logger.info(f"Generated translated image: {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate translated image for doc {doc_id}: {e}")
            return ""

pdf_generator = PDFGenerationService()

