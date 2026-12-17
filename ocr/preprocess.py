from pathlib import Path
import cv2
import numpy as np


def load_image(image_path: str | Path) -> tuple[np.ndarray, tuple[int, int]]:
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not read image at {image_path}")
    h, w = img.shape[:2]
    return img, (w, h)


def upscale_if_small(img: np.ndarray, min_width: int = 1400) -> tuple[np.ndarray, float]:
    h, w = img.shape[:2]
    if w >= min_width:
        return img, 1.0
    scale = min(2.5, min_width / max(w, 1))
    resized = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    return resized, scale


def build_ocr_variants(bgr_img: np.ndarray) -> list[tuple[str, np.ndarray]]:
    """
    Returns enhanced grayscale/RGB variants to recover text from glossy,
    low-contrast, tiny-print, or light-on-dark labels.
    """
    # 1. Glare-suppressed CLAHE + unsharp mask
    lab = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2LAB)
    l_chan, a_chan, b_chan = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    cl = clahe.apply(l_chan)
    enhanced_bgr = cv2.cvtColor(cv2.merge((cl, a_chan, b_chan)), cv2.COLOR_LAB2BGR)
    denoised = cv2.bilateralFilter(enhanced_bgr, d=5, sigmaColor=45, sigmaSpace=45)

    gray = cv2.cvtColor(denoised, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (0, 0), sigmaX=1.2)
    sharpened = cv2.addWeighted(gray, 1.5, blur, -0.5, 0)

    # 2. Adaptive threshold (handles uneven lighting / shadows)
    adaptive = cv2.adaptiveThreshold(
        sharpened, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
    )

    # 3. Inverted Otsu (handles white text printed on dark foil/bottles)
    _, otsu_inv = cv2.threshold(sharpened, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    return [
        ("clahe_sharp", sharpened),
        ("adaptive_bin", adaptive),
        ("inverted_otsu", otsu_inv),
    ]