"""從 session 紀錄合成警報音軌（與網頁 app.js 的聲音相同），補到沒錄到聲音的 Demo 影片。

    # 只產生音軌
    python tools/alert_audio.py logs/session_XXX -o alert.wav
    # 直接合成到影片（需 ffmpeg）。--video-start 為影片第 0 秒的時間（HH:MM:SS），
    # 不給的話從影片檔的建立時間推算；--offset 可再微調秒數（聲音太晚就給負值）
    python tools/alert_audio.py logs/session_XXX --video demo.mov --video-start 18:52:10
"""
import argparse
import csv
import os
import subprocess
import wave
from datetime import datetime

import numpy as np

SR = 44100


def tone(freq, ms, kind="sine"):
    n = int(SR * ms / 1000)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * freq * t) if kind == "sine" else np.sign(np.sin(2 * np.pi * freq * t))
    env = np.minimum(1, t / 0.01) * np.exp(-5 * t / (ms / 1000))   # 同 app.js 的快速起音、指數衰減
    return x * env


def siren(seconds):
    t = np.arange(int(SR * seconds)) / SR
    freq = 880 + 220 * np.sin(2 * np.pi * 3 * t)                  # LFO 3 Hz ±220 Hz
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return 0.35 * np.sign(np.sin(phase))


def build(frames, start_wall, end_wall):
    dur = end_wall - start_wall
    out = np.zeros(int(SR * dur) + SR)

    def put(sig, at):
        i = int((at - start_wall) * SR)
        if i < 0 or i >= len(out):
            return
        j = min(len(out), i + len(sig))
        out[i:j] += sig[: j - i]

    prev, seg_start = 0, None
    rows = [(float(r["wall"]), int(r["level"])) for r in frames if r.get("wall")]
    rows.append((rows[-1][0] + 0.1, 0))
    for wall, lv in rows:
        if lv == prev:
            continue
        # 結束上一段
        if prev == 2:
            k = seg_start
            while k < wall:
                put(tone(880, 150), k)
                k += 0.4
        elif prev == 3:
            put(siren(wall - seg_start), seg_start)
        # 開始新的一段
        if lv == 1:
            put(tone(660, 250), wall)
        seg_start, prev = wall, lv
    peak = np.max(np.abs(out)) or 1
    return (out / peak * 0.8 * 32767).astype(np.int16)


def parse_start(s, session_date):
    hh, mm, ss = (float(x) for x in s.split(":"))
    d = session_date.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
    return d.timestamp() + ss


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument("--video")
    ap.add_argument("--video-start", help="影片第 0 秒的時刻 HH:MM:SS")
    ap.add_argument("--offset", type=float, default=0.0)
    a = ap.parse_args()

    with open(os.path.join(a.session, "frames.csv")) as f:
        frames = list(csv.DictReader(f))
    first = float(frames[0]["wall"])
    last = float(frames[-1]["wall"])
    sdate = datetime.fromtimestamp(first)

    if a.video:
        if a.video_start:
            start = parse_start(a.video_start, sdate)
        else:
            start = os.stat(a.video).st_birthtime
        dur = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.video]))
        start -= a.offset
        end = start + dur
    else:
        start, end = first, last
    pcm = build(frames, start, end)
    wav = a.out or os.path.join(a.session, "alert_audio.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("音軌：", wav, f"({len(pcm) / SR:.1f} 秒，起點 {datetime.fromtimestamp(start):%H:%M:%S})")

    if a.video:
        root, ext = os.path.splitext(a.video)
        out = root + "_有聲" + ext
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", a.video, "-i", wav,
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
                        "-shortest", out], check=True)
        print("影片：", out)


if __name__ == "__main__":
    main()
