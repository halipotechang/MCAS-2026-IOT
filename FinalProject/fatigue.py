"""疲勞狀態判斷：個人化校正、以時間計算的閉眼長度、PERCLOS、哈欠、三級警報。

這個模組不碰影像，只吃每一幀的 (時間, EAR, MAR, 是否有臉)，
因此可以用合成資料做單元測試（見 tests/test_fatigue.py）。
"""
from collections import deque
from statistics import mean

from config import Config

LEVEL_NAMES = {0: "正常", 1: "注意", 2: "警告", 3: "危險"}


class FatigueMonitor:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.threshold = cfg.default_ear_threshold
        self.ear_open = None
        self._ear_hist = deque(maxlen=cfg.smooth_frames)
        self._mar_hist = deque(maxlen=cfg.smooth_frames)
        self._prev_t = None

        # 校正
        self.calibrating = False
        self._calib_start = None
        self._calib_samples = []

        # 閉眼 / 臉部遺失計時（以時間戳計算，不以幀數）
        self.closed_since = None
        self.face_lost_since = None
        self.open_since = None

        # PERCLOS：(t, dt, closed)
        self._perclos_buf = deque()
        self._perclos_closed = 0.0
        self._perclos_total = 0.0

        # 哈欠
        self._mouth_open_since = None
        self._yawn_counted = False
        self._yawn_times = deque()

        # 警報狀態
        self.level = 0
        self._danger_latched = False
        self._attention_until = 0.0
        self._attention_reason = ""
        self._episode = None          # 進行中的 ≥2 級警報
        self.blinks = 0
        self.total_yawns = 0

    # ------------------------------------------------------------------ 校正
    def start_calibration(self, t):
        self.calibrating = True
        self._calib_start = t
        self._calib_samples = []

    def _update_calibration(self, t, ear, face, events):
        if face and ear is not None:
            self._calib_samples.append(ear)
        elapsed = t - self._calib_start
        if elapsed >= self.cfg.calib_seconds and len(self._calib_samples) >= 10:
            # 排除最低 20%（校正時的自然眨眼），其餘取平均
            s = sorted(self._calib_samples)
            kept = s[int(len(s) * 0.2):]
            self.ear_open = mean(kept)
            self.threshold = self.ear_open * self.cfg.calib_ratio
            self.calibrating = False
            # 校正後重置統計
            self._perclos_buf.clear()
            self._perclos_closed = self._perclos_total = 0.0
            self._yawn_times.clear()
            self.blinks = 0
            self.total_yawns = 0
            events.append({"type": "calibrated", "t": t,
                           "ear_open": round(self.ear_open, 4),
                           "threshold": round(self.threshold, 4)})

    def calib_progress(self, t):
        if not self.calibrating:
            return 1.0
        return min(1.0, (t - self._calib_start) / self.cfg.calib_seconds)

    # ------------------------------------------------------------------ 主流程
    def update(self, t, ear_raw, mar_raw, face):
        """t: 影像擷取時間 (time.monotonic)。回傳 (state, events)。"""
        cfg = self.cfg
        events = []
        dt = 0.0 if self._prev_t is None else min(0.5, max(0.0, t - self._prev_t))
        self._prev_t = t

        if face:
            self._ear_hist.append(ear_raw)
            self._mar_hist.append(mar_raw)
            ear = mean(self._ear_hist)
            mar = mean(self._mar_hist)
        else:
            self._ear_hist.clear()
            self._mar_hist.clear()
            ear = mar = None

        if self.calibrating:
            self._update_calibration(t, ear, face, events)

        # --- 臉部遺失 ---
        if face:
            self.face_lost_since = None
        elif self.face_lost_since is None:
            self.face_lost_since = t
        face_lost_s = 0.0 if face else t - self.face_lost_since

        # --- 閉眼計時 ---
        closed = bool(face and ear < self.threshold)
        if closed:
            if self.closed_since is None:
                self.closed_since = t
            self.open_since = None
        else:
            if self.closed_since is not None and face:
                dur = t - self.closed_since
                if dur < cfg.warn_closed_s:
                    self.blinks += 1
                    events.append({"type": "blink", "t": t, "duration": round(dur, 3)})
            if face:
                self.closed_since = None
                if self.open_since is None:
                    self.open_since = t
            else:
                self.open_since = None
        closed_s = 0.0 if self.closed_since is None else t - self.closed_since

        # --- PERCLOS（只在有臉、非校正時累計） ---
        if face and not self.calibrating and dt > 0:
            self._perclos_buf.append((t, dt, closed))
            self._perclos_total += dt
            if closed:
                self._perclos_closed += dt
        while self._perclos_buf and t - self._perclos_buf[0][0] > cfg.perclos_window_s:
            _, odt, oc = self._perclos_buf.popleft()
            self._perclos_total -= odt
            if oc:
                self._perclos_closed -= odt
        perclos = (self._perclos_closed / self._perclos_total
                   if self._perclos_total >= cfg.perclos_min_data_s else None)

        # --- 哈欠 ---
        if face and mar is not None and mar > cfg.mar_threshold:
            if self._mouth_open_since is None:
                self._mouth_open_since = t
                self._yawn_counted = False
            if not self._yawn_counted and t - self._mouth_open_since >= cfg.yawn_min_s:
                self._yawn_counted = True
                self._yawn_times.append(t)
                self.total_yawns += 1
                events.append({"type": "yawn", "t": t})
        else:
            self._mouth_open_since = None
        while self._yawn_times and t - self._yawn_times[0] > cfg.yawn_window_s:
            self._yawn_times.popleft()
        yawns_recent = len(self._yawn_times)

        # --- 等級判斷 ---
        reason = ""
        if self.calibrating:
            level = 0
            self._danger_latched = False
        else:
            if closed_s >= cfg.danger_closed_s or face_lost_s >= cfg.face_lost_s:
                self._danger_latched = True
            elif self._danger_latched:
                # 第三級：睜眼（且看得到臉）持續 1 秒後才解除
                if self.open_since is not None and t - self.open_since >= cfg.danger_release_s:
                    self._danger_latched = False

            att_reason = ""
            if perclos is not None and perclos > cfg.perclos_threshold:
                att_reason = f"PERCLOS {perclos * 100:.0f}%"
            elif yawns_recent >= cfg.yawn_count_threshold:
                att_reason = f"1 分鐘內哈欠 {yawns_recent} 次"
            if att_reason:
                if t >= self._attention_until:
                    events.append({"type": "attention", "t": t, "reason": att_reason})
                self._attention_until = t + cfg.attention_hold_s
                self._attention_reason = att_reason

            if self._danger_latched:
                level = 3
                reason = "偵測不到臉部" if (not face and face_lost_s >= cfg.face_lost_s) \
                    else f"連續閉眼 {closed_s:.1f} 秒" if closed_s > 0 else "等待睜眼 1 秒"
            elif closed_s >= cfg.warn_closed_s:
                level = 2
                reason = f"連續閉眼 {closed_s:.1f} 秒"
            elif t < self._attention_until:
                level = 1
                reason = self._attention_reason
            else:
                level = 0

        # --- 警報事件（≥2 級為一個 episode） ---
        if level >= 2 and self._episode is None:
            self._episode = {"start": t, "peak": level, "max_closed": closed_s,
                             "max_lost": face_lost_s, "reason": reason}
            events.append({"type": "alert_start", "t": t, "level": level, "reason": reason})
        elif level >= 2:
            ep = self._episode
            if level > ep["peak"]:
                events.append({"type": "alert_escalate", "t": t, "level": level, "reason": reason})
            ep["peak"] = max(ep["peak"], level)
            ep["max_closed"] = max(ep["max_closed"], closed_s)
            ep["max_lost"] = max(ep["max_lost"], face_lost_s)
        elif self._episode is not None:
            ep = self._episode
            self._episode = None
            events.append({"type": "alert_end", "t": t, "start": ep["start"],
                           "peak": ep["peak"],
                           "duration": round(t - ep["start"], 2),
                           "max_closed": round(ep["max_closed"], 2),
                           "max_lost": round(ep["max_lost"], 2)})
        self.level = level

        state = {
            "ear": None if ear is None else round(ear, 4),
            "ear_raw": None if ear_raw is None else round(ear_raw, 4),
            "mar": None if mar is None else round(mar, 4),
            "threshold": round(self.threshold, 4),
            "ear_open": None if self.ear_open is None else round(self.ear_open, 4),
            "face": face,
            "closed": closed,
            "closed_s": round(closed_s, 2),
            "face_lost_s": round(face_lost_s, 2),
            "perclos": None if perclos is None else round(perclos, 4),
            "yawns_recent": yawns_recent,
            "yawns_total": self.total_yawns,
            "blinks": self.blinks,
            "level": level,
            "level_name": LEVEL_NAMES[level],
            "reason": reason,
            "calibrating": self.calibrating,
            "calib_progress": round(self.calib_progress(t), 2),
        }
        return state, events
