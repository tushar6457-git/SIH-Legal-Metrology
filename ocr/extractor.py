from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
import os
import re
import shutil
import cv2
import numpy as np
import pytesseract
from PIL import Image

from .curvature import unwarp_cylindrical_label
from .preprocess import build_ocr_variants, load_image, upscale_if_small


@dataclass
class OcrLine:
    text: str
    confidence: float
    bbox: tuple[int, int, int, int]  # x, y, width, height in original image px
    orientation_deg: int = 0
    pass_source: str = "standard"


@dataclass
class OcrResult:
    engine: str
    image_width_px: int
    image_height_px: int
    lines: list[OcrLine]
    full_text: str


def _configure_tesseract():
    if shutil.which("tesseract"):
        return
    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    ]
    for path in candidates:
        if os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            return
    raise RuntimeError(
        "Tesseract binary not found. Install via: winget install -e --id UB-Mannheim.TesseractOCR"
    )


def _clean_lmpc_ocr_noise(text: str) -> str:
    s = text.strip()
    s = re.sub(r"\bN\.?\s*R\.?\s*P\.?(?=\s|$|:)", "MRP", s, flags=re.IGNORECASE)
    # Recover common Tesseract misreads of '₹' (¥, F, €) immediately before digits after MRP/USP
    s = re.sub(
        r"((?:M\.?\s*R\.?\s*P\.?|USP|Price)\s*[:\-]?\s*)[¥€F]\s*(?=\d)",
        r"\1₹",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"(?<=\d)[Oo](?=\d)", "0", s)
    s = re.sub(r"(?<=\d)[Il](?=\d)", "1", s)
    s = re.sub(
        r"(\d)\s*[Oo]{2,}\s*(g|kg|ml|l)\b",
        lambda m: f"{m.group(1)}00 {m.group(2)}",
        s,
        flags=re.IGNORECASE,
    )
    return s


def _is_meaningful_text(text: str, conf: float) -> bool:
    if conf < 0.45 or len(text) < 3:
        return False
    alnum = sum(1 for ch in text if ch.isalnum())
    return (alnum / max(len(text), 1)) >= 0.50


def _group_tesseract_lines(gray_img: np.ndarray, scale: float, psm: int = 6) -> list[OcrLine]:
    config = f"--oem 3 --psm {psm}"
    data = pytesseract.image_to_data(
        Image.fromarray(gray_img),
        config=config,
        output_type=pytesseract.Output.DICT,
    )
    grouped: dict[tuple[int, int, int], list[tuple[str, float, int, int, int, int]]] = {}
    n = len(data["text"])
    for i in range(n):
        word = (data["text"][i] or "").strip()
        conf = float(data["conf"][i])
        if not word or conf < 35:
            continue
        key = (int(data["block_num"][i]), int(data["par_num"][i]), int(data["line_num"][i]))
        grouped.setdefault(key, []).append(
            (
                word,
                conf / 100.0,
                int(data["left"][i]),
                int(data["top"][i]),
                int(data["width"][i]),
                int(data["height"][i]),
            )
        )

    lines: list[OcrLine] = []
    for words in grouped.values():
        text = _clean_lmpc_ocr_noise(" ".join(w[0] for w in words))
        avg_conf = round(sum(w[1] for w in words) / len(words), 4)
        if not _is_meaningful_text(text, avg_conf):
            continue
        x1 = min(w[2] for w in words)
        y1 = min(w[3] for w in words)
        x2 = max(w[2] + w[4] for w in words)
        y2 = max(w[3] + w[5] for w in words)
        lines.append(
            OcrLine(
                text=text,
                confidence=avg_conf,
                bbox=(
                    int(x1 / scale),
                    int(y1 / scale),
                    max(1, int((x2 - x1) / scale)),
                    max(1, int((y2 - y1) / scale)),
                ),
            )
        )
    return lines


def _map_rotated_bbox(
    bbox: tuple[int, int, int, int], orig_w: int, orig_h: int, deg: int
) -> tuple[int, int, int, int]:
    rx, ry, rw, rh = bbox
    if deg == 90:
        return (ry, max(0, orig_h - (rx + rw)), rh, rw)
    if deg == 180:
        return (max(0, orig_w - (rx + rw)), max(0, orig_h - (ry + rh)), rw, rh)
    if deg == 270:
        return (max(0, orig_w - (ry + rh)), rx, rh, rw)
    return bbox


def _merge_lines(existing: list[OcrLine], incoming: list[OcrLine]) -> list[OcrLine]:
    merged = list(existing)
    for cand in incoming:
        norm_c = cand.text.lower()
        duplicate = False
        for i, prev in enumerate(merged):
            sim = SequenceMatcher(None, norm_c, prev.text.lower()).ratio()
            if sim > 0.84:
                duplicate = True
                if cand.confidence > prev.confidence:
                    merged[i] = cand
                break
        if not duplicate:
            merged.append(cand)
    return merged


def extract_label_text(
    image_path: str | Path,
    *,
    is_curved: bool = False,
    curvature_strength: float = 0.75,
    vertical_bow: float = 0.0,
    scan_rotated_text: bool = True,
) -> OcrResult:
    _configure_tesseract()
    bgr_orig, (orig_w, orig_h) = load_image(image_path)
    scaled_bgr, scale = upscale_if_small(bgr_orig)
    variants = build_ocr_variants(scaled_bgr)

    # Pass 1 & 2: 0-degree passes (CLAHE sharp + inverted for dark labels)
    all_lines = _group_tesseract_lines(variants[0][1], scale, psm=6)
    inv_lines = _group_tesseract_lines(variants[2][1], scale, psm=6)
    for line in inv_lines:
        line.pass_source = "inverted_otsu"
    all_lines = _merge_lines(all_lines, inv_lines)

    # Pass 2b: Adaptive threshold fallback for uneven shadows/glare when few lines were recovered
    if len(all_lines) < 3:
        adapt_lines = _group_tesseract_lines(variants[1][1], scale, psm=6)
        for line in adapt_lines:
            line.pass_source = "adaptive_bin"
        all_lines = _merge_lines(all_lines, adapt_lines)

    # Pass 3: Cylindrical Unwarping
    if is_curved:
        unwarped = unwarp_cylindrical_label(
            scaled_bgr,
            curvature_strength=curvature_strength,
            vertical_bow=vertical_bow,
        )
        u_sharp = build_ocr_variants(unwarped)[0][1]
        u_lines = _group_tesseract_lines(u_sharp, scale, psm=6)
        for line in u_lines:
            line.pass_source = "unwarped_clahe_sharp"
        all_lines = _merge_lines(all_lines, u_lines)

    # Pass 4: Check 90°, 180°, and 270°, keeping the stronger orientation only if 0° isn't already dominant
    if scan_rotated_text:
        base_gray = variants[0][1]
        std_score = sum(ln.confidence * len(ln.text) for ln in all_lines if ln.confidence >= 0.65)
        rot_candidates: list[tuple[float, int, list[OcrLine]]] = []
        for deg, rot_code in [
            (90, cv2.ROTATE_90_CLOCKWISE),
            (180, cv2.ROTATE_180),
            (270, cv2.ROTATE_90_COUNTERCLOCKWISE),
        ]:
            rot_img = cv2.rotate(base_gray, rot_code)
            r_lines = _group_tesseract_lines(rot_img, scale, psm=6)
            valid = [
                ln for ln in r_lines
                if ln.confidence >= 0.65
                and len(ln.text) >= 4
                and (sum(c.isalnum() for c in ln.text) / max(len(ln.text), 1)) >= 0.65
            ]
            score = sum(ln.confidence * len(ln.text) for ln in valid)
            for ln in valid:
                ln.bbox = _map_rotated_bbox(ln.bbox, orig_w, orig_h, deg)
                ln.orientation_deg = deg
                ln.pass_source = f"rotated_{deg}"
            rot_candidates.append((score, deg, valid))

        rot_candidates.sort(key=lambda x: x[0], reverse=True)
        if rot_candidates and rot_candidates[0][0] > max(15.0, std_score * 0.25):
            all_lines = _merge_lines(all_lines, rot_candidates[0][2])

    full_text = "\n".join(line.text for line in all_lines)
    return OcrResult(
        engine="tesseract_multipass",
        image_width_px=orig_w,
        image_height_px=orig_h,
        lines=all_lines,
        full_text=full_text,
    )