"""以合成 EAR/MAR 序列驗證疲勞判斷邏輯（不需攝影機）。

    python -m pytest tests -q      或     python tests/test_fatigue.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import Config  # noqa: E402
from fatigue import FatigueMonitor  # noqa: E402

OPEN, CLOSED, MOUTH_SHUT, MOUTH_OPEN = 0.30, 0.10, 0.05, 0.80


class Sim:
    def __init__(self, fps=30):
        self.cfg = Config()
        self.m = FatigueMonitor(self.cfg)
        self.fps = fps
        self.t = 0.0
        self.events = []
        self.levels = []          # (t, level)
        self.m.start_calibration(self.t)
        self.run(6, OPEN)         # 校正

    def run(self, seconds, ear, mar=MOUTH_SHUT, face=True):
        for _ in range(int(round(seconds * self.fps))):
            self.t += 1 / self.fps
            s, ev = self.m.update(self.t, ear if face else None, mar if face else None, face)
            self.events += ev
            self.levels.append((self.t, s["level"]))
        return s

    def first_time(self, level, after):
        for t, lv in self.levels:
            if t >= after and lv >= level:
                return t - after
        return None

    def types(self, name):
        return [e for e in self.events if e["type"] == name]


def test_calibration():
    s = Sim()
    assert not s.m.calibrating
    assert abs(s.m.threshold - 0.30 * 0.7) < 1e-6


def test_blink_no_alert():
    s = Sim()
    s.run(2, OPEN)
    start = s.t
    s.run(0.25, CLOSED)
    s.run(2, OPEN)
    assert s.first_time(2, start) is None
    assert len(s.types("blink")) == 1


def test_closed_2s_level2_only():
    s = Sim()
    s.run(2, OPEN)
    start = s.t
    s.run(2.0, CLOSED)
    s.run(1, OPEN)
    dt = s.first_time(2, start)
    assert dt is not None and 1.5 <= dt <= 1.6, dt   # 1.5 s 門檻 + 移動平均延遲
    assert s.first_time(3, start) is None
    assert len(s.types("alert_end")) == 1


def test_closed_long_level3_and_release_after_1s():
    s = Sim()
    s.run(2, OPEN)
    start = s.t
    s.run(3.5, CLOSED)
    assert s.m.level == 3
    reopen = s.t
    s.run(0.8, OPEN)
    assert s.m.level == 3            # 睜眼未滿 1 秒，仍維持危險
    s.run(0.5, OPEN)
    assert s.m.level == 0
    assert 3.0 <= s.first_time(3, start) <= 3.1
    assert reopen > start


def test_face_lost_level3():
    s = Sim()
    s.run(2, OPEN)
    start = s.t
    s.run(3.2, None, face=False)
    assert s.m.level == 3
    assert 3.0 <= s.first_time(3, start) <= 3.1   # 第一個沒臉的幀才開始計時


def test_three_yawns_level1():
    s = Sim()
    for _ in range(3):
        s.run(4, OPEN)
        s.run(2, OPEN, MOUTH_OPEN)
    assert len(s.types("yawn")) == 3
    assert s.m.level == 1


def test_talking_is_not_yawn():
    s = Sim()
    for _ in range(10):              # 短暫張嘴 0.4 s（講話）
        s.run(0.4, OPEN, MOUTH_OPEN)
        s.run(0.6, OPEN)
    assert not s.types("yawn")


def test_perclos_level1():
    s = Sim()
    for _ in range(15):              # 每 4 秒閉眼 1.2 秒 → PERCLOS ≈ 30%
        s.run(2.8, OPEN)
        s.run(1.2, CLOSED)
    assert s.m.level == 1
    assert s.types("attention")
    assert not s.types("alert_start")   # 單次都沒超過 1.5 秒


def test_time_based_not_frame_based():
    """FPS 不同時，觸發時間應相同（7.3 以時間而非幀數計算）。"""
    res = []
    for fps in (10, 30):
        s = Sim(fps)
        s.run(2, OPEN)
        start = s.t
        s.run(2.5, CLOSED)
        res.append(s.first_time(2, start))
    assert abs(res[0] - res[1]) < 0.2, res


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
