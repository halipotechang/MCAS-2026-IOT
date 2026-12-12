"""影像管線：擷取 → 前處理 (CLAHE) → MediaPipe FaceLandmarker → EAR/MAR → 疲勞判斷。"""
import csv
import json
import os
import platform
import threading
import time
from datetime import datetime

import cv2
import mediapipe as mp

from config import Config
from fatigue import FatigueMonitor
from metrics import (LEFT_EYE, MOUTH_CORNERS, MOUTH_PAIRS, RIGHT_EYE,
                     eye_aspect_ratio, landmarks_to_pixels, mouth_aspect_ratio)


def open_camera(idx, width, height, fps):
    """開啟 USB 攝影機。先試 MJPG（多數 webcam 要用它才有 640x480@30），
    讀不到畫面就退回攝影機原生格式（例如 PS Eye 只有 YUYV）。"""
    backend = cv2.CAP_V4L2 if platform.system() == "Linux" else cv2.CAP_ANY
    for fourcc in ("MJPG", None):
        cap = cv2.VideoCapture(idx, backend)
        if fourcc:
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fourcc))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_FPS, fps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)   # 只留最新一幀，降低延遲
        if cap.isOpened():
            ok = any(cap.read()[0] for _ in range(5))
            if ok:
                return cap
        cap.release()
    raise RuntimeError(f"無法開啟攝影機 /dev/video{idx}")


class SessionLogger:
    """把每幀數值與事件寫到 logs/session_*/，供 evaluate.py 分析。不存任何影像。"""

    FIELDS = ["t", "wall", "fps", "proc_ms", "face", "ear_raw", "ear", "mar",
              "threshold", "closed", "closed_s", "face_lost_s", "perclos", "level", "clahe"]

    def __init__(self, root="logs"):
        name = datetime.now().strftime("session_%Y%m%d_%H%M%S")
        self.dir = os.path.join(root, name)
        os.makedirs(self.dir, exist_ok=True)
        self._f = open(os.path.join(self.dir, "frames.csv"), "w", newline="")
        self._w = csv.DictWriter(self._f, fieldnames=self.FIELDS, extrasaction="ignore")
        self._w.writeheader()
        self._e = open(os.path.join(self.dir, "events.jsonl"), "w")
        self._lock = threading.Lock()
        self._n = 0

    def frame(self, row):
        with self._lock:
            self._w.writerow(row)
            self._n += 1
            if self._n % 60 == 0:
                self._f.flush()

    def event(self, ev):
        with self._lock:
            self._e.write(json.dumps(ev, ensure_ascii=False) + "\n")
            self._e.flush()

    def close(self):
        with self._lock:
            self._f.close()
            self._e.close()


class Pipeline:
    def __init__(self, cfg: Config, source, model_path, emit, logger=None, preview=False):
        self.cfg = cfg
        self.source = source
        self.model_path = model_path
        self.emit = emit                  # emit(event_name, payload)
        self.logger = logger
        self.preview = preview
        self.monitor = FatigueMonitor(cfg)
        self.running = False
        self._cmd_lock = threading.Lock()
        self._pending_calib = True        # 啟動後自動校正
        self._jpeg = None
        self._jpeg_lock = threading.Lock()
        self._preview_seen = 0.0
        self._clahe = cv2.createCLAHE(clipLimit=cfg.clahe_clip, tileGridSize=(8, 8))
        self.alert_emit_times = {}        # alert id -> monotonic emit time（量延遲用）
        self._alert_id = 0
        self.last_state = None

    # ---------------------------------------------------------------- 指令
    def request_calibration(self):
        with self._cmd_lock:
            self._pending_calib = True

    def get_jpeg(self):
        self._preview_seen = time.monotonic()
        with self._jpeg_lock:
            return self._jpeg

    # ---------------------------------------------------------------- 擷取
    def _open_capture(self):
        cfg = self.cfg
        is_file = isinstance(self.source, str) and not self.source.isdigit()
        if is_file:
            cap = cv2.VideoCapture(self.source)
        else:
            cap = open_camera(int(self.source), cfg.width, cfg.height, cfg.fps)
        if not cap.isOpened():
            raise RuntimeError(f"無法開啟影像來源：{self.source}")
        return cap, is_file

    def _preprocess(self, frame):
        if self.cfg.flip:
            frame = cv2.flip(frame, 1)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        used_clahe = False
        if gray.mean() < self.cfg.clahe_brightness:
            # 只對亮度通道做 CLAHE，避免色偏
            lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
            lab[:, :, 0] = self._clahe.apply(lab[:, :, 0])
            frame = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
            used_clahe = True
        return frame, used_clahe

    # ---------------------------------------------------------------- 主迴圈
    def run(self):
        cfg = self.cfg
        cap, is_file = self._open_capture()
        options = mp.tasks.vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=self.model_path),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_faces=1,                    # 只追蹤駕駛一張臉
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        landmarker = mp.tasks.vision.FaceLandmarker.create_from_options(options)
        file_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        t0 = time.monotonic()
        last_ts_ms = -1
        fps_ema, prev_cap = None, None
        frame_idx = 0
        self.running = True
        try:
            while self.running:
                ok, frame = cap.read()
                if not ok:
                    if is_file:
                        break
                    time.sleep(0.01)
                    continue
                t_cap = time.monotonic()
                if is_file:
                    # 影片以原始速度播放，邏輯時間用影片時間
                    t_logic = t0 + frame_idx / file_fps
                    delay = t_logic - t_cap
                    if delay > 0:
                        time.sleep(delay)
                    t_cap = time.monotonic()
                else:
                    t_logic = t_cap
                frame_idx += 1

                with self._cmd_lock:
                    if self._pending_calib:
                        self._pending_calib = False
                        self.monitor.start_calibration(t_logic)

                frame, used_clahe = self._preprocess(frame)
                h, w = frame.shape[:2]
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                ts_ms = int((t_logic - t0) * 1000)
                if ts_ms <= last_ts_ms:
                    ts_ms = last_ts_ms + 1
                last_ts_ms = ts_ms
                result = landmarker.detect_for_video(
                    mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts_ms)

                face = bool(result.face_landmarks)
                ear_raw = mar_raw = None
                pts = None
                if face:
                    pts = landmarks_to_pixels(result.face_landmarks[0], w, h)
                    ear_raw = (eye_aspect_ratio(pts, LEFT_EYE) +
                               eye_aspect_ratio(pts, RIGHT_EYE)) / 2.0
                    mar_raw = mouth_aspect_ratio(pts)

                state, events = self.monitor.update(t_logic, ear_raw, mar_raw, face)

                if prev_cap is not None:
                    inst = 1.0 / max(1e-3, t_cap - prev_cap)
                    fps_ema = inst if fps_ema is None else 0.9 * fps_ema + 0.1 * inst
                prev_cap = t_cap
                proc_ms = (time.monotonic() - t_cap) * 1000.0

                state.update({
                    "fps": round(fps_ema or 0.0, 1),
                    "proc_ms": round(proc_ms, 1),
                    "clahe": used_clahe,
                    "wall": time.time(),
                    "t": round(t_logic - t0, 3),
                })
                self.last_state = state
                if frame_idx % cfg.emit_every_n == 0 or events:
                    self.emit("status", state)
                for ev in events:
                    ev = dict(ev)
                    ev["t"] = round(ev["t"] - t0, 3)
                    if "start" in ev:
                        ev["start"] = round(ev["start"] - t0, 3)
                    ev["wall"] = time.time()
                    if ev["type"] in ("alert_start", "alert_escalate"):
                        self._alert_id += 1
                        ev["id"] = self._alert_id
                        ev["proc_ms"] = state["proc_ms"]
                        self.alert_emit_times[self._alert_id] = (time.monotonic(), state["proc_ms"])
                    self.emit("event", ev)
                    if self.logger:
                        self.logger.event(ev)
                if self.logger:
                    self.logger.frame(state)

                if self.preview and time.monotonic() - self._preview_seen < 3.0:
                    self._update_preview(frame, pts, state)
        finally:
            landmarker.close()
            cap.release()
            self.running = False
            self.emit("event", {"type": "source_ended", "wall": time.time()})

    # ---------------------------------------------------------------- 預覽
    def _update_preview(self, frame, pts, state):
        img = frame.copy()
        if pts is not None:
            color = (0, 0, 255) if state["closed"] else (0, 220, 0)
            for i in LEFT_EYE + RIGHT_EYE:
                cv2.circle(img, (int(pts[i][0]), int(pts[i][1])), 2, color, -1)
            for a, b in ((LEFT_EYE[0], LEFT_EYE[3]), (RIGHT_EYE[0], RIGHT_EYE[3])):
                cv2.line(img, tuple(map(int, pts[a])), tuple(map(int, pts[b])), color, 1)
            for i in MOUTH_CORNERS + tuple(x for p in MOUTH_PAIRS for x in p):
                cv2.circle(img, (int(pts[i][0]), int(pts[i][1])), 2, (255, 180, 0), -1)
        ear = state["ear"]
        txt = f"EAR {ear:.3f}" if ear is not None else "NO FACE"
        cv2.putText(img, txt, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        cv2.putText(img, f"{state['fps']:.0f} FPS", (10, 56), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (255, 255, 255), 1)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, self.cfg.preview_jpeg_quality])
        if ok:
            with self._jpeg_lock:
                self._jpeg = buf.tobytes()
