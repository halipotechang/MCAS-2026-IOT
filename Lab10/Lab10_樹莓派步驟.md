# Lab10 實驗步驟（樹莓派 AI Agent）

流程：建環境 → 10-1 三段對話 → 10-2 新工具 `play_melody` → 10-3 錯誤判斷實驗 → 報告 → push

> Mac 連樹莓派用 `~/.ssh/config` 的 `raspberrypi` 別名。
> 截圖：Mac 按 `⌘ + Shift + 4` 再按空白鍵點終端機視窗，圖片會存到桌面。
> 免費額度每分鐘有請求上限，一句話可能打 Gemini 2～3 次；看到「請求太頻繁」就等一分鐘。

所有作業檔案放在 `Lab10/Lab10 Homework/`，檔名格式 `Lab10_N97141572_xxx`。

`agent.py` 已改好：

- `LED_PIN = 11`、`BUZZER_PIN = 12`（同 Lab3 SOS 作業的接法，BOARD 編號）
- 新增工具 `play_melody(song)`：蜂鳴器播放「小星星／生日快樂／兩隻老虎」，LED 跟著節拍閃，已加入 `TOOLS`

---

## 一、樹莓派環境（只需做一次）

1. Mac 先 push：

   ```bash
   cd ~/Documents/NCKU/MCAS-2026-IOT
   git push origin main
   ```

2. 登入樹莓派、更新 repo：

   ```bash
   ssh raspberrypi
   cd ~/MCAS-2026-IOT && git pull
   ```

3. 建立 Lab10 環境（一定要加 `--system-site-packages`，才用得到系統的 RPi.GPIO）：

   ```bash
   cd ~/MCAS-2026-IOT/Lab10
   python3 -m venv --system-site-packages venv
   source venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env
   nano .env        # GEMINI_API_KEY= 後面貼上自己的 Key（跟 Lab6 同一把），Ctrl+O 存、Ctrl+X 離開
   ```

## 二、接線（同 Lab3）

| 元件 | 實體腳位 | 另一端 |
| --- | --- | --- |
| LED（長腳，經電阻） | 11（GPIO17） | GND |
| 蜂鳴器 + | 12（GPIO18） | GND |

> 沒接線也能跑：把 `LED_PIN`／`BUZZER_PIN` 改回 `None` 就是模擬模式，只印 🔧 紀錄。10-2 建議接硬體實測。

## 三、Lab 10-1：三段對話（30%）

4. 執行 agent：

   ```bash
   cd ~/MCAS-2026-IOT/Lab10 && source venv/bin/activate
   python agent.py
   ```

   開頭應顯示 `模式：實體（LED=11, 蜂鳴器=12）`、可用工具最後一個是 `play_melody`。

5. 依序輸入三句，每句都要看到 🔧 工具呼叫：

   | # | 輸入 | 預期 |
   | --- | --- | --- |
   | 1 直接控制 | `把燈打開` | `set_led(on=True)`，LED 亮 |
   | 2 先查再判斷 | `台南超過 25 度就嗶兩聲` | `get_weather('Tainan')` → 依氣溫決定要不要 `beep(times=2)` |
   | 3 條件不成立 | `CPU 超過 80 度就開燈` | `get_pi_status()` → 溫度低於 80，不開燈並說明原因 |

   > 第 2 句看當天氣溫：低於 25 度時 Agent 不嗶也算正確（同樣是「先查再判斷」），截圖時把氣溫數字拍進去即可。
   > 第 3 句前燈若還亮著，可先說「把燈關掉」，比較看得出「沒開燈」。

6. 截圖（可三句一張或分三張）→ `Lab10_N97141572_10-1.png`（或 `_10-1a/b/c.png`）。

## 四、Lab 10-2：新工具 play_melody（40%）

7. 同一個 agent 繼續輸入：

   ```
   播一首生日快樂
   ```

   預期 `🔧 play_melody(song='生日快樂')  →  12 個音`，蜂鳴器播旋律、LED 跟著閃。
   可再試 `你會唱什麼歌？`、`放月亮代表我的心`（應回覆沒有這首並列出可播的歌）。

8. 截圖 → `Lab10_N97141572_10-2.png`。

9. 複製程式到作業資料夾（Mac 上做即可）：

   ```bash
   cp Lab10/agent.py "Lab10/Lab10 Homework/Lab10_N97141572_agent.py"
   ```

## 五、Lab 10-3：錯誤判斷實驗（30%，報告用）

### (a) 3 個問題的工具呼叫紀錄

10. 設計 3 個問題並記下 🔧 紀錄，例如：
    - `高雄和台北哪裡比較熱？熱的那邊嗶一聲` → 兩次 `get_weather` + `beep`
    - `用摩斯密碼打 NCKU` → `morse(text='NCKU')`
    - `樹莓派溫度正常嗎？正常就播小星星` → `get_pi_status` + `play_melody`

    每題截圖 `Lab10_N97141572_10-3a_1.png`～`_3.png`。

### (b) 拿掉 get_weather 的錯誤判斷

11. 修改前：`agent.py` 的 `TOOLS` 暫時拿掉 `get_weather`：

    ```python
    TOOLS = [set_led, beep, morse, get_pi_status, play_melody]   # 10-3 實驗：暫時移除 get_weather
    ```

    執行後輸入 `台南現在幾度？超過 25 度就嗶兩聲`，**重複 3 次**（每次 `exit` 重開，避免受前一次對話影響），記下每次是否把 CPU 溫度當成台南氣溫並 beep。截圖 `Lab10_N97141572_10-3b_before.png`。

12. 修改後：`SYSTEM_INSTRUCTION` 最後加一行：

    ```
    沒有適合的工具可以取得需要的資料時，就說做不到，不要拿其他工具的數值代替。
    ```

    同樣問 3 次並記錄，截圖 `Lab10_N97141572_10-3b_after.png`。修改後仍可能出錯，照實記錄即可。

13. **做完把 `TOOLS` 改回含 `get_weather` 的版本**，`SYSTEM_INSTRUCTION` 新增那行可保留。

14. 把結果傳回 Mac，整理成 `Lab10_N97141572_report.pdf`（內容：3 題工具呼叫紀錄、錯誤判斷前後各次結果、修改方式與觀察）。

## 六、交作業

15. 截圖從桌面搬到 `Lab10/Lab10 Homework/` 並改名，然後：

    ```bash
    cd ~/Documents/NCKU/MCAS-2026-IOT
    git status                  # 確認沒有 .env
    git add Lab10
    git commit -m "Add Lab10 homework"
    git push origin main
    ```

16. Moodle 交 GitHub 連結。

## 常見問題

- `ModuleNotFoundError: RPi`：venv 少了 `--system-site-packages` → `rm -rf venv` 後重做步驟 3
- 找不到 API Key：確認 `.env` 存在且 `GEMINI_API_KEY=` 有填
- 燈不亮／不響：檢查接線與腳位；開頭若顯示「模擬」代表腳位是 None
- 連不到樹莓派：筆電闔上或待機時熱點會斷，保持筆電開著
