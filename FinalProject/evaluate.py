"""分析測試模式的紀錄，計算計畫書 8.2 的評估指標。

    python evaluate.py                       # 分析最新一次 session
    python evaluate.py logs/session_A logs/session_B --names 一般光線 戴眼鏡
    python evaluate.py --plot                # 另存 EAR 時間軸圖（需 matplotlib）

指標
- 閉眼事件召回率：close2 (閉眼 2.5 s) 與 close4 trial 中，有觸發 ≥2 級警報的比例
- 誤報率：blink trial 中被誤判為 ≥2 級警報的比例
- 警報延遲：瀏覽器 ack 量測的 處理時間 + RTT/2
- 處理速度：平均 FPS
- 哈欠偵測準確率：yawn trial 中偵測到哈欠的比例
"""
import argparse
import csv
import glob
import json
import os
import statistics as st

GRACE = 1.0   # trial 結束後仍算在該 trial 的寬限秒數（使用者睜眼反應時間）


def load(session):
    frames = []
    with open(os.path.join(session, "frames.csv")) as f:
        for r in csv.DictReader(f):
            frames.append(r)
    events = []
    with open(os.path.join(session, "events.jsonl")) as f:
        for line in f:
            if line.strip():
                events.append(json.loads(line))
    return frames, events


def trials_from_marks(events):
    open_, out = {}, []
    for e in events:
        if e["type"] != "mark" or e.get("t") is None:
            continue
        key = (e["label"], e["trial"])
        if e["phase"] == "start":
            open_[key] = e["t"]
        elif key in open_:
            out.append({"label": e["label"], "trial": e["trial"],
                        "start": open_.pop(key), "end": e["t"]})
    return out


def pct(n, d):
    return "–" if d == 0 else f"{n / d * 100:.1f}% ({n}/{d})"


def analyse(session):
    frames, events = load(session)
    trials = trials_from_marks(events)
    alerts = [e for e in events if e["type"] in ("alert_start", "alert_escalate")]
    yawns = [e for e in events if e["type"] == "yawn"]

    def hit(evts, tr, min_level=2):
        lo, hi = tr["start"], tr["end"] + GRACE
        return [e for e in evts if lo <= e["t"] <= hi and e.get("level", 0) >= min_level]

    res = {"session": session}
    by = lambda lab: [t for t in trials if t["label"] == lab]

    close = by("close2") + by("close4")
    hits = [tr for tr in close if hit(alerts, tr)]
    res["recall"] = (len(hits), len(close))
    # 從開始閉眼提示到警報：含人的反應時間，僅供參考
    res["onset_to_alert"] = [min(e["t"] for e in hit(alerts, tr)) - tr["start"] for tr in hits]

    lvl3 = by("close4") + by("lookdown")
    res["level3"] = (sum(1 for tr in lvl3 if hit(alerts, tr, 3)), len(lvl3))

    blink = by("blink")
    res["false_alarm"] = (sum(1 for tr in blink if hit(alerts, tr)), len(blink))

    yawn = by("yawn")
    res["yawn"] = (sum(1 for tr in yawn if [y for y in yawns
                                             if tr["start"] <= y["t"] <= tr["end"] + GRACE]), len(yawn))

    # 測試期間落在所有 trial 之外的警報（例如休息時誤報）
    if trials:
        t0, t1 = min(t["start"] for t in trials), max(t["end"] for t in trials) + GRACE
        inside = lambda e: any(tr["start"] <= e["t"] <= tr["end"] + GRACE + 1.5 for tr in trials)
        res["stray_alerts"] = sum(1 for e in alerts if t0 <= e["t"] <= t1 and not inside(e)
                                  and e["type"] == "alert_start")
    else:
        res["stray_alerts"] = None

    lat = [e["alert_latency_ms"] for e in events if e["type"] == "latency"]
    res["latency"] = lat

    fps = [float(r["fps"]) for r in frames[30:] if r["fps"]]
    proc = [float(r["proc_ms"]) for r in frames[30:] if r["proc_ms"]]
    if len(frames) > 1:
        dur = float(frames[-1]["t"]) - float(frames[0]["t"])
        res["fps_overall"] = (len(frames) - 1) / dur if dur > 0 else 0
    res["fps"] = fps
    res["proc"] = proc
    cal = [e for e in events if e["type"] == "calibrated"]
    res["calib"] = cal[-1] if cal else None
    res["trials"] = len(trials)
    return res, frames, events, trials


def report(res, name):
    lines = [f"## {name}", f"`{res['session']}`", ""]
    if res["calib"]:
        lines.append(f"- 校正：EAR_open = {res['calib']['ear_open']:.3f}，閉眼門檻 = {res['calib']['threshold']:.3f}")
    lines.append(f"- trial 數：{res['trials']}")
    lines.append("")
    lines.append("| 指標 | 結果 | 目標 |")
    lines.append("|---|---|---|")
    lines.append(f"| 閉眼事件召回率 | {pct(*res['recall'])} | ≥ 95% |")
    lines.append(f"| 誤報率（正常眨眼） | {pct(*res['false_alarm'])} | ≤ 5% |")
    lat = res["latency"]
    if lat:
        p95 = sorted(lat)[max(0, int(len(lat) * 0.95) - 1)]
        lines.append(f"| 警報延遲 | 平均 {st.mean(lat):.0f} ms，最大 {max(lat):.0f} ms，P95 {p95:.0f} ms (n={len(lat)}) | ≤ 500 ms |")
    else:
        lines.append("| 警報延遲 | 無資料（需開著瀏覽器） | ≤ 500 ms |")
    if res["fps"]:
        lines.append(f"| 處理速度 | 平均 {st.mean(res['fps']):.1f} FPS，最低 {min(res['fps']):.1f} FPS | ≥ 15 FPS |")
    lines.append(f"| 哈欠偵測準確率 | {pct(*res['yawn'])} | ≥ 85% |")
    lines.append(f"| 第三級觸發（閉眼 4 s／低頭） | {pct(*res['level3'])} | – |")
    if res["proc"]:
        lines.append(f"| 單幀處理時間 | 平均 {st.mean(res['proc']):.1f} ms | – |")
    if res["stray_alerts"] is not None:
        lines.append(f"| 休息時段誤報次數 | {res['stray_alerts']} | 0 |")
    if res["onset_to_alert"]:
        lines.append("")
        lines.append(f"- 從「閉眼」語音提示到警報平均 {st.mean(res['onset_to_alert']):.2f} s"
                     "（含人的反應時間約 0.3–0.6 s + 1.5 s 門檻）")
    return "\n".join(lines)


def plot(session, frames, events, trials, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t = [float(r["t"]) for r in frames]
    ear = [float(r["ear"]) if r["ear"] else float("nan") for r in frames]
    thr = [float(r["threshold"]) for r in frames]
    lvl = [int(r["level"]) for r in frames]
    fig, ax = plt.subplots(figsize=(14, 4), dpi=150)
    colors = {"blink": "#9ecae1", "close2": "#fdae6b", "close4": "#fb6a4a",
              "yawn": "#a1d99b", "lookdown": "#bcbddc"}
    for tr in trials:
        ax.axvspan(tr["start"], tr["end"], color=colors.get(tr["label"], "#ddd"), alpha=0.5, lw=0)
    ax.plot(t, ear, lw=1, color="#1f77b4", label="EAR")
    ax.plot(t, thr, lw=1, ls="--", color="#d62728", label="threshold")
    ax2 = ax.twinx()
    ax2.step(t, lvl, where="post", color="#444", lw=0.8, alpha=0.6)
    ax2.set_ylim(-0.2, 6); ax2.set_yticks([0, 1, 2, 3]); ax2.set_ylabel("level")
    ax.set_ylim(0, 0.45); ax.set_xlabel("time (s)"); ax.set_ylabel("EAR")
    from matplotlib.patches import Patch
    handles = ax.get_legend_handles_labels()[0] + [Patch(color=c, alpha=.5, label=k) for k, c in colors.items()]
    ax.legend(handles=handles, loc="upper right", ncol=7, fontsize=8)
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sessions", nargs="*")
    ap.add_argument("--names", nargs="*")
    ap.add_argument("--plot", action="store_true")
    args = ap.parse_args()
    base = os.path.dirname(os.path.abspath(__file__))
    sessions = args.sessions or sorted(glob.glob(os.path.join(base, "logs", "session_*")))[-1:]
    if not sessions:
        raise SystemExit("找不到紀錄，請先執行 app.py 並跑一次測試模式")
    names = args.names or [os.path.basename(s.rstrip("/")) for s in sessions]
    md = ["# 評估結果", ""]
    for s, n in zip(sessions, names):
        res, frames, events, trials = analyse(s)
        md.append(report(res, n)); md.append("")
        if args.plot:
            out = os.path.join(s, "timeline.png")
            plot(s, frames, events, trials, out)
            md.append(f"![timeline]({out})"); md.append("")
    text = "\n".join(md)
    print(text)
    with open(os.path.join(sessions[-1], "report.md"), "w") as f:
        f.write(text)


if __name__ == "__main__":
    main()
