# Lab9 實驗步驟（YOLO26 羊駝偵測）

流程：9-1 樹莓派跑預訓練模型 → 9-2 Colab 訓練 → 9-3 樹莓派換 best.pt → 產生報告 → push

> Mac 連樹莓派用 `~/.ssh/config` 的 `raspberrypi` 別名。`client.py` 的 `PI_IP` 已改成 `raspberrypi.local`，不用查 IP。
> 截圖：Mac 按 `⌘ + Shift + 4` 再按空白鍵點視窗，圖片會存到桌面。

所有作業檔案都放在 `Lab9/Lab9 Homework/`，檔名格式 `Lab9_N97141572_xxx`。

---

## 一、樹莓派環境（只需做一次）

1. Mac 先把這次的修改 push 上去：

   ```bash
   cd ~/Documents/NCKU/MCAS-2026-IOT
   git push origin main
   ```

2. 登入樹莓派並更新 repo：

   ```bash
   ssh raspberrypi
   cd ~/MCAS-2026-IOT && git pull
   ```

3. 建立 Lab9 環境（PyTorch CPU 版大約要 5 分鐘）：

   ```bash
   cd ~/MCAS-2026-IOT/Lab9
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

## 二、Lab 9-1：預訓練模型（yolo26n.pt）

4. 樹莓派啟動 server（`MODEL_PATH` 預設就是 `yolo26n.pt`，第一次會自動下載模型）：

   ```bash
   cd ~/MCAS-2026-IOT/Lab9 && source venv/bin/activate
   python server.py
   ```

5. Mac 瀏覽器打開 <http://raspberrypi.local:5000/>，看到 `Lab9 server is running` 就代表網路通了。

6. Mac 開**另一個**終端機執行 client：

   ```bash
   cd ~/Documents/NCKU/MCAS-2026-IOT
   source venv/bin/activate
   PI_IP=172.20.10.2 python Lab9/client.py   # raspberrypi.local 會走 IPv6 連不上，改用 IPv4（樹莓派 hostname -I 查）
   ```

   > 第一次執行 macOS 會詢問「終端機想要使用相機」→ 允許。若沒跳出來：系統設定 → 隱私權與安全性 → 相機 → 打開終端機（或 VS Code），然後重開終端機。

7. 手機搜尋「alpaca」照片，放大到整個螢幕、亮度調高，拿到鏡頭前。
8. 截圖 Lab9 視窗 → 存成 `Lab9_N97141572_9-1.png`。
   預訓練模型很可能認成 sheep / dog / horse，或什麼都沒框到，這是正常的。
9. 按 `q` 結束 client；樹莓派那邊按 `Ctrl + C` 停掉 server。

## 三、Lab 9-2：Colab 訓練

10. 到 Moodle「Lab9 Report」點 Colab 連結（或上傳 `Lab9/Lab9_colab.ipynb`）。
11. 執行階段 → 變更執行階段類型 → **T4 GPU**（分配不到就用 CPU，約 17 分鐘）。
12. 執行階段 → **全部執行**，跳出「並非由 Google 編寫」→ 仍要執行。訓練中不要關分頁。
13. 記下第 5 節印出的 **`mAP50 = ...`**（報告要用）。
14. 最後一格會下載 `Lab9_files.zip`，解壓後：
    - `best.pt` → 放到 `Lab9/best.pt`（`.gitignore` 已排除 `*.pt`，不會被 push）
    - 其他四張改名放進 `Lab9 Homework/`：

    | 原檔名 | 改成 |
    |---|---|
    | results.png | Lab9_N97141572_results.png |
    | confusion_matrix.png | Lab9_N97141572_confusion_matrix.png |
    | Lab9-2_before.jpg | Lab9_N97141572_Lab9-2_before.jpg |
    | Lab9-2_after.jpg | Lab9_N97141572_Lab9-2_after.jpg |

## 四、Lab 9-3：樹莓派換上 best.pt

15. 從 Mac 把 best.pt 傳到樹莓派（best.pt 不進 git，所以用 scp）：

    ```bash
    scp ~/Documents/NCKU/MCAS-2026-IOT/Lab9/best.pt raspberrypi:~/MCAS-2026-IOT/Lab9/
    ```

16. 樹莓派改模型並重啟 server：

    ```bash
    cd ~/MCAS-2026-IOT/Lab9 && source venv/bin/activate
    sed -i 's/^MODEL_PATH = "yolo26n.pt"/MODEL_PATH = "best.pt"/' server.py
    python server.py
    ```

    瀏覽器打開 <http://raspberrypi.local:5000/> 應顯示 `model = best.pt, classes = ['alpaca']`。

17. Mac 再執行 `python Lab9/client.py`，手機羊駝照片拿到鏡頭前。
18. 兩張截圖：
    - client 視窗 → `Lab9_N97141572_9-3.png`
    - 樹莓派 server.py 終端機（會印出 `xxx ms | 1 個物件 ['alpaca']`）→ `Lab9_N97141572_9-3_server.png`
19. 框不到時可以試：照片放大、亮度調高、換清楚的照片、把 `CONF` 改成 `0.3`。**試過什麼都記下來，報告要寫。**
20. 結束後在樹莓派把 server.py 改回來，避免下次 `git pull` 衝突：

    ```bash
    git checkout server.py
    ```

## 五、報告與繳交（Mac）

21. 把 mAP50 和觀察告訴 Claude（或自己填 `Lab9/build_report.py` 開頭的 `REPORT` 區塊），產生報告：

    ```bash
    cd ~/Documents/NCKU/MCAS-2026-IOT
    venv/bin/python Lab9/build_report.py
    ```

    會產生 `Lab9 Homework/Lab9_N97141572_report.pdf`。

22. push：

    ```bash
    git add "Lab9/Lab9 Homework"
    git commit -m "Add Lab9 homework"
    git push origin main
    ```

23. Moodle 繳交連結：<https://github.com/halipotechang/MCAS-2026-IOT/tree/main/Lab9/Lab9%20Homework>

## 繳交清單

- [ ] Lab9_N97141572_9-1.png
- [ ] Lab9_N97141572_results.png
- [ ] Lab9_N97141572_confusion_matrix.png
- [ ] Lab9_N97141572_Lab9-2_before.jpg
- [ ] Lab9_N97141572_Lab9-2_after.jpg
- [ ] Lab9_N97141572_9-3.png
- [ ] Lab9_N97141572_9-3_server.png
- [ ] Lab9_N97141572_report.pdf
