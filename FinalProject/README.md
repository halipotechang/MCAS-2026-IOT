# 期末專題：基於樹莓派之駕駛專注度監測系統

**智慧物聯網 期末專案** · N97141572 張立（個人一組，使用 1 台 Raspberry Pi 4）

- Demo 影片：[待補連結]
- 技術報告：`report/` 內 PDF

在樹莓派上以 USB 攝影機即時偵測駕駛閉眼、打哈欠與低頭，透過 **WebSocket（Flask-SocketIO）** 把數值與警報事件推送到同一區網內的筆電或手機網頁，分三級發出畫面與聲音警示。所有影像運算都在樹莓派本地完成（邊緣運算），網路上只傳數值。

### 網路設計重點
| 項目 | 做法 |
|---|---|
| 即時推送 | 樹莓派背景執行緒每幀 `socketio.emit("status")`，警報另送 `event` |
| 延遲量測 | 瀏覽器收到警報後回傳 `ack`，伺服器以 RTT/2 + 處理時間計算延遲 |
| 斷線偵測 | 網頁 `disconnect` 事件或 2 秒未收到資料 → 顯示「連線中斷」並發聲 |
| 離線可用 | socket.io 用戶端放在本地，樹莓派可開熱點直連，不需網際網路 |

### Raspberry Pi 4 注意
MediaPipe 1.x 需要 CPU 的 AES 指令，Pi 4（BCM2711）沒有，會直接 FATAL ERROR。
Pi 4 請用 Python 3.12 + `requirements-pi4.txt`（MediaPipe 0.10.18），詳見 `樹莓派操作清單.md`。

---

## 系統說明

USB 攝影機 → OpenCV（CLAHE）→ MediaPipe FaceLandmarker → EAR／MAR／PERCLOS → 三級警報 → Flask-SocketIO 網頁儀表板。
全部在樹莓派本地運算，不儲存影像，網頁只收到數值。

## 檔案
| 檔案 | 內容 |
|---|---|
| `app.py` | Flask + SocketIO 伺服器、CLI 參數 |
| `detector.py` | 影像管線、紀錄檔、預覽畫面 |
| `metrics.py` | EAR / MAR 公式與特徵點編號 |
| `fatigue.py` | 校正、閉眼計時、PERCLOS、哈欠、三級警報（不依賴影像，可單元測試） |
| `config.py` | 所有門檻參數 |
| `templates/`, `static/` | 儀表板（EAR 曲線、警報音、測試模式），socket.io 已放在本地，離線可用 |
| `evaluate.py` | 分析測試模式紀錄，算召回率／誤報率／延遲／FPS／哈欠準確率 |
| `tests/test_fatigue.py` | 9 個合成資料測試 |
| `tools/` | 下載模型、攝影機檢查、推論速度測試、溫度監看、systemd |
| `樹莓派操作清單.md` | **在樹莓派上要做的事（照順序）** |
| `Demo腳本.md` | 錄影分鏡與旁白 |

## 在筆電上先試跑
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python tests/test_fatigue.py
python app.py --preview          # macOS 第一次會要求終端機的相機權限
# 開 http://127.0.0.1:5000
```

## 與計畫書的差異
- MediaPipe 新版已移除 `mp.solutions.face_mesh`，改用 **Tasks API 的 FaceLandmarker**（輸出 478 點，前 468 點與 Face Mesh 相同，眼部編號不變）。
- 校正取平均時先排除最低 20% 的樣本（校正期間的自然眨眼）。
- 新增「測試模式」：語音提示受測者做動作並記錄 ground truth，`evaluate.py` 自動算出 8.2 節指標。
- 警報延遲以瀏覽器 ack 量測：單幀處理時間 + 網路 RTT/2。
