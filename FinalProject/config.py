"""系統參數（初始值，依實測結果調整）。對應計畫書第七節。"""
from dataclasses import dataclass


@dataclass
class Config:
    # --- 影像擷取 ---
    width: int = 640
    height: int = 480
    fps: int = 30
    flip: bool = True                 # 鏡像翻轉，畫面與駕駛左右一致

    # --- 前處理：光線不足時啟用 CLAHE ---
    clahe_brightness: float = 80.0    # 平均亮度 (0-255) 低於此值才做 CLAHE
    clahe_clip: float = 2.0

    # --- 特徵計算 ---
    smooth_frames: int = 3            # EAR / MAR 移動平均幀數

    # --- 個人化校正 (7.2) ---
    calib_seconds: float = 5.0        # 睜眼注視鏡頭秒數
    calib_ratio: float = 0.7          # 閉眼門檻 = EAR_open × 0.7
    default_ear_threshold: float = 0.20  # 校正前的暫用門檻

    # --- 三級警報 (7.4) ---
    warn_closed_s: float = 1.5        # 第二級：連續閉眼 ≥ 1.5 秒
    danger_closed_s: float = 3.0      # 第三級：連續閉眼 ≥ 3 秒
    face_lost_s: float = 3.0          # 第三級：偵測不到臉 ≥ 3 秒
    danger_release_s: float = 1.0     # 第三級：睜眼 1 秒後解除

    perclos_window_s: float = 60.0    # PERCLOS 視窗
    perclos_min_data_s: float = 45.0  # 至少 45 秒資料才判斷，避免單次閉眼被放大
    perclos_threshold: float = 0.15   # 第一級：PERCLOS > 15%

    mar_threshold: float = 0.50       # MAR 高於此值視為張大嘴
    yawn_min_s: float = 1.2           # 張嘴持續 ≥ 1.2 秒算一次哈欠
    yawn_window_s: float = 60.0
    yawn_count_threshold: int = 3     # 第一級：1 分鐘內哈欠 ≥ 3 次
    attention_hold_s: float = 5.0     # 第一級橫幅至少顯示秒數

    # --- 輸出 ---
    emit_every_n: int = 1             # 每 N 幀推送一次狀態
    preview_jpeg_quality: int = 70
