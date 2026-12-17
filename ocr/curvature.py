import math
import cv2
import numpy as np


def unwarp_cylindrical_label(
    img: np.ndarray,
    curvature_strength: float = 0.75,
    vertical_bow: float = 0.0,
) -> np.ndarray:
    """
    Rectifies a photo of a curved/cylindrical label (bottle, can, jar) by
    inversely projecting horizontal foreshortening:
        x_src = cx + (cx / sin(theta_max)) * sin(theta)
    curvature_strength: 0.1 (gentle curve) to 1.0 (full ~82 deg half-cylinder wrap).
    vertical_bow: optional vertical arc correction (-0.15 to +0.15 of image height).
    """
    h, w = img.shape[:2]
    if w < 10 or h < 10 or curvature_strength <= 0.05:
        return img

    theta_max = math.radians(20.0 + min(1.0, max(0.0, curvature_strength)) * 62.0)
    cx = (w - 1) / 2.0
    sin_max = math.sin(theta_max)

    xs = np.arange(w, dtype=np.float32)
    norm_x = (xs - cx) / max(cx, 1.0)  # [-1, 1]
    thetas = norm_x * theta_max
    x_src_1d = cx + (cx / sin_max) * np.sin(thetas)

    map_x = np.tile(x_src_1d, (h, 1)).astype(np.float32)
    ys = np.arange(h, dtype=np.float32)[:, None]

    if abs(vertical_bow) > 1e-4:
        bow_offset = (vertical_bow * h) * (1.0 - norm_x[None, :] ** 2)
        map_y = (ys + bow_offset).astype(np.float32)
    else:
        map_y = np.tile(ys, (1, w)).astype(np.float32)

    return cv2.remap(
        img,
        map_x,
        map_y,
        interpolation=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )