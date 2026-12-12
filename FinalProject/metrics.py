"""幾何特徵：EAR（眼睛縱橫比）與 MAR（嘴巴縱橫比）。

特徵點編號沿用 MediaPipe Face Mesh 拓樸（FaceLandmarker 輸出 478 點，
前 468 點與 Face Mesh 相同，後 10 點為虹膜）。
"""
import math

# 計畫書 5.4 表格：p1..p6
LEFT_EYE = (33, 160, 158, 133, 153, 144)
RIGHT_EYE = (362, 385, 387, 263, 373, 380)

# 嘴巴（內唇）：左右嘴角 + 三組上下對應點
MOUTH_CORNERS = (78, 308)
MOUTH_PAIRS = ((81, 178), (13, 14), (311, 402))


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def eye_aspect_ratio(pts, idx):
    """EAR = (‖p2−p6‖ + ‖p3−p5‖) / (2‖p1−p4‖)，pts 為像素座標。"""
    p1, p2, p3, p4, p5, p6 = (pts[i] for i in idx)
    width = _dist(p1, p4)
    if width < 1e-6:
        return 0.0
    return (_dist(p2, p6) + _dist(p3, p5)) / (2.0 * width)


def mouth_aspect_ratio(pts):
    """MAR = 三組內唇垂直距離平均 / 嘴角寬度。"""
    width = _dist(pts[MOUTH_CORNERS[0]], pts[MOUTH_CORNERS[1]])
    if width < 1e-6:
        return 0.0
    vertical = sum(_dist(pts[a], pts[b]) for a, b in MOUTH_PAIRS) / len(MOUTH_PAIRS)
    return vertical / width


def landmarks_to_pixels(landmarks, w, h):
    """MediaPipe 正規化座標 → 像素座標。

    EAR 必須在像素空間計算：正規化座標的 x、y 尺度不同（640 vs 480），
    直接用會讓比值失真。
    """
    return [(lm.x * w, lm.y * h) for lm in landmarks]
