"""量測樹莓派上 FaceLandmarker 的純推論速度（不含網頁）。

    python tools/bench.py [--width 640 --height 480 --seconds 20]
"""
import argparse, os, statistics, sys, time
import cv2, mediapipe as mp
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from detector import open_camera

ap = argparse.ArgumentParser()
ap.add_argument("--camera", type=int, default=0)
ap.add_argument("--width", type=int, default=640)
ap.add_argument("--height", type=int, default=480)
ap.add_argument("--seconds", type=float, default=20)
a = ap.parse_args()
model = os.path.join(os.path.dirname(__file__), "..", "models", "face_landmarker.task")
cap = open_camera(a.camera, a.width, a.height, 30)
opts = mp.tasks.vision.FaceLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(model_asset_path=model),
    running_mode=mp.tasks.vision.RunningMode.VIDEO, num_faces=1)
lm = mp.tasks.vision.FaceLandmarker.create_from_options(opts)
inf, frames, faces, t0 = [], 0, 0, time.monotonic()
while time.monotonic() - t0 < a.seconds:
    ok, f = cap.read()
    if not ok:
        continue
    rgb = cv2.cvtColor(cv2.flip(f, 1), cv2.COLOR_BGR2RGB)
    s = time.monotonic()
    r = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int((s - t0) * 1000))
    inf.append((time.monotonic() - s) * 1000)
    frames += 1; faces += bool(r.face_landmarks)
el = time.monotonic() - t0
print(f"{a.width}x{a.height}: 整體 {frames / el:.1f} FPS，推論平均 {statistics.mean(inf):.1f} ms "
      f"(P95 {sorted(inf)[int(len(inf) * .95)]:.1f} ms)，偵測到臉 {faces / max(frames, 1) * 100:.0f}%")
