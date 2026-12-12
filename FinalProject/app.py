"""駕駛專注度監測系統：Flask + Flask-SocketIO 儀表板。

用法：
    python app.py                     # USB 攝影機 /dev/video0
    python app.py --camera 1          # 其他攝影機
    python app.py --video test.mp4    # 用錄好的影片測試
    python app.py --preview           # 在儀表板顯示加註特徵點的畫面（Demo 用）

瀏覽器開 http://<樹莓派 IP>:5000
"""
import argparse
import os
import socket
import time

from flask import Flask, Response, render_template, request
from flask_socketio import SocketIO

from config import Config
from detector import Pipeline, SessionLogger

BASE = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, template_folder=os.path.join(BASE, "templates"),
            static_folder=os.path.join(BASE, "static"))
socketio = SocketIO(app, async_mode="threading", cors_allowed_origins="*")
pipeline: Pipeline = None
logger: SessionLogger = None
cfg = Config()


@app.route("/")
def index():
    return render_template("index.html", preview=pipeline.preview, cfg=cfg)


@app.route("/video_feed")
def video_feed():
    if not pipeline.preview:
        return "preview disabled (啟動時加 --preview)", 404

    def gen():
        while True:
            jpg = pipeline.get_jpeg()
            if jpg:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            time.sleep(1 / 15)

    return Response(gen(), mimetype="multipart/x-mixed-replace; boundary=frame")


@socketio.on("connect")
def on_connect():
    if pipeline.last_state:
        socketio.emit("status", pipeline.last_state, to=request.sid)


@socketio.on("calibrate")
def on_calibrate():
    pipeline.request_calibration()


@socketio.on("ack")
def on_ack(data):
    """瀏覽器收到警報後回傳 ack，用來量測「閉眼達門檻 → 網頁顯示」的延遲。"""
    rec = pipeline.alert_emit_times.pop(data.get("id"), None)
    if rec is None:
        return
    sent, proc_ms = rec
    rtt_ms = (time.monotonic() - sent) * 1000.0
    ev = {"type": "latency", "id": data.get("id"), "proc_ms": proc_ms,
          "rtt_ms": round(rtt_ms, 1),
          "alert_latency_ms": round(proc_ms + rtt_ms / 2, 1),
          "wall": time.time()}
    logger.event(ev)
    socketio.emit("event", ev)


@socketio.on("ping_rtt")
def on_ping(data):
    return data   # 瀏覽器用 callback 計算 RTT


@socketio.on("mark")
def on_mark(data):
    """測試模式的提示標記（ground truth），寫入 events.jsonl 供 evaluate.py 比對。"""
    st = pipeline.last_state or {}
    ev = {"type": "mark", "label": data.get("label"), "phase": data.get("phase"),
          "trial": data.get("trial"), "t": st.get("t"), "wall": time.time()}
    logger.event(ev)


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    global pipeline, logger
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", default="0", help="攝影機編號 (預設 0)")
    ap.add_argument("--video", help="改用影片檔作為輸入")
    ap.add_argument("--model", default=os.path.join(BASE, "models", "face_landmarker.task"))
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--width", type=int, default=cfg.width)
    ap.add_argument("--height", type=int, default=cfg.height)
    ap.add_argument("--preview", action="store_true", help="儀表板顯示即時畫面（不存檔）")
    ap.add_argument("--no-flip", action="store_true")
    args = ap.parse_args()

    cfg.width, cfg.height = args.width, args.height
    cfg.flip = not args.no_flip
    if not os.path.exists(args.model):
        raise SystemExit(f"找不到模型 {args.model}，請先執行 tools/download_model.sh")

    logger = SessionLogger(os.path.join(BASE, "logs"))
    pipeline = Pipeline(cfg, args.video or args.camera, args.model,
                        emit=lambda name, data: socketio.emit(name, data),
                        logger=logger, preview=args.preview)
    socketio.start_background_task(pipeline.run)

    print(f"\n  儀表板： http://{lan_ip()}:{args.port}\n  紀錄檔： {logger.dir}\n")
    try:
        socketio.run(app, host="0.0.0.0", port=args.port, allow_unsafe_werkzeug=True)
    finally:
        pipeline.running = False
        logger.close()


if __name__ == "__main__":
    main()
