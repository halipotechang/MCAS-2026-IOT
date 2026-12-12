"""檢查 USB 攝影機：實際解析度、FPS、亮度。不存任何影像。

    python tools/check_camera.py [攝影機編號]
"""
import os, sys, time
import cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from detector import open_camera

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 0
cap = open_camera(idx, 640, 480, 30)
print("格式", int(cap.get(cv2.CAP_PROP_FOURCC)).to_bytes(4, "little").decode(errors="ignore"))
n, t0, bright = 0, time.time(), 0.0
while time.time() - t0 < 3:
    ok, f = cap.read()
    if ok:
        n += 1
        bright = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).mean()
h, w = (f.shape[:2] if n else (0, 0))
print(f"解析度 {w}x{h}，實測 {n / 3:.1f} FPS，平均亮度 {bright:.0f}/255")
print("亮度 < 80 時系統會自動啟用 CLAHE" if bright < 80 else "光線充足")
cap.release()
